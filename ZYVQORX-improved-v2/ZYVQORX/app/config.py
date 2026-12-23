import os
from dotenv import load_dotenv

load_dotenv()

def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
ALLOWED_USER_ID = _int("TELEGRAM_ALLOWED_USER_ID", 0)
MARKET_DATA_PROVIDER = os.getenv("MARKET_DATA_PROVIDER", "none").strip().lower()
TWELVE_DATA_API_KEY = os.getenv("TWELVE_DATA_API_KEY", "").strip()
FOREX_SYMBOLS = [s.strip() for s in os.getenv("FOREX_SYMBOLS", "EUR/USD,GBP/USD").split(",") if s.strip()]
ENABLE_OTC = os.getenv("ENABLE_OTC", "false").lower() == "true"
SCAN_INTERVAL_SECONDS = max(30, _int("SCAN_INTERVAL_SECONDS", 60))
MIN_SIGNAL_SCORE = min(100, max(50, _int("MIN_SIGNAL_SCORE", 80)))
