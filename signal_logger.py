"""
signal_logger.py
Logs EVERY cycle — every signal, every AI decision, every HOLD.
This is our training data. After 50+ cycles we can analyse:
  - Which conditions lead to stop-loss hits
  - Which conditions the AI wrongly ignored (missed trades)
  - What confidence threshold actually works
  - When volume/RSI combos fail
"""

import json
import os
from datetime import datetime
from config import DATA_DIR

SIGNALS_FILE = os.path.join(DATA_DIR, "signals_log.json")
FAILURES_FILE = os.path.join(DATA_DIR, "failures_log.json")


def _load(path):
    os.makedirs(DATA_DIR, exist_ok=True)
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return []


def _save(path, data):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, indent=2, default=str)


def log_signal(market_data: dict, decision: dict, portfolio: dict, trade_placed: bool):
    """
    Log every cycle — win, loss, or hold.
    This is the raw dataset we mine for patterns.
    """
    records = _load(SIGNALS_FILE)
    records.append({
        "timestamp":     str(datetime.now()),

        # Market snapshot
        "symbol":        market_data.get("symbol"),
        "price":         market_data.get("price"),
        "rsi":           market_data.get("rsi"),
        "macd":          market_data.get("macd"),
        "macd_hist":     market_data.get("macd_hist"),
        "bb_upper":      market_data.get("bb_upper"),
        "bb_lower":      market_data.get("bb_lower"),
        "vol_ratio":     market_data.get("vol_ratio"),
        "change_1h":     market_data.get("change_1h"),
        "change_24h":    market_data.get("change_24h"),
        "trend":         market_data.get("trend"),

        # AI decision
        "action":        decision.get("action"),
        "confidence":    decision.get("confidence"),
        "reason":        decision.get("reason"),
        "sl_pct":        decision.get("stop_loss_pct"),
        "tp_pct":        decision.get("take_profit_pct"),

        # Portfolio at time of decision
        "balance":       portfolio.get("balance"),
        "daily_pnl_pct": portfolio.get("daily_pnl_pct"),
        "open_positions":portfolio.get("open_positions"),

        # Did we actually trade?
        "trade_placed":  trade_placed,
    })
    _save(SIGNALS_FILE, records)


def log_failure(trade: dict, market_data_at_open: dict = None):
    """
    Log every trade that hit stop-loss with full context.
    This is the most valuable data — tells us exactly when we're wrong.
    """
    if trade.get("close_reason") != "stop_loss":
        return

    failures = _load(FAILURES_FILE)
    failures.append({
        "timestamp":          str(datetime.now()),
        "symbol":             trade.get("symbol"),
        "action":             trade.get("action"),
        "entry_price":        trade.get("entry_price"),
        "exit_price":         trade.get("exit_price"),
        "pnl_inr":            trade.get("pnl_inr"),
        "pnl_pct":            trade.get("pnl_pct"),
        "confidence_at_open": trade.get("confidence"),
        "reason_at_open":     trade.get("reason"),
        "opened_at":          trade.get("opened_at"),
        "closed_at":          trade.get("closed_at"),

        # Market context when we entered — this tells us WHAT WE MISSED
        "rsi_at_open":        market_data_at_open.get("rsi") if market_data_at_open else None,
        "vol_ratio_at_open":  market_data_at_open.get("vol_ratio") if market_data_at_open else None,
        "trend_at_open":      market_data_at_open.get("trend") if market_data_at_open else None,
        "macd_hist_at_open":  market_data_at_open.get("macd_hist") if market_data_at_open else None,
    })
    _save(FAILURES_FILE, failures)


def analyse_failures() -> dict:
    """
    Mine the failures log and return patterns.
    Called from dashboard to show 'what's going wrong'.
    """
    failures = _load(FAILURES_FILE)
    signals  = _load(SIGNALS_FILE)

    if not failures:
        return {"message": "No stop-loss hits yet. Keep running."}

    total_failures = len(failures)

    # Pattern 1: RSI range when we get stopped out
    rsi_values = [f["rsi_at_open"] for f in failures if f.get("rsi_at_open")]
    avg_rsi_fail = sum(rsi_values) / len(rsi_values) if rsi_values else 0

    # Pattern 2: Volume ratio when we get stopped out
    vol_values = [f["vol_ratio_at_open"] for f in failures if f.get("vol_ratio_at_open")]
    avg_vol_fail = sum(vol_values) / len(vol_values) if vol_values else 0

    # Pattern 3: % of failures in downtrend vs uptrend
    downtrend_fails = sum(1 for f in failures if f.get("trend_at_open", "").startswith("DOWN"))
    uptrend_fails   = total_failures - downtrend_fails

    # Pattern 4: Average confidence when we fail
    conf_values = [f["confidence_at_open"] for f in failures if f.get("confidence_at_open")]
    avg_conf_fail = sum(conf_values) / len(conf_values) if conf_values else 0

    # Pattern 5: Most common failure reason keywords
    reasons = [f.get("reason_at_open", "") for f in failures]

    return {
        "total_stop_losses":    total_failures,
        "avg_rsi_at_failure":   round(avg_rsi_fail, 1),
        "avg_volume_at_failure":round(avg_vol_fail, 2),
        "avg_confidence_at_failure": round(avg_conf_fail, 1),
        "failures_in_downtrend": downtrend_fails,
        "failures_in_uptrend":   uptrend_fails,
        "failure_reasons":       reasons[:5],
        "insight": _generate_insight(avg_rsi_fail, avg_vol_fail, avg_conf_fail, downtrend_fails, total_failures),
    }


def _generate_insight(rsi, vol, conf, down_fails, total) -> str:
    """Generate a human-readable insight from failure patterns."""
    insights = []

    if rsi > 60:
        insights.append(f"RSI was {rsi:.0f} (overbought) when we bought — entering too late in a move")
    elif rsi < 35:
        insights.append(f"RSI was {rsi:.0f} when we entered — catching falling knives")

    if vol < 1.2:
        insights.append(f"Volume was only {vol:.1f}x average — low conviction moves fail more often")

    if conf < 70:
        insights.append(f"Average confidence was {conf:.0f}% — raising threshold to 70% may help")

    if total > 0 and (down_fails / total) > 0.6:
        insights.append("Most failures happen in downtrend — bot should avoid buying in downtrend")

    return " | ".join(insights) if insights else "Not enough data yet for clear patterns."


def get_signal_count() -> int:
    return len(_load(SIGNALS_FILE))


def get_failure_count() -> int:
    return len(_load(FAILURES_FILE))
