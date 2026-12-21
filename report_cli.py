import logging
import sys

from report.config import API_ID, API_HASH, LOG_FILE

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[logging.FileHandler(LOG_FILE, encoding="utf-8"), logging.StreamHandler()],
)

from report.menu import menu

if __name__ == "__main__":
    if not API_ID or not API_HASH:
        print("Задай API_ID и API_HASH:")
        print("  export API_ID=1234567")
        print("  export API_HASH=abcdef1234567890")
        sys.exit(1)
    menu()