"""
telegram_alerts.py
Sends trade alerts and daily summaries to your Telegram.

Setup (2 min):
1. Message @BotFather on Telegram → /newbot → copy token
2. Message your new bot once (so it can message you back)
3. Visit: https://api.telegram.org/bot<TOKEN>/getUpdates
4. Copy the "id" from "chat" object
5. Paste both into .env
"""

import requests
from config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID


def _send(text: str):
    """Send a message via Telegram Bot API."""
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print(f"[telegram] (not configured) {text}")
        return
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        requests.post(url, json={
            "chat_id":    TELEGRAM_CHAT_ID,
            "text":       text,
            "parse_mode": "HTML",
        }, timeout=10)
    except Exception as e:
        print(f"[telegram] Failed to send: {e}")


def trade_opened(position: dict, mode: str = "PAPER"):
    emoji  = "🟢" if position["action"] == "BUY" else "🔴"
    label  = f"[{mode}]"
    _send(
        f"{emoji} <b>Trade Opened {label}</b>\n"
        f"Symbol:      {position['symbol']}\n"
        f"Action:      {position['action']}\n"
        f"Entry:       {position['entry_price']}\n"
        f"Size:        ₹{position['size_inr']:.2f}\n"
        f"Stop Loss:   {position['stop_loss']}\n"
        f"Take Profit: {position['take_profit']}\n"
        f"Confidence:  {position['confidence']}%\n"
        f"Reason:      {position['reason']}"
    )


def trade_closed(trade: dict, mode: str = "PAPER"):
    won   = trade["pnl_inr"] > 0
    emoji = "✅" if won else "❌"
    label = f"[{mode}]"
    _send(
        f"{emoji} <b>Trade Closed {label}</b>\n"
        f"Symbol:  {trade['symbol']}\n"
        f"Action:  {trade['action']}\n"
        f"Entry:   {trade['entry_price']} → Exit: {trade['exit_price']}\n"
        f"P&L:     ₹{trade['pnl_inr']:+.2f} ({trade['pnl_pct']:+.1f}%)\n"
        f"Reason:  {trade['close_reason'].replace('_', ' ').title()}"
    )


def daily_summary(portfolio: dict, win_rate: float, mode: str = "PAPER"):
    pnl     = portfolio["total_pnl"]
    pnl_pct = portfolio["total_pnl_pct"]
    emoji   = "📈" if pnl >= 0 else "📉"
    label   = f"[{mode}]"
    _send(
        f"{emoji} <b>Daily Summary {label}</b>\n"
        f"Balance:     ₹{portfolio['balance']:.2f}\n"
        f"Today P&L:   ₹{portfolio['daily_pnl']:+.2f} ({portfolio['daily_pnl_pct']:+.1f}%)\n"
        f"Total P&L:   ₹{pnl:+.2f} ({pnl_pct:+.1f}%)\n"
        f"Win Rate:    {win_rate:.0f}%\n"
        f"Open Pos:    {portfolio['open_positions']}"
    )


def system_alert(message: str):
    _send(f"⚠️ <b>System Alert</b>\n{message}")


def bot_started(mode: str, balance: float):
    label = "📄 PAPER TRADING" if mode == "PAPER" else "💰 LIVE TRADING"
    _send(
        f"🤖 <b>Trading Bot Started</b>\n"
        f"Mode:    {label}\n"
        f"Balance: ₹{balance:.2f}\n"
        f"Pairs:   BTC/USDT, ETH/USDT\n"
        f"Cycle:   Every 15 minutes\n\n"
        f"Bot is running. You'll get alerts on every trade."
    )
