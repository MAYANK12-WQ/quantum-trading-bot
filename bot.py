# -*- coding: utf-8 -*-
import os
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

"""
bot.py
Main trading bot orchestrator.
Runs every 15 minutes. Full cycle:
  1. Fetch market data (free Binance public API)
  2. Check risk gates
  3. Ask Groq AI for trade decision
  4. Execute on paper (or live once KYC done)
  5. Check open positions for stop-loss / take-profit
  6. Send Telegram alert
"""

import time
import schedule
from datetime import datetime

import signals
import ai_brain
import agent_swarm
import paper_trading
import telegram_alerts
import signal_logger
import institutional_signals
from data_guardian import DataGuardian
from risk_manager import RiskManager
from config import SYMBOLS, PAPER_TRADING, BOT_CYCLE_MINUTES

risk     = RiskManager()
guardian = DataGuardian()


def run_cycle():
    print(f"\n{'='*50}")
    print(f"[bot] Cycle started at {datetime.now().strftime('%H:%M:%S')}")

    state     = paper_trading.load_state()
    portfolio = paper_trading.get_portfolio(state)

    # ── Step 1: Check existing positions for SL/TP ────────
    current_prices = {}
    for symbol in SYMBOLS:
        data = signals.get_market_data(symbol)
        if data:
            current_prices[symbol] = data["price"]

    if state["open_positions"]:
        closed_trades = paper_trading.check_and_close_positions(state, current_prices)
        for trade in closed_trades:
            mode = "PAPER" if PAPER_TRADING else "LIVE"
            telegram_alerts.trade_closed(trade, mode)
            # Log stop-loss failures for pattern analysis
            signal_logger.log_failure(trade, current_prices)
            pnl_emoji = "✅" if trade["pnl_inr"] > 0 else "❌"
            print(
                f"[bot] {pnl_emoji} Position closed: {trade['symbol']} "
                f"P&L ₹{trade['pnl_inr']:+.2f} ({trade['pnl_pct']:+.1f}%) "
                f"via {trade['close_reason']}"
            )
        # Reload state after closes
        state     = paper_trading.load_state()
        portfolio = paper_trading.get_portfolio(state)

    # ── Step 2: Look for new trade opportunities ──────────
    for symbol in SYMBOLS:
        # Skip if we already have a position in this symbol
        if symbol in state["open_positions"]:
            print(f"[bot] {symbol}: position already open — skipping")
            continue

        market_data = signals.get_market_data(symbol)
        if market_data is None:
            print(f"[bot] {symbol}: failed to fetch data — skipping")
            continue

        print(
            f"[bot] {symbol}: price={market_data['price']} "
            f"RSI={market_data['rsi']} "
            f"trend={market_data['trend'].split(' ')[0]}"
        )

        # Risk gate
        allowed, reason = risk.can_trade(portfolio)
        if not allowed:
            print(f"[bot] Risk gate blocked: {reason}")
            break

        # ── Institutional signal gate ─────────────────────
        inst = institutional_signals.get_composite_score(symbol)
        print(
            f"[bot] {symbol}: Institutional score {inst['composite_score']}/10 — "
            f"{inst['verdict']} | {inst['breakdown']}"
        )
        if not inst["should_trade"]:
            print(f"[bot] {symbol}: Institutional gate blocked — score {inst['composite_score']}/10 < 6. Skipping.")
            signal_logger.log_signal(market_data, {
                "action": "HOLD",
                "confidence": 0,
                "reason": f"Institutional score {inst['composite_score']}/10 below minimum 6 — {inst['verdict']}",
                "stop_loss_pct": 0.05,
                "take_profit_pct": 0.10,
            }, portfolio, False)
            continue

        # ── Run 4-agent swarm debate ──────────────────────
        decision = agent_swarm.run_swarm(market_data, portfolio, inst)
        print(
            f"[bot] SWARM decision: {decision['action']} "
            f"({decision['confidence']}%) — {decision['reason']}"
        )

        # ── LOG EVERY SIGNAL (win, loss, or hold) ─────────
        trade_placed = decision["action"] != "HOLD"
        signal_logger.log_signal(market_data, decision, portfolio, trade_placed)

        if decision["action"] == "HOLD":
            continue

        # Calculate position
        size_inr    = risk.position_size(portfolio["balance"])
        entry_price = market_data["price"]
        stop_loss   = risk.stop_loss_price(entry_price, decision["action"], decision["stop_loss_pct"])
        take_profit = risk.take_profit_price(entry_price, decision["action"], decision["take_profit_pct"])

        # Execute
        if PAPER_TRADING:
            position = paper_trading.open_position(
                state, symbol,
                action      = decision["action"],
                price       = entry_price,
                size_inr    = size_inr,
                stop_loss   = stop_loss,
                take_profit = take_profit,
                reason      = decision["reason"],
                confidence  = decision["confidence"],
            )
            telegram_alerts.trade_opened(position, mode="PAPER")
            print(
                f"[bot] 📄 PAPER trade opened: {symbol} {decision['action']} "
                f"@ {entry_price} | SL={stop_loss} TP={take_profit} | ₹{size_inr:.2f}"
            )
        else:
            # Live trading — only active after KYC + API keys set
            from executor import CoinDCXExecutor
            ex = CoinDCXExecutor()
            if not ex.is_configured():
                print("[bot] Live trading: CoinDCX API keys not set — skipping")
                continue
            try:
                order = ex.place_order(
                    symbol    = symbol,
                    side      = "buy" if decision["action"] == "BUY" else "sell",
                    amount_inr= size_inr,
                    price     = entry_price,
                )
                position = paper_trading.open_position(
                    state, symbol,
                    action      = decision["action"],
                    price       = entry_price,
                    size_inr    = size_inr,
                    stop_loss   = stop_loss,
                    take_profit = take_profit,
                    reason      = decision["reason"],
                    confidence  = decision["confidence"],
                )
                telegram_alerts.trade_opened(position, mode="LIVE")
                print(f"[bot] 💰 LIVE trade placed: {order}")
            except Exception as e:
                print(f"[bot] Live execution error: {e}")
                telegram_alerts.system_alert(f"Live trade failed for {symbol}: {e}")

        # Refresh portfolio after trade
        portfolio = paper_trading.get_portfolio(paper_trading.load_state())

    # ── Step 3: Print current state ───────────────────────
    state     = paper_trading.load_state()
    portfolio = paper_trading.get_portfolio(state)
    total     = state.get("total_trades", 0)
    wins      = state.get("winning_trades", 0)
    win_rate  = (wins / total * 100) if total > 0 else 0

    print(
        f"[bot] Balance: {portfolio['balance']:.2f} INR | "
        f"Today: {portfolio['daily_pnl_pct']:+.1f}% | "
        f"Total: {portfolio['total_pnl_pct']:+.1f}% | "
        f"Win rate: {win_rate:.0f}% ({wins}/{total})"
    )
    print(f"[bot] Cycle complete. Next run in {BOT_CYCLE_MINUTES} minutes.\n")

    # Trigger daily backup if we crossed midnight
    guardian.on_cycle_complete()


