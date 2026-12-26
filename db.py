# ============================================================
# db.py — добавлено admin_log_channel в get_settings
# ============================================================
import json
import os
import time
from pathlib import Path

from config import USERS_FILE, PROMOS_FILE, SETTINGS_FILE, SUB_DAYS_DEFAULT, BASE_DIR


def _load(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def resolve_path(p: str) -> str:
    if not p:
        return ""
    if os.path.isabs(p):
        return p
    return str(BASE_DIR / p)


def get_user(uid: int) -> dict:
    users = _load(USERS_FILE)
    u = users.get(str(uid), {})
    return {
        "id": uid,
        "sub_until": u.get("sub_until", 0),
        "is_admin": u.get("is_admin", False),
        "referrer": u.get("referrer"),
        "referrals": u.get("referrals", 0),
        "attacks": u.get("attacks", 0),
        "banned": u.get("banned", False),
        "username": u.get("username", ""),
        "reg_date": u.get("reg_date", 0),
        "cooldown_until": u.get("cooldown_until", 0),
    }


def save_user(uid: int, data: dict) -> None:
    users = _load(USERS_FILE)
    users[str(uid)] = data
    _save(USERS_FILE, users)


def update_user(uid: int, **kwargs) -> dict:
    u = get_user(uid)
    u.update(kwargs)
    save_user(uid, u)
    return u


def is_sub_active(uid: int) -> bool:
    u = get_user(uid)
    return u["sub_until"] == -1 or u["sub_until"] > time.time()


def is_admin(uid: int, admin_ids: list[int]) -> bool:
    return uid in admin_ids or get_user(uid)["is_admin"]


def is_banned(uid: int) -> bool:
    return get_user(uid)["banned"]


def give_sub(uid: int, days: int = SUB_DAYS_DEFAULT, forever: bool = False) -> int:
    u = get_user(uid)
    if forever:
        u["sub_until"] = -1
    else:
        base = time.time() if u["sub_until"] == -1 or u["sub_until"] < time.time() else u["sub_until"]
        u["sub_until"] = base + days * 86400
    save_user(uid, u)
    return u["sub_until"]


def revoke_sub(uid: int) -> None:
    u = get_user(uid)
    u["sub_until"] = 0
    save_user(uid, u)


def add_referral(ref_uid: int, new_uid: int) -> None:
    if ref_uid == new_uid:
        return
    u = get_user(ref_uid)
    u["referrals"] += 1
    save_user(ref_uid, u)
    if u["referrals"] % 7 == 0:
        give_sub(ref_uid, days=1)


def all_users() -> dict:
    return _load(USERS_FILE)


def set_cooldown(uid: int, seconds: int = 1200) -> None:
    update_user(uid, cooldown_until=int(time.time()) + seconds)


def get_cooldown_left(uid: int) -> int:
    u = get_user(uid)
    left = int(u.get("cooldown_until", 0) - time.time())
    return max(0, left)


def create_promo(code: str, days: int, limit: int = 100) -> None:
    promos = _load(PROMOS_FILE)
    promos[code] = {"days": days, "limit": limit, "used": 0}
    _save(PROMOS_FILE, promos)


def activate_promo(code: str, uid: int) -> str:
    promos = _load(PROMOS_FILE)
    p = promos.get(code)
    if not p:
        return "❌ Промокод не найден."
    if p["used"] >= p["limit"]:
        return "❌ Промокод больше не действует."
    p["used"] += 1
    promos[code] = p
    _save(PROMOS_FILE, promos)
    give_sub(uid, p["days"])
    return f"✅ Промокод активирован: +{p['days']} дн."


def all_promos() -> dict:
    return _load(PROMOS_FILE)


def get_settings() -> dict:
    s = _load(SETTINGS_FILE)
    s.setdefault("sticker", "")
    s.setdefault("banners", [])
    s.setdefault("channels", [])
    s.setdefault("op_enabled", True)
    s.setdefault("op_button_text", "📢 Подписаться")
    s.setdefault("monitors", {})
    s.setdefault("workers", [])
    s.setdefault("log_channel", "")
    s.setdefault("admin_log_channel", "")
    return s


def set_setting(key: str, value) -> None:
    s = get_settings()
    s[key] = value
    _save(SETTINGS_FILE, s)


def add_banner(path: str) -> int:
    s = get_settings()
    s["banners"].append(path)
    _save(SETTINGS_FILE, s)
    return len(s["banners"])


def add_channel(ch: str) -> None:
    s = get_settings()
    if ch not in s["channels"]:
        s["channels"].append(ch)
    _save(SETTINGS_FILE, s)


def remove_channel(idx: int) -> None:
    s = get_settings()
    if 0 <= idx < len(s["channels"]):
        s["channels"].pop(idx)
    _save(SETTINGS_FILE, s)


def add_monitor(uid: int, target: str, method: str, category: str, sub: str) -> None:
    s = get_settings()
    monitors = s.get("monitors", {})
    monitors[target] = {
        "target": target,
        "method": method,
        "category": category,
        "sub": sub,
        "by": uid,
        "created": int(time.time()),
        "last_check": 0,
        "alive": True,
    }
    s["monitors"] = monitors
    _save(SETTINGS_FILE, s)


def remove_monitor(target: str) -> None:
    s = get_settings()
    monitors = s.get("monitors", {})
    monitors.pop(target, None)
    s["monitors"] = monitors
    _save(SETTINGS_FILE, s)


def add_worker_record(target: str, method: str, category: str, sub: str, uid: int) -> None:
    s = get_settings()
    workers = s.get("workers", [])
    workers.append({
        "target": target,
        "method": method,
        "category": category,
        "sub": sub,
        "by": uid,
        "time": int(time.time()),
    })
    s["workers"] = workers[-200:]
    _save(SETTINGS_FILE, s)