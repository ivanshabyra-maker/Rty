# proxies.py — парсинг и конвертация прокси под Telethon
from urllib.parse import urlparse
from config import PROXIES_FILE


def load_proxies() -> list[dict]:
    if not PROXIES_FILE.exists():
        return []
    out = []
    for line in PROXIES_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parsed = _parse_line(line)
        if parsed:
            out.append(parsed)
    return out


def _parse_line(line: str) -> dict | None:
    if "://" in line:
        u = urlparse(line)
        if not u.hostname or not u.port:
            print(f"⚠️ пропущен прокси (нет host/port): {line}")
            return None
        scheme = (u.scheme or "http").lower()
        return {
            "host": u.hostname,
            "port": u.port,
            "user": u.username,
            "pass": u.password,
            "scheme": scheme,
        }

    parts = line.split(":")
    if len(parts) == 2 and parts[1].isdigit():
        return {"host": parts[0], "port": int(parts[1]),
                "user": None, "pass": None, "scheme": "http"}

    if len(parts) >= 4 and parts[1].isdigit():
        return {"host": parts[0], "port": int(parts[1]),
                "user": parts[2], "pass": ":".join(parts[3:]), "scheme": "http"}

    print(f"⚠️ пропущен прокси (непонятный формат): {line}")
    return None


def proxy_to_dict(proxy: dict) -> dict:
    d = {
        "proxy_type": proxy.get("scheme", "http"),
        "addr": proxy["host"],
        "port": proxy["port"],
        "rdns": True,
    }
    if proxy.get("user"):
        d["username"] = proxy["user"]
        d["password"] = proxy["pass"]
    return d


def proxy_label(proxy: dict) -> str:
    if proxy.get("user"):
        return f"{proxy['host']}:{proxy['port']}:{proxy['user']}"
    return f"{proxy['host']}:{proxy['port']}"