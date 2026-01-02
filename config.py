"""
Configuration Management for AI Forex Trading Bot
Handles environment variables and trading parameters
"""

import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# ============= API KEYS =============
GROQ_API_KEY = os.getenv('GROQ_API_KEY', '')
GROQ_MODEL = "llama-3.3-70b-versatile"  # Extremely strict on formatting, no fluff

# ============= AUTHENTICATION =============
AUTH_SECRET_KEY = os.getenv('AUTH_SECRET_KEY', 'default-secret-key-change-in-production')
ADMIN_EMAIL = "admin@mail.com"
ADMIN_PASSWORD = "Password@9850"

# ============= TELEGRAM CONFIGURATION =============
TELEGRAM_BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN', '')
TELEGRAM_CHAT_ID = os.getenv('TELEGRAM_CHAT_ID', '')

# ============= MT5 CONFIGURATION =============
MT5_LOGIN = os.getenv('MT5_LOGIN', '')
MT5_PASSWORD = os.getenv('MT5_PASSWORD', '')
MT5_SERVER = os.getenv('MT5_SERVER', '')

# Trading Symbols
SYMBOLS = ['EURUSD#', 'GOLD#']
DEFAULT_SYMBOL = 'EURUSD#'

# ============= TRADING PARAMETERS =============
# Risk Management (Enterprise Grade)
MAX_RISK_PERCENT = 1.0  # Risk 1.0% of account balance per trade
MAX_OPEN_TRADES = 1     # Maximum number of simultaneous trades
LOT_SIZE = 0.01          # Fallback lot size if calculation fails

# Stop Loss & Take Profit (in pips)
STOP_LOSS_PIPS = 5
TAKE_PROFIT_PIPS = 10

# ============= ENTERPRISE LOGIC =============
ENABLE_H1_FILTER = True      # Block M5 trades against H1 trend
RISK_PER_TRADE_PERCENT = 1.0  # Dynamic lot calculation base

# ============= TRADING LOOP SETTINGS =============
TIMEZONE = 'Asia/Dhaka'  # User local timezone
LOOP_INTERVAL_MINUTES = 3  # Scalping: Check every 3 minutes
TIMEFRAME = 'M5'  # 5-minute candles for analysis

# ============= CHART AESTHETICS (TRADINGVIEW STYLE) =============
TV_CHART_BG = "#131722"      # Deep Slate (TV Standard)
TV_UP_CANDLE = "#26a69a"    # Mint Green
TV_DOWN_CANDLE = "#ef5350"  # Rose Red
TV_GRID_COLOR = "rgba(42, 46, 57, 0.5)"
TV_TEXT_COLOR = "#d1d4dc"

# ============= TECHNICAL INDICATORS =============
RSI_PERIOD = 14
SMA_PERIOD = 20
BB_PERIOD = 20
BB_STD = 2

# ============= DATABASE =============
DATABASE_PATH = 'trading_bot.db'

# ============= AI PROMPT TEMPLATE =============
DEFAULT_AI_PROMPT = """Analyze this setup like a fun, expert trader.
Symbol: {symbol} | Price: {price} | RSI: {rsi} | SMA: {sma} | BB: {bb_upper}/{bb_middle}/{bb_lower}

Rules:
1. NO introduction or filler.
2. START with ACTION: [BUY/SELL/HOLD]
3. REASON must be one simple, fun sentence using the technical data (RSI, SMA, or BB).

Example REASON: "RSI is chilling below 60 while price dances above the SMA, so we wait!"
"""

# ============= LOGGING =============
LOG_LEVEL = 'INFO'
LOG_FORMAT = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