def send_daily_summary():
    """Send a daily summary to Telegram at 9pm."""
    state     = paper_trading.load_state()
    portfolio = paper_trading.get_portfolio(state)
    total     = state.get("total_trades", 0)
    wins      = state.get("winning_trades", 0)
    win_rate  = (wins / total * 100) if total > 0 else 0
    mode      = "PAPER" if PAPER_TRADING else "LIVE"
    telegram_alerts.daily_summary(portfolio, win_rate, mode)


if __name__ == "__main__":
    import signal as _signal

    mode    = "PAPER" if PAPER_TRADING else "LIVE"
    state   = paper_trading.load_state()
    balance = state["balance"]

    print(f"""
+==========================================+
|      AI Trading Bot + Agent Swarm        |
+==========================================+
|  Mode   : {mode:<31}|
|  Balance: {balance:<31.2f}|
|  Pairs  : BTC/USDT, ETH/USDT            |
|  Cycle  : Every {BOT_CYCLE_MINUTES} minutes                  |
|  Agents : Technical+Macro+Sentiment      |
|           +Orchestrator (4-agent swarm)  |
+==========================================+
""")

    # Data guardian: log session start + show resume report
    guardian.session_start()

    # Graceful shutdown: save session log on Ctrl+C
    def _shutdown(sig, frame):
        print("\n[bot] Shutting down gracefully...")
        guardian.session_end()
        import sys; sys.exit(0)

    _signal.signal(_signal.SIGINT, _shutdown)

    telegram_alerts.bot_started(mode, balance)

    # Run immediately on start
    run_cycle()

    # Then schedule every N minutes
    schedule.every(BOT_CYCLE_MINUTES).minutes.do(run_cycle)
    schedule.every().day.at("21:00").do(send_daily_summary)

    while True:
        schedule.run_pending()
        time.sleep(60)
