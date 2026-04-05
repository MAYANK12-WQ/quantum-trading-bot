<div align="center">

```
╔═══════════════════════════════════════════════════════════════════╗
║                                                                   ║
║    ██████╗ ██╗   ██╗ █████╗ ███╗   ██╗████████╗██╗   ██╗███╗    ║
║   ██╔═══██╗██║   ██║██╔══██╗████╗  ██║╚══██╔══╝██║   ██║████╗   ║
║   ██║   ██║██║   ██║███████║██╔██╗ ██║   ██║   ██║   ██║██╔██╗  ║
║   ██║▄▄ ██║██║   ██║██╔══██║██║╚██╗██║   ██║   ██║   ██║██║╚██╗ ║
║   ╚██████╔╝╚██████╔╝██║  ██║██║ ╚████║   ██║   ╚██████╔╝██║ ╚██╗║
║    ╚══▀▀═╝  ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═══╝   ╚═╝    ╚═════╝ ╚═╝  ╚═╝║
║                                                                   ║
║              🤖 AI-POWERED CRYPTO TRADING BOT                    ║
║         Groq LLM  ×  Technical Analysis  ×  Auto-Execution       ║
╚═══════════════════════════════════════════════════════════════════╝
```

<img src="https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white"/>
<img src="https://img.shields.io/badge/Groq-Llama_3.3_70B-F55036?style=for-the-badge&logo=meta&logoColor=white"/>
<img src="https://img.shields.io/badge/CoinDCX-Live_Trading-00C853?style=for-the-badge&logo=bitcoin&logoColor=white"/>
<img src="https://img.shields.io/badge/Streamlit-Dashboard-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white"/>
<img src="https://img.shields.io/badge/Mode-Paper_Trading-FFA000?style=for-the-badge&logo=shield&logoColor=white"/>
<img src="https://img.shields.io/badge/Status-Active-00E676?style=for-the-badge&logo=statuspage&logoColor=white"/>

> **An autonomous crypto trading system powered by Llama 3.3 70B AI.**
> Analyses live market data every 15 minutes. Executes trades with strict risk management.
> Learns from every signal — wins and losses — to continuously improve.

</div>

---

## ⚡ System Architecture

```mermaid
flowchart TD
    A[🕐 Every 15 Minutes] --> B[📡 Binance Public API\nFree · No Auth Required]
    B --> C{Technical\nIndicators}
    C --> D[📊 RSI 14\nOverbought/Oversold]
    C --> E[📈 MACD 12·26·9\nMomentum]
    C --> F[🎯 Bollinger Bands\nVolatility]
    C --> G[📦 Volume Ratio\nConviction]
    C --> H[📉 EMA 50/200\nTrend Direction]

    D & E & F & G & H --> I[🧠 Groq AI Brain\nLlama 3.3 · 70B\nTemperature: 0.1]

    I --> J{Decision\nEngine}
    J -->|HOLD < 65%| K[⏸ Skip — No Trade\nLog Signal]
    J -->|BUY ≥ 65%| L[🟢 Open Long\nSet SL + TP]
    J -->|SELL ≥ 65%| M[🔴 Open Short\nSet SL + TP]

    L & M --> N{Trading\nMode}
    N -->|PAPER=true| O[📄 Paper Engine\nVirtual Balance]
    N -->|PAPER=false| P[💰 CoinDCX API\nReal Execution]

    O & P --> Q[🛡 Risk Manager\n5% per trade\n15% daily limit]
    Q --> R[📱 Telegram Alert]
    Q --> S[💾 Signal Logger\nEvery Decision Saved]
    S --> T[🔬 Failure Analysis\nPattern Detection]
    T --> U[📊 Streamlit Dashboard\nLive P&L + Equity Curve]
```

---

## 🏗️ Project Structure

```
trading-bot/
│
├── 🧠 ai_brain.py          — Groq Llama 3.3 70B decision engine
├── 📡 signals.py           — Binance market data + 5 indicators
├── 🤖 bot.py               — Main 15-min cycle orchestrator
├── 📄 paper_trading.py     — Virtual trading engine + P&L tracking
├── 💰 executor.py          — CoinDCX live trade execution
├── 🛡️  risk_manager.py     — Position sizing + daily loss limits
├── 📱 telegram_alerts.py   — Real-time trade notifications
├── 🔬 signal_logger.py     — Full signal + failure logging
├── 📊 dashboard.py         — Streamlit live dashboard
├── ⚙️  config.py           — All settings in one place
│
├── data/
│   ├── signals_log.json    — Every signal ever analysed (training data)
│   ├── trades.json         — All closed trades with P&L
│   ├── failures_log.json   — Stop-loss hits with market context
│   └── paper_balance.json  — Current virtual portfolio state
│
├── .env                    — Your API keys (gitignored, never committed)
├── .env.example            — Template with setup instructions
├── requirements.txt        — Python dependencies
└── run.bat                 — One-click Windows launcher
```

