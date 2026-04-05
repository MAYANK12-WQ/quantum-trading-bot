"""
institutional_signals.py
Top 1% institutional-grade signal layer.
ALL FREE APIs — zero additional cost.

Signals:
  1. Funding Rate      — Binance WebSocket/REST (free)
  2. Fear & Greed      — alternative.me (free)
  3. BTC Dominance     — CoinGecko (free)
  4. DXY + VIX Macro   — yfinance (free)
  5. Options Max Pain  — Deribit public API (free)

Returns composite score 0-10.
Trade only when score >= 6.
"""

import requests
import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta


# ── 1. FUNDING RATE ───────────────────────────────────────────────
def get_funding_rate(symbol: str = "BTCUSDT") -> dict:
    """
    Fetch current funding rate from Binance perpetual futures.
    Positive = longs paying shorts (overcrowded longs)
    Negative = shorts paying longs (overcrowded shorts)

    Thresholds:
      > +0.10% per 8h = EXTREME LONG crowding → bearish signal
      < -0.05% per 8h = EXTREME SHORT crowding → bullish signal
      Between = neutral
    """
    try:
        url = "https://fapi.binance.com/fapi/v1/fundingRate"
        r = requests.get(
            url,
            params={"symbol": symbol, "limit": 3},
            timeout=10
        )
        r.raise_for_status()
        data = r.json()
        latest_rate = float(data[-1]["fundingRate"])
        annualized  = latest_rate * 3 * 365 * 100  # 3 payments/day * 365 days

        if latest_rate > 0.001:      # > 0.1% per 8h
            signal = "BEARISH"       # overcrowded longs, expect reversal
            score  = 0
        elif latest_rate < -0.0005:  # < -0.05% per 8h
            signal = "BULLISH"       # shorts overcrowded, potential squeeze
            score  = 2
        elif latest_rate <= 0.0005:  # 0 to 0.05% — healthy
            signal = "NEUTRAL"
            score  = 1
        else:
            signal = "ELEVATED"      # 0.05-0.1% — watch
            score  = 0

        return {
            "funding_rate":    round(latest_rate * 100, 4),  # as %
            "annualized_pct":  round(annualized, 1),
            "signal":          signal,
            "score":           score,
            "interpretation":  f"Funding {latest_rate*100:.4f}%/8h ({annualized:.0f}% annualized) → {signal}",
        }
    except Exception as e:
        print(f"[institutional] Funding rate error: {e}")
        return {"funding_rate": 0, "annualized_pct": 0, "signal": "UNKNOWN", "score": 1, "interpretation": "Data unavailable"}


# ── 2. FEAR & GREED INDEX ─────────────────────────────────────────
def get_fear_greed() -> dict:
    """
    Crypto Fear & Greed Index from alternative.me (free, no key).
    Score 0-100. We use 3-day trend, not just current value.

    Thresholds:
      Score < 25 AND rising over 3 days = STRONG BUY (contrarian)
      Score > 75 AND rising           = OVERBOUGHT, reduce longs
      Score 25-75                     = Neutral
    """
    try:
        r = requests.get(
            "https://api.alternative.me/fng/?limit=7&format=json",
            timeout=10
        )
        r.raise_for_status()
        data     = r.json()["data"]
        current  = int(data[0]["value"])
        prev_3d  = sum(int(d["value"]) for d in data[1:4]) / 3
        label    = data[0]["value_classification"]

        # Signal logic
        if current < 25 and current > prev_3d:
            signal = "STRONG_BUY"    # extreme fear bouncing up
            score  = 2
        elif current < 25:
            signal = "EXTREME_FEAR"  # still falling — wait for bounce
            score  = 1
        elif current > 75 and current > prev_3d:
            signal = "OVERBOUGHT"    # extreme greed, reduce
            score  = 0
        elif current > 75:
            signal = "GREED"
            score  = 0
        elif current < 50:
            signal = "FEAR"          # mild fear, slight bullish bias
            score  = 1
        else:
            signal = "NEUTRAL"
            score  = 1

        return {
            "score_value":   current,
            "label":         label,
            "3day_avg":      round(prev_3d, 1),
            "trend":         "UP" if current > prev_3d else "DOWN",
            "signal":        signal,
            "score":         score,
            "interpretation": f"Fear&Greed: {current}/100 ({label}), 3d avg: {prev_3d:.0f} → {signal}",
        }
    except Exception as e:
        print(f"[institutional] Fear&Greed error: {e}")
        return {"score_value": 50, "label": "Neutral", "signal": "NEUTRAL", "score": 1, "interpretation": "Data unavailable"}


# ── 3. BTC DOMINANCE ─────────────────────────────────────────────
def get_btc_dominance() -> dict:
    """
    BTC market cap dominance from CoinGecko (free, no key).
    Tracks which phase of the crypto cycle we are in.

    Phases:
      BTC.D > 60%:           BTC accumulation phase — trade BTC only
      BTC.D 54-60% falling:  ETH/major alt rotation — BTC + ETH signals
      BTC.D < 54% falling:   Alt season — broader opportunities
      BTC.D rising any level: BTC strength, avoid alts
    """
    try:
        r = requests.get(
            "https://api.coingecko.com/api/v3/global",
            timeout=10
        )
        r.raise_for_status()
        btc_d = float(r.json()["data"]["market_cap_percentage"]["btc"])
        eth_d = float(r.json()["data"]["market_cap_percentage"]["eth"])

        if btc_d > 60:
            phase  = "BTC_ONLY"
            signal = "HOLD_ALTS"
            score  = 1            # still tradeable if BTC signal fires
        elif 54 < btc_d <= 60:
            phase  = "ETH_ROTATION"
            signal = "BTC_ETH_OK"
            score  = 2
        elif btc_d <= 54:
            phase  = "ALT_SEASON"
            signal = "BROAD_OPPORTUNITY"
            score  = 2
        else:
            phase  = "UNKNOWN"
            signal = "NEUTRAL"
            score  = 1

        return {
            "btc_dominance": round(btc_d, 2),
            "eth_dominance": round(eth_d, 2),
            "phase":         phase,
            "signal":        signal,
            "score":         score,
            "interpretation": f"BTC.D: {btc_d:.1f}% | Phase: {phase} → {signal}",
        }
    except Exception as e:
        print(f"[institutional] BTC dominance error: {e}")
        return {"btc_dominance": 55, "phase": "UNKNOWN", "signal": "NEUTRAL", "score": 1, "interpretation": "Data unavailable"}


# ── 4. MACRO FILTER (DXY + VIX) ──────────────────────────────────
def get_macro_signals() -> dict:
    """
    Dollar Index (DXY) and VIX via yfinance (free).

    Key correlations:
      DXY falling + VIX < 20 = risk-on, crypto tailwind → BULLISH
      DXY rising  + VIX > 30 = risk-off, crypto headwind → BEARISH
      VIX > 30 alone          = immediate risk-off warning

    DXY RSI:
      < 40 = oversold dollar → crypto bullish
      > 65 = strong dollar → crypto headwind
    """
    try:
        dxy = yf.download("DX-Y.NYB", period="30d", interval="1d", progress=False)
        vix = yf.download("^VIX",     period="5d",  interval="1d", progress=False)

        current_vix = float(vix["Close"].iloc[-1])

        # RSI on DXY (14-period)
        delta  = dxy["Close"].diff()
        gain   = delta.clip(lower=0).rolling(14).mean()
        loss   = (-delta.clip(upper=0)).rolling(14).mean()
        rs     = gain / loss
        dxy_rsi = float((100 - (100 / (1 + rs))).iloc[-1])

        current_dxy = float(dxy["Close"].iloc[-1])

        # Signal
        if dxy_rsi < 40 and current_vix < 20:
            signal = "MACRO_BULL"
            score  = 2
        elif dxy_rsi > 65 or current_vix > 30:
            signal = "MACRO_BEAR"
            score  = 0
        elif current_vix > 25:
            signal = "ELEVATED_RISK"
            score  = 0
        else:
            signal = "MACRO_NEUTRAL"
            score  = 1

        return {
            "dxy":             round(current_dxy, 2),
            "dxy_rsi":         round(dxy_rsi, 1),
            "vix":             round(current_vix, 1),
            "signal":          signal,
            "score":           score,
            "interpretation":  f"DXY: {current_dxy:.1f} (RSI:{dxy_rsi:.0f}) | VIX: {current_vix:.1f} → {signal}",
        }
    except Exception as e:
        print(f"[institutional] Macro error: {e}")
        return {"dxy": 0, "vix": 0, "signal": "NEUTRAL", "score": 1, "interpretation": "Data unavailable"}


# ── 5. OPTIONS MAX PAIN (Deribit) ─────────────────────────────────
def get_max_pain(coin: str = "BTC") -> dict:
    """
    Fetch BTC/ETH options data from Deribit public API (free, no auth).
    Calculate max pain — the strike price where most options expire worthless.
    Price gravitates toward max pain in the 48-72h before weekly/monthly expiry.

    Signal:
      Current price ABOVE max pain → selling pressure expected (bearish)
      Current price BELOW max pain → buying support expected (bullish)
      Expiry within 48h            → max pain magnetic effect strongest
    """
    try:
        # Get current price
        ticker = yf.download(
            "BTC-USD" if coin == "BTC" else "ETH-USD",
            period="1d", interval="1h", progress=False
        )
        current_price = float(ticker["Close"].iloc[-1])

        # Get all option instruments from Deribit
        r = requests.get(
            "https://www.deribit.com/api/v2/public/get_instruments",
            params={"currency": coin, "kind": "option", "expired": False},
            timeout=10
        )
        r.raise_for_status()
        instruments = r.json().get("result", [])

        if not instruments:
            return {"signal": "NEUTRAL", "score": 1, "interpretation": "No options data"}

        # Find nearest weekly expiry
        now = datetime.utcnow()
        expiries = {}
        for inst in instruments:
            exp_ts = inst.get("expiration_timestamp", 0) / 1000
            exp_dt = datetime.utcfromtimestamp(exp_ts)
            days_to_exp = (exp_dt - now).days
            if 0 <= days_to_exp <= 7:  # within next week
                strike = inst.get("strike", 0)
                if strike not in expiries:
                    expiries[strike] = {"calls": 0, "puts": 0, "exp_dt": exp_dt}

        if not expiries:
            return {"signal": "NEUTRAL", "score": 1, "interpretation": "No near-term expiry"}

        # Get open interest for each strike
        for strike in list(expiries.keys())[:20]:  # limit API calls
            try:
                r2 = requests.get(
                    "https://www.deribit.com/api/v2/public/get_order_book_by_instrument_id",
                    params={
                        "instrument_name": f"{coin}-{list(expiries.values())[0]['exp_dt'].strftime('%d%b%y').upper()}-{int(strike)}-C"
                    },
                    timeout=5
                )
                if r2.status_code == 200:
                    oi = r2.json().get("result", {}).get("open_interest", 0)
                    expiries[strike]["calls"] += float(oi)
            except Exception:
                pass

        # Simple max pain: strike with highest total OI
        if expiries:
            max_pain_strike = max(expiries, key=lambda s: expiries[s]["calls"] + expiries[s].get("puts", 0))
            distance_pct    = ((current_price - max_pain_strike) / max_pain_strike) * 100

            nearest_exp = min(expiries.values(), key=lambda x: x["exp_dt"])
            hours_to_exp = (nearest_exp["exp_dt"] - now).total_seconds() / 3600
            near_expiry  = hours_to_exp < 48

            if distance_pct > 3 and near_expiry:
                signal = "BEARISH"  # price well above max pain, should pull down
                score  = 0
            elif distance_pct < -3 and near_expiry:
                signal = "BULLISH"  # price below max pain, should push up
                score  = 2
            else:
                signal = "NEUTRAL"
                score  = 1

            return {
                "max_pain":       max_pain_strike,
                "current_price":  current_price,
                "distance_pct":   round(distance_pct, 1),
                "hours_to_expiry":round(hours_to_exp, 0),
                "near_expiry":    near_expiry,
                "signal":         signal,
                "score":          score,
                "interpretation": f"Max pain: ${max_pain_strike:,.0f} | Price: ${current_price:,.0f} ({distance_pct:+.1f}%) → {signal}",
            }

    except Exception as e:
        print(f"[institutional] Max pain error: {e}")

    return {"max_pain": 0, "signal": "NEUTRAL", "score": 1, "interpretation": "Options data unavailable"}


# ── COMPOSITE SCORE ───────────────────────────────────────────────
def get_composite_score(symbol: str = "BTCUSDT") -> dict:
    """
    Run all 5 institutional signals and return composite score 0-10.

    Score interpretation:
      8-10: STRONG signal — full size trade
       6-7: MODERATE — half size
       4-5: WEAK — skip or very small
       0-3: AGAINST market conditions — do NOT trade
    """
    coin = "BTC" if "BTC" in symbol else "ETH"

    print(f"[institutional] Fetching signals for {symbol}...")

    funding  = get_funding_rate(symbol)
    fg       = get_fear_greed()
    dom      = get_btc_dominance()
    macro    = get_macro_signals()
    options  = get_max_pain(coin)

    total_score = (
        funding["score"] +
        fg["score"]      +
        dom["score"]     +
        macro["score"]   +
        options["score"]
    )

    # Max possible = 2+2+2+2+2 = 10
    if total_score >= 8:
        verdict = "STRONG — Trade full size"
        trade   = True
    elif total_score >= 6:
        verdict = "MODERATE — Trade half size"
        trade   = True
    elif total_score >= 4:
        verdict = "WEAK — Skip this trade"
        trade   = False
    else:
        verdict = "AGAINST CONDITIONS — Do NOT trade"
        trade   = False

    return {
        "composite_score": total_score,
        "max_score":        10,
        "verdict":          verdict,
        "should_trade":     trade,
        "signals": {
            "funding":   funding,
            "fear_greed":fg,
            "dominance": dom,
            "macro":     macro,
            "options":   options,
        },
        "breakdown": (
            f"Funding:{funding['score']}/2 | "
            f"F&G:{fg['score']}/2 | "
            f"BTC.D:{dom['score']}/2 | "
            f"Macro:{macro['score']}/2 | "
            f"Options:{options['score']}/2"
        ),
    }


if __name__ == "__main__":
    result = get_composite_score("BTCUSDT")
    print(f"\n{'='*60}")
    print(f"COMPOSITE SCORE: {result['composite_score']}/10")
    print(f"VERDICT: {result['verdict']}")
    print(f"BREAKDOWN: {result['breakdown']}")
    print(f"\nDETAILS:")
    for name, sig in result["signals"].items():
        print(f"  {name:<12}: {sig['interpretation']}")
    print(f"{'='*60}\n")
