"""
executor.py
Real trade execution via CoinDCX API.
⚠️  LOCKED until KYC is verified and API keys are set in .env
    PAPER_TRADING=false must be set explicitly to activate this.
"""

import hmac
import hashlib
import json
import time
import requests
from config import COINDCX_API_KEY, COINDCX_SECRET_KEY, COINDCX_BASE_URL


class CoinDCXExecutor:

    def is_configured(self) -> bool:
        return bool(COINDCX_API_KEY and COINDCX_SECRET_KEY)

    def _sign(self, body: dict) -> dict:
        """Generate HMAC-SHA256 signature for CoinDCX auth."""
        payload = json.dumps(body, separators=(",", ":"))
        sig = hmac.new(
            COINDCX_SECRET_KEY.encode(),
            payload.encode(),
            hashlib.sha256,
        ).hexdigest()
        return {
            "Content-Type":  "application/json",
            "X-AUTH-APIKEY":  COINDCX_API_KEY,
            "X-AUTH-SIGNATURE": sig,
        }

    def get_balance(self) -> float:
        """Get INR balance from CoinDCX account."""
        if not self.is_configured():
            raise RuntimeError("CoinDCX API keys not configured.")
        body    = {"timestamp": int(time.time() * 1000)}
        headers = self._sign(body)
        resp    = requests.post(
            f"{COINDCX_BASE_URL}/exchange/v1/users/balances",
            json=body, headers=headers, timeout=10,
        )
        resp.raise_for_status()
        balances = resp.json()
        for b in balances:
            if b.get("currency") == "INR":
                return float(b.get("balance", 0))
        return 0.0

    def place_order(self, symbol: str, side: str, amount_inr: float,
                    price: float) -> dict:
        """
        Place a market order on CoinDCX.
        side: 'buy' or 'sell'
        amount_inr: INR value to trade
        """
        if not self.is_configured():
            raise RuntimeError("CoinDCX API keys not configured.")

        # Convert Binance symbol to CoinDCX market (e.g. BTCUSDT → B-BTC_USDT)
        # CoinDCX uses different market codes — map common ones
        market_map = {
            "BTCUSDT": "B-BTC_USDT",
            "ETHUSDT": "B-ETH_USDT",
        }
        market = market_map.get(symbol)
        if not market:
            raise ValueError(f"Symbol {symbol} not mapped for CoinDCX")

        qty = round(amount_inr / price, 8)

        body = {
            "side":         side.lower(),
            "order_type":   "market_order",
            "market":       market,
            "total_quantity": qty,
            "timestamp":    int(time.time() * 1000),
        }
        headers = self._sign(body)
        resp = requests.post(
            f"{COINDCX_BASE_URL}/exchange/v1/orders/create",
            json=body, headers=headers, timeout=10,
        )
        resp.raise_for_status()
        return resp.json()

    def cancel_order(self, order_id: str) -> dict:
        body    = {"id": order_id, "timestamp": int(time.time() * 1000)}
        headers = self._sign(body)
        resp    = requests.delete(
            f"{COINDCX_BASE_URL}/exchange/v1/orders/cancel",
            json=body, headers=headers, timeout=10,
        )
        resp.raise_for_status()
        return resp.json()