---

## 📊 Signal Intelligence

The AI analyses **5 indicators simultaneously** before every decision:

```
┌─────────────────────────────────────────────────────────────────┐
│                    SIGNAL SCORING MATRIX                        │
├──────────────┬────────────┬──────────────┬──────────────────────┤
│  Indicator   │   Bullish  │   Bearish    │    Neutral           │
├──────────────┼────────────┼──────────────┼──────────────────────┤
│  RSI (14)    │   < 30     │    > 70      │    30 – 70           │
│  MACD Hist   │   Rising   │   Falling    │    Near Zero         │
│  BB Position │  Near Low  │  Near High   │    Near Mid          │
│  Volume      │   > 2.0x   │   > 2.0x     │    < 1.5x            │
│  EMA Trend   │ 50 > 200   │  50 < 200    │    Crossing          │
├──────────────┼────────────┼──────────────┼──────────────────────┤
│  Confidence  │  Need 65%+ to trade  │   Below 65% = HOLD       │
└──────────────┴──────────────────────┴──────────────────────────┘
```

---

## 🛡️ Risk Management

```
┌──────────────────────────────────────────────────────────────┐
│                    RISK RULES (Hard Limits)                  │
├─────────────────────────────┬────────────────────────────────┤
│  Risk per trade             │  5% of current balance         │
│  Stop Loss                  │  -5% from entry                │
│  Take Profit                │  +10% from entry (2:1 ratio)   │
│  Max open positions         │  2 simultaneous                │
│  Daily loss limit           │  -15% → bot pauses until tomorrow│
│  Min AI confidence          │  65% (below = HOLD)            │
└─────────────────────────────┴────────────────────────────────┘

Risk/Reward Ratio = 2:1  →  You only need to WIN 34% of trades to profit
```

---

## 📈 Capital Growth Roadmap

```
PHASE 1 ──────────────── PHASE 2 ──────────────── PHASE 3
Paper → ₹500              ₹5,000                  ₹25,000
   │                         │                       │
   ▼                         ▼                       ▼
Prove System            Scale Capital           Go Institutional
Win Rate > 52%          Risk: 3%/trade          Risk: 2%/trade
Profit Factor > 1.3     Target: ₹25,000         Target: ₹1,00,000+
30 days validation      ──────────────          Order Flow Layer

   ₹500 ──→ ₹2,000      ₹5,000 ──→ ₹25,000    ₹25,000 ──→ ₹1,00,000
```

---

## 🔬 Learning System

Every cycle, regardless of outcome, is logged to `data/signals_log.json`:

```json
{
  "timestamp": "2026-04-05 04:33:50",
  "symbol": "BTCUSDT",
  "price": 67354.94,
  "rsi": 52.51,
  "macd_hist": 5.93,
  "vol_ratio": 0.15,
  "trend": "UPTREND",
  "action": "HOLD",
  "confidence": 50,
  "reason": "RSI neutral, volume below average — no conviction"
}
```

After **50+ trades**, the failure analyser detects patterns like:
- *"Bot loses 80% of BUY trades entered when vol_ratio < 1.5"*
- *"MACD crossover without volume spike fails 70% of the time"*
- *"RSI 65–70 entries hit stop-loss more than RSI < 45 entries"*

These insights are used to refine the AI prompt and improve win rate over time.

---

## 🚀 Quick Start

### Prerequisites
- Python 3.10+
- [Groq API Key](https://console.groq.com) — Free, no credit card
- [CoinDCX Account](https://coindcx.com) — For live trading (KYC required)

### Setup (5 minutes)

```bash
# 1. Clone the repo
git clone https://github.com/MAYANK12-WQ/quantum-trading-bot.git
cd quantum-trading-bot

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure keys
copy .env.example .env
notepad .env   # Add your GROQ_API_KEY and CoinDCX keys

# 4. Run the bot
set PYTHONIOENCODING=utf-8
python bot.py

# 5. Open dashboard (separate terminal)
streamlit run dashboard.py
```

### Or just double-click `run.bat` on Windows ↓

---

## 🖥️ Dashboard Preview

```
╔══════════════════════════════════════════════════════════════════╗
║  🤖 AI Trading Bot Dashboard          [📄 PAPER MODE]           ║
╠══════════════════════════════════════════════════════════════════╣
║  Balance     Total Return   Today P&L   Win Rate   Open Pos     ║
║  ₹847.32     +69.4%         +₹23.10     64%        1            ║
╠══════════════════════════════════════════════════════════════════╣
║                                                                  ║
║  EQUITY CURVE                                                    ║
║  900 ┤                                              ╭──          ║
║  800 ┤                                    ╭─────────╯            ║
║  700 ┤                          ╭─────────╯                      ║
║  600 ┤                ╭─────────╯                                ║
║  500 ┼────────────────╯  ← Start                                 ║
║      └──────────────────────────────────────────── time →        ║
║                                                                  ║
╠══════════════════════════════════════════════════════════════════╣
║  OPEN POSITIONS                                                  ║
║  BTCUSDT  BUY  Entry:67,200  SL:63,840  TP:73,920  +₹12.40 ↑   ║
╠══════════════════════════════════════════════════════════════════╣
║  🧠 FAILURE ANALYSIS                                             ║
║  Signals logged: 144  │  Stop-losses: 3                          ║
║  Insight: Volume was 1.1x avg — low conviction moves fail more   ║
╚══════════════════════════════════════════════════════════════════╝
```

---

## ⚙️ Configuration

All settings live in `config.py`:

| Setting | Default | Description |
|---|---|---|
| `PAPER_TRADING` | `true` | Safe mode — no real money |
| `STARTING_BALANCE` | `500` | Virtual starting capital (₹) |
| `RISK_PER_TRADE_PCT` | `0.05` | 5% of balance per trade |
| `STOP_LOSS_PCT` | `0.05` | Exit if -5% from entry |
| `TAKE_PROFIT_PCT` | `0.10` | Exit if +10% from entry |
| `MIN_CONFIDENCE` | `65` | AI must be 65%+ confident |
| `MAX_OPEN_POSITIONS` | `2` | Max concurrent trades |
| `DAILY_LOSS_LIMIT` | `0.15` | Pause if -15% today |
| `BOT_CYCLE_MINUTES` | `15` | Run every 15 minutes |
| `SYMBOLS` | `BTC, ETH` | Trading pairs |

---

## 🔌 Tech Stack

| Layer | Technology | Cost |
|---|---|---|
| AI Brain | Groq — Llama 3.3 70B | **Free** |
| Market Data | Binance Public API | **Free** |
| Trade Execution | CoinDCX API | **Free** (₹2k/year optional) |
| Dashboard | Streamlit | **Free** |
| Alerts | Telegram Bot API | **Free** |
| Language | Python 3.10+ | **Free** |
| **Total** | | **₹0/month** |

---

## 🗺️ Roadmap

- [x] Paper trading engine with full P&L tracking
- [x] Groq AI signal analysis (RSI + MACD + BB + Volume + Trend)
- [x] Signal logger — every cycle archived
- [x] Failure analysis — stop-loss pattern detection
- [x] Streamlit dashboard with equity curve
- [x] CoinDCX live execution (ready, activate with `PAPER_TRADING=false`)
- [ ] Telegram trade alerts
- [ ] Order flow layer (Bookmap integration — Phase 3)
- [ ] Multi-timeframe analysis (1h + 4h + 1d confluence)
- [ ] Backtesting engine on historical data
- [ ] Auto-tune AI prompt based on failure patterns
- [ ] Portfolio rebalancing across 5+ pairs

---

## ⚠️ Disclaimer

This bot is for **educational and research purposes**. Cryptocurrency trading involves significant risk. Never trade with money you cannot afford to lose. Past performance of the paper trading system does not guarantee future results in live trading. Always validate the system thoroughly on paper before deploying real capital.

---

<div align="center">

**Built with discipline. Runs with intelligence. Learns from failure.**

`paper trading` → `validate` → `live trading` → `scale`

⭐ Star this repo if it helps you | 🍴 Fork to build your own version

</div>
