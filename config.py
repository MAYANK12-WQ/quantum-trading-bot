import os
from dotenv import load_dotenv

load_dotenv()

# ── API Keys ──────────────────────────────────────────────
GROQ_API_KEY        = os.getenv("GROQ_API_KEY", "")
GEMINI_API_KEY      = os.getenv("GEMINI_API_KEY", "")
COINDCX_API_KEY     = os.getenv("COINDCX_API_KEY", "")
COINDCX_SECRET_KEY  = os.getenv("COINDCX_SECRET_KEY", "")
TELEGRAM_BOT_TOKEN  = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID    = os.getenv("TELEGRAM_CHAT_ID", "")

# ── Mode ──────────────────────────────────────────────────
PAPER_TRADING       = os.getenv("PAPER_TRADING", "true").lower() == "true"
STARTING_BALANCE    = float(os.getenv("STARTING_BALANCE", "500"))

# ── Trading Pairs (Binance symbols for data) ──────────────
SYMBOLS = ["BTCUSDT", "ETHUSDT"]

# ── Timeframe ─────────────────────────────────────────────
CANDLE_INTERVAL     = "15m"     # 15-minute candles
CANDLES_REQUIRED    = 200       # history needed for indicators
BOT_CYCLE_MINUTES   = 15        # how often the bot runs

# ── Risk Management ───────────────────────────────────────
RISK_PER_TRADE_PCT  = 0.05      # 5% of balance per trade (Phase 1)
MAX_OPEN_POSITIONS  = 2         # max concurrent trades
DAILY_LOSS_LIMIT    = 0.15      # stop trading if -15% today
STOP_LOSS_PCT       = 0.05      # 5% stop loss per trade
TAKE_PROFIT_PCT     = 0.10      # 10% take profit per trade (2:1 ratio)
MIN_CONFIDENCE      = 65        # Groq must be >= 65% confident to trade

# ── AI Models ─────────────────────────────────────────────
GROQ_MODEL          = "llama-3.3-70b-versatile"
GEMINI_MODEL        = "gemini-1.5-flash"          # free tier: 15 RPM, 1500 RPD

# ── Data Paths ────────────────────────────────────────────
DATA_DIR            = os.path.join(os.path.dirname(__file__), "data")
TRADES_FILE         = os.path.join(DATA_DIR, "trades.json")
BALANCE_FILE        = os.path.join(DATA_DIR, "paper_balance.json")
PERFORMANCE_FILE    = os.path.join(DATA_DIR, "performance.json")

# ── Binance Public API (free, no auth) ────────────────────
BINANCE_BASE_URL    = "https://api.binance.com/api/v3"

# ── CoinDCX API ───────────────────────────────────────────
COINDCX_BASE_URL    = "https://api.coindcx.com"
