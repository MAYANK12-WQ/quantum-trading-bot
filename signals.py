"""
signals.py
Fetches free market data from Binance public API and calculates
technical indicators: RSI, MACD, Bollinger Bands, Volume, EMA trend.
No API key required — Binance public endpoints are free.
"""

import requests
import pandas as pd
import pandas_ta as ta
from config import BINANCE_BASE_URL, CANDLE_INTERVAL, CANDLES_REQUIRED


def fetch_candles(symbol: str) -> pd.DataFrame | None:
    """Fetch OHLCV candles from Binance public API (free, no auth)."""
    try:
        url = f"{BINANCE_BASE_URL}/klines"
        params = {
            "symbol": symbol,
            "interval": CANDLE_INTERVAL,
            "limit": CANDLES_REQUIRED,
        }
        resp = requests.get(url, params=params, timeout=10)
        resp.raise_for_status()
        raw = resp.json()

        df = pd.DataFrame(raw, columns=[
            "open_time", "open", "high", "low", "close", "volume",
            "close_time", "quote_vol", "trades", "taker_base",
            "taker_quote", "ignore",
        ])
        for col in ["open", "high", "low", "close", "volume"]:
            df[col] = df[col].astype(float)
        df["open_time"] = pd.to_datetime(df["open_time"], unit="ms")
        df.set_index("open_time", inplace=True)
        return df
    except Exception as e:
        print(f"[signals] Failed to fetch {symbol}: {e}")
        return None


def fetch_24h_stats(symbol: str) -> dict:
    """Fetch 24h price change stats."""
    try:
        url = f"{BINANCE_BASE_URL}/ticker/24hr"
        resp = requests.get(url, params={"symbol": symbol}, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        return {
            "change_24h": float(data.get("priceChangePercent", 0)),
            "high_24h": float(data.get("highPrice", 0)),
            "low_24h": float(data.get("lowPrice", 0)),
            "volume_24h": float(data.get("volume", 0)),
        }
    except Exception:
        return {"change_24h": 0, "high_24h": 0, "low_24h": 0, "volume_24h": 0}


def calculate_indicators(df: pd.DataFrame) -> dict:
    """Calculate RSI, MACD, Bollinger Bands, EMAs, volume ratio."""

    # RSI 14
    df.ta.rsi(length=14, append=True)

    # MACD (12, 26, 9)
    df.ta.macd(fast=12, slow=26, signal=9, append=True)

    # Bollinger Bands (20, 2)
    df.ta.bbands(length=20, std=2, append=True)

    # EMA 50 and 200 for trend
    df.ta.ema(length=50, append=True)
    df.ta.ema(length=200, append=True)

    # Volume ratio — current vs 20-period average
    df["vol_sma20"] = df["volume"].rolling(20).mean()
    df["vol_ratio"] = df["volume"] / df["vol_sma20"]

    # 1-hour change (last 4 × 15min candles)
    df["change_1h"] = (
        (df["close"] - df["close"].shift(4)) / df["close"].shift(4)
    ) * 100

    last = df.iloc[-1]

    # Determine trend
    ema50  = last.get("EMA_50", 0)
    ema200 = last.get("EMA_200", 0)
    if ema50 > ema200:
        trend = "UPTREND (EMA50 > EMA200)"
    elif ema50 < ema200:
        trend = "DOWNTREND (EMA50 < EMA200)"
    else:
        trend = "SIDEWAYS"

    # Safe column name lookups
    macd_col  = "MACD_12_26_9"
    sig_col   = "MACDs_12_26_9"
    hist_col  = "MACDh_12_26_9"
    bb_upper  = "BBU_20_2.0"
    bb_lower  = "BBL_20_2.0"
    bb_mid    = "BBM_20_2.0"

    return {
        "price":       round(float(last["close"]), 4),
        "rsi":         round(float(last.get("RSI_14", 50)), 2),
        "macd":        round(float(last.get(macd_col, 0)), 6),
        "macd_signal": round(float(last.get(sig_col, 0)), 6),
        "macd_hist":   round(float(last.get(hist_col, 0)), 6),
        "bb_upper":    round(float(last.get(bb_upper, 0)), 4),
        "bb_lower":    round(float(last.get(bb_lower, 0)), 4),
        "bb_mid":      round(float(last.get(bb_mid, 0)), 4),
        "vol_ratio":   round(float(last.get("vol_ratio", 1)), 2),
        "change_1h":   round(float(last.get("change_1h", 0)), 2),
        "trend":       trend,
    }


def get_market_data(symbol: str) -> dict | None:
    """Main entry point — returns full signal dict for a symbol."""
    df = fetch_candles(symbol)
    if df is None or len(df) < 50:
        return None

    indicators = calculate_indicators(df)
    stats      = fetch_24h_stats(symbol)

    return {
        "symbol": symbol,
        **indicators,
        **stats,
    }
