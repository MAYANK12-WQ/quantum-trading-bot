"""
paper_trading.py
Virtual trading engine — simulates trades with fake money.
Real market prices, zero real risk.
Persists state to data/paper_balance.json and data/trades.json.
"""

import json
import os
from datetime import datetime, date
from config import STARTING_BALANCE, TRADES_FILE, BALANCE_FILE, DATA_DIR


def _ensure_data_dir():
    os.makedirs(DATA_DIR, exist_ok=True)


def load_state() -> dict:
    _ensure_data_dir()
    if os.path.exists(BALANCE_FILE):
        with open(BALANCE_FILE) as f:
            return json.load(f)
    return {
        "balance":          STARTING_BALANCE,
        "starting_balance": STARTING_BALANCE,
        "open_positions":   {},     # symbol → position dict
        "daily_start":      str(date.today()),
        "daily_start_bal":  STARTING_BALANCE,
        "total_trades":     0,
        "winning_trades":   0,
    }


def save_state(state: dict):
    _ensure_data_dir()
    with open(BALANCE_FILE, "w") as f:
        json.dump(state, f, indent=2, default=str)


def load_trades() -> list:
    _ensure_data_dir()
    if os.path.exists(TRADES_FILE):
        with open(TRADES_FILE) as f:
            return json.load(f)
    return []


def save_trade(trade: dict):
    _ensure_data_dir()
    trades = load_trades()
    trades.append(trade)
    with open(TRADES_FILE, "w") as f:
        json.dump(trades, f, indent=2, default=str)


def get_portfolio(state: dict) -> dict:
    """Return portfolio summary for the AI brain and risk manager."""
    today = str(date.today())
    if state.get("daily_start") != today:
        state["daily_start"]     = today
        state["daily_start_bal"] = state["balance"]
        save_state(state)

    daily_pnl     = state["balance"] - state["daily_start_bal"]
    daily_pnl_pct = (daily_pnl / state["daily_start_bal"]) * 100 if state["daily_start_bal"] else 0

    return {
        "balance":         state["balance"],
        "open_positions":  len(state["open_positions"]),
        "daily_pnl":       round(daily_pnl, 2),
        "daily_pnl_pct":   round(daily_pnl_pct, 2),
        "total_pnl":       round(state["balance"] - state["starting_balance"], 2),
        "total_pnl_pct":   round(
            (state["balance"] - state["starting_balance"]) / state["starting_balance"] * 100, 2
        ),
    }


def open_position(state: dict, symbol: str, action: str, price: float,
                  size_inr: float, stop_loss: float, take_profit: float,
                  reason: str, confidence: int) -> dict:
    """Open a paper trade."""
    qty = size_inr / price

    position = {
        "id":           f"{symbol}_{int(datetime.now().timestamp())}",
        "symbol":       symbol,
        "action":       action,
        "entry_price":  price,
        "qty":          qty,
        "size_inr":     size_inr,
        "stop_loss":    stop_loss,
        "take_profit":  take_profit,
        "reason":       reason,
        "confidence":   confidence,
        "opened_at":    str(datetime.now()),
        "status":       "open",
    }

    state["open_positions"][symbol] = position
    state["balance"] -= size_inr        # lock capital
    state["total_trades"] += 1
    save_state(state)
    return position


def check_and_close_positions(state: dict, current_prices: dict) -> list[dict]:
    """
    Check if any open positions have hit stop-loss or take-profit.
    Returns list of closed trade dicts.
    """
    closed = []

    for symbol, pos in list(state["open_positions"].items()):
        price = current_prices.get(symbol)
        if price is None:
            continue

        close_reason = None

        if pos["action"] == "BUY":
            if price <= pos["stop_loss"]:
                close_reason = "stop_loss"
            elif price >= pos["take_profit"]:
                close_reason = "take_profit"
        else:  # SELL short
            if price >= pos["stop_loss"]:
                close_reason = "stop_loss"
            elif price <= pos["take_profit"]:
                close_reason = "take_profit"

        if close_reason:
            pnl_inr, closed_trade = _close_position(state, symbol, price, close_reason)
            closed.append(closed_trade)

    return closed


def _close_position(state: dict, symbol: str, exit_price: float,
                    close_reason: str) -> tuple[float, dict]:
    pos = state["open_positions"].pop(symbol)

    if pos["action"] == "BUY":
        pnl_inr = (exit_price - pos["entry_price"]) * pos["qty"]
    else:
        pnl_inr = (pos["entry_price"] - exit_price) * pos["qty"]

    pnl_pct = (pnl_inr / pos["size_inr"]) * 100

    state["balance"] += pos["size_inr"] + pnl_inr  # return capital + P&L
    if pnl_inr > 0:
        state["winning_trades"] += 1

    closed_trade = {
        **pos,
        "exit_price":   exit_price,
        "pnl_inr":      round(pnl_inr, 2),
        "pnl_pct":      round(pnl_pct, 2),
        "close_reason": close_reason,
        "closed_at":    str(datetime.now()),
        "status":       "closed",
    }

    save_state(state)
    save_trade(closed_trade)
    return pnl_inr, closed_trade
