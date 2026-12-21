import os
from pathlib import Path

API_ID = 34915230
API_HASH = "9893f131bed532274ab7e3f193dfb55d"
BOT_TOKEN = "9179195182:AAHECXkUJuX7vSGyfQwhKECAKuBNgD8_TXs"
ADMIN_IDS = [8535786832]

BASE_DIR = Path(__file__).resolve().parent

# Railway Volume монтируется в /app/data
DATA_DIR = Path(os.environ.get("DATA_DIR", "/app/data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)

# сессии лежат в /app/sessions (как у тебя сейчас)
SESSIONS_DIR = BASE_DIR / "sessions"
SESSIONS_DIR.mkdir(exist_ok=True)

# баннеры/стикеры — на Volume
BANNERS_DIR = DATA_DIR / "banners"
BANNERS_DIR.mkdir(exist_ok=True)

STICKERS_DIR = DATA_DIR / "stickers"
STICKERS_DIR.mkdir(exist_ok=True)

PROXIES_FILE = BASE_DIR / "proxies.txt"
USERS_FILE = DATA_DIR / "users.json"
PROMOS_FILE = DATA_DIR / "promos.json"
SETTINGS_FILE = DATA_DIR / "settings.json"
LOG_FILE = DATA_DIR / "report.log"

REPORTS_PER_SESSION = 3
SUB_DAYS_DEFAULT = 3

INFO_URL = "https://telegra.ph/Instrukciya-po-ispolzovaniyu-metodov-12-04"
PAYMENT_CONTACT = "@bluckeckxor"

BUY_TIERS = [
    ("1 день", 50, "0.75$", "https://t.me/xrocket?start=inv_zfbp3GLUCJ8gXXl"),
    ("3 дня", 75, "1.2$", "https://t.me/xrocket?start=inv_oq2Pznrn3jeKM4o"),
    ("7 дней", 150, "2.3$", "https://t.me/xrocket?start=inv_WUQcqf1cj7sZ4M4"),
    ("30 дней", 400, "6.4$", "https://t.me/xrocket?start=inv_OXSryQZZBaLLc8l"),
    ("Навсегда", 600, "7.50$", "https://t.me/xrocket?start=inv_D51z2mjIafjs7PO"),
]
