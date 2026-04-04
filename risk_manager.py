"""
risk_manager.py
All risk rules in one place.
- Position sizing (how much to trade)
- Daily loss limit (stop trading if -15%)
- Max open positions gate
"""

from config import (
    RISK_PER_TRADE_PCT,
    MAX_OPEN_POSITIONS,
    DAILY_LOSS_LIMIT,
)


class RiskManager:

    def can_trade(self, portfolio: dict) -> tuple[bool, str]:
        """Returns (allowed, reason). Checks all risk gates."""

        # Gate 1: Daily loss limit
        if portfolio["daily_pnl_pct"] <= -DAILY_LOSS_LIMIT * 100:
            return False, (
                f"Daily loss limit hit ({portfolio['daily_pnl_pct']:.1f}%). "
                f"Bot paused until tomorrow."
            )

        # Gate 2: Max open positions
        if portfolio["open_positions"] >= MAX_OPEN_POSITIONS:
            return False, (
                f"Max {MAX_OPEN_POSITIONS} open positions reached. "
                f"Waiting for a position to close."
            )

        # Gate 3: Sufficient balance (at least 3× minimum trade)
        min_trade = 10  # ₹10 minimum
        if portfolio["balance"] < min_trade:
            return False, f"Balance ₹{portfolio['balance']:.2f} below minimum ₹{min_trade}."

        return True, "OK"

    def position_size(self, balance: float) -> float:
        """Calculate INR amount to put into one trade."""
        size = balance * RISK_PER_TRADE_PCT
        return round(max(size, 1.0), 2)  # minimum ₹1

    def stop_loss_price(self, entry: float, action: str, sl_pct: float) -> float:
        """Calculate stop-loss price."""
        if action == "BUY":
            return round(entry * (1 - sl_pct), 6)
        else:  # SELL (short)
            return round(entry * (1 + sl_pct), 6)

    def take_profit_price(self, entry: float, action: str, tp_pct: float) -> float:
        """Calculate take-profit price."""
        if action == "BUY":
            return round(entry * (1 + tp_pct), 6)
        else:  # SELL (short)
            return round(entry * (1 - tp_pct), 6)
