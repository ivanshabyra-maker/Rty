import asyncio
import logging
import random
import re
import time
from pathlib import Path

from telethon import TelegramClient
from telethon.errors import FloodWaitError, RPCError
from telethon.tl import functions

from config import API_ID, API_HASH, SESSIONS_DIR, REPORTS_PER_SESSION
from proxies import load_proxies, proxy_to_dict, proxy_label
from texts import make_report_text

log = logging.getLogger("report")

MAX_CONCURRENT = 2
REPORT_DELAY = (2.5, 4.5)
PRE_DISCONNECT_DELAY = 1.5


def list_sessions() -> list[Path]:
    return sorted(SESSIONS_DIR.glob("*.session"))


def session_age_str(path: Path) -> str:
    try:
        age = max(0, int(time.time() - path.stat().st_mtime))
    except Exception:
        return "?"
    days, rem = divmod(age, 86400)
    hours, rem = divmod(rem, 3600)
    minutes = rem // 60
    if days > 0:
        return f"{days}д {hours}ч"
    if hours > 0:
        return f"{hours}ч {minutes}м"
    return f"{minutes}м"


def _parse_link(target: str):
    m = re.search(r"(?:t\.me|telegram\.me)/([^/]+)/(\d+)", target)
    if m:
        return m.group(1), int(m.group(2))
    m = re.search(r"(?:t\.me|telegram\.me)/([^/]+)", target)
    if m:
        return m.group(1), None
    t = target.strip()
    return (t.lstrip("@"), None)


async def resolve_entity(client, username: str):
    username = username.lstrip("@")
    last_err = None
    for attempt in range(3):
        try:
            return await client.get_entity(username)
        except Exception as e:
            last_err = e
        try:
            res = await client(functions.contacts.ResolveUsernameRequest(username))
            if res.users:
                return res.users[0]
            if res.chats:
                return res.chats[0]
        except Exception as e:
            last_err = e
        await asyncio.sleep(1.0 + attempt)
    raise last_err if last_err else Exception("resolve failed")


CAT_KEYS = {
    "Насилие": ("violence", "насилие", "abuse", "жесток"),
    "Спам": ("spam", "спам"),
    "Нарушение авторских прав": ("copyright", "авторск", "интеллект"),
    "Мошенничество": ("fake", "fraud", "мошен", "scam", "обман"),
    "Персональные данные": ("personal", "данн", "privacy"),
    "Порнографические материалы": ("porn", "порн", "adult", "18+", "sexual", "секс", "эрот"),
    "Незаконные товары и услуги": ("drug", "illegal", "незакон", "goods", "товар"),
}


async def report_target(client, target, method, category, sub, text) -> tuple[bool, str, str]:
    try:
        if method == "link":
            username, msg_id = _parse_link(target)
            entity = await resolve_entity(client, username)
            ids = [msg_id] if msg_id else []
        else:
            username, _ = _parse_link(target)
            entity = await resolve_entity(client, username)
            ids = []

        step1 = await client(functions.messages.ReportRequest(
            peer=entity, id=ids, option=b"", message=""
        ))

        keys = CAT_KEYS.get(category, (category.lower(),))
        opt = next((o for o in step1.options if any(k in o.text.lower() for k in keys)), None)
        if not opt:
            if step1.options:
                opt = step1.options[0]
            else:
                return False, f"категория не найдена: {category}", "err"

        step2 = await client(functions.messages.ReportRequest(
            peer=entity, id=ids, option=opt.option, message=""
        ))
        sub_opt = next((o for o in step2.options if sub.lower() in o.text.lower()), None)
        option = sub_opt.option if sub_opt else (step2.options[0].option if step2.options else opt.option)

        await client(functions.messages.ReportRequest(
            peer=entity, id=ids, option=option, message=text
        ))
        return True, "", "ok"

    except FloodWaitError as e:
        log.error("flood wait %ss", e.seconds)
        await asyncio.sleep(e.seconds + 2)
        return False, f"flood wait {e.seconds}s", "flood"
    except RPCError as e:
        s = str(e)
        if "USERNAME_NOT_OCCUPIED" in s or "UsernameNotOccupied" in s or "No user has" in s:
            return False, "UsernameNotOccupied", "skip"
        log.error("rpc: %s", e)
        return False, s[:120], "err"
    except Exception as e:
        s = str(e)
        if "USERNAME_NOT_OCCUPIED" in s or "UsernameNotOccupied" in s or "No user has" in s:
            return False, "UsernameNotOccupied", "skip"
        log.error("report: %s", e)
        return False, s[:120], "err"


def progress_bar(done: int, total: int, width: int = 12) -> str:
    if total <= 0:
        return "░" * width + " 0%"
    filled = int(width * done / total)
    bar = "█" * filled + "░" * (width - filled)
    pct = int(done * 100 / total)
    return f"{bar} {pct}%"


async def _worker(session_path, target, method, category, sub, counters, lock, sem, on_progress, total_sessions):
    async with sem:
        name = session_path.stem
        proxies = load_proxies()
        if not proxies:
            async with lock:
                counters["failed"] += REPORTS_PER_SESSION
                counters["total_attempts"] += REPORTS_PER_SESSION
                counters["total"] += 1
                counters["err"] += 1
                counters["done"] += 1
                counters["lines"].append({
                    "time": time.strftime("%H:%M:%S"),
                    "session": name,
                    "status": "err",
                    "reason": "нет прокси",
                    "ok": 0,
                    "fail": REPORTS_PER_SESSION,
                })
                done_now = counters["done"]
            if on_progress:
                try:
                    await on_progress(done_now, total_sessions)
                except Exception:
                    pass
            return

        random.shuffle(proxies)

        ok_count = 0
        fail_count = 0
        last_err = ""
        last_kind = ""
        connect_err = ""
        used_proxy_label = ""

        for proxy in proxies:
            label = proxy_label(proxy)
            proxy_dict = proxy_to_dict(proxy)
            client = TelegramClient(
                str(SESSIONS_DIR / name),
                API_ID, API_HASH,
                proxy=proxy_dict,
                connection_retries=1, retry_delay=1, timeout=20,
            )
            started = False
            try:
                log.info("сессия %s → прокси %s", name, label)
                await client.start()
                started = True
                me = await client.get_me()
                log.info("зашла %s (%s) под %s", name, me.first_name, label)
                used_proxy_label = label

                for n in range(1, REPORTS_PER_SESSION + 1):
                    text = make_report_text(method, category, sub)
                    ok, err, kind = await report_target(client, target, method, category, sub, text)
                    if ok:
                        ok_count += 1
                    else:
                        fail_count += 1
                        last_err = err
                        last_kind = kind
                        break
                    await asyncio.sleep(random.uniform(*REPORT_DELAY))
                break
            except Exception as e:
                connect_err = str(e)[:120]
                log.error("сессия %s / прокси %s: %s", name, label, e)
                try:
                    if started or client.is_connected():
                        await client.disconnect()
                except Exception:
                    pass
                await asyncio.sleep(0.5)
                continue
            finally:
                try:
                    if started or client.is_connected():
                        await client.disconnect()
                except Exception:
                    pass

        if connect_err and ok_count == 0 and fail_count == 0:
            fail_count = REPORTS_PER_SESSION

        if connect_err and ok_count == 0:
            status = "dead" if ("not authorized" in connect_err.lower() or "auth" in connect_err.lower()) else "err"
            reason = f"подключение: {connect_err}"
        elif ok_count > 0 and fail_count == 0:
            status = "ok"
            reason = ""
        elif ok_count > 0 and fail_count > 0:
            status = "ok"
            reason = f"частично: {last_err}"
        elif last_kind == "flood":
            status = "flood"
            reason = last_err
        elif last_kind == "skip" or "UsernameNotOccupied" in last_err or "No user has" in last_err:
            status = "skip"
            reason = "UsernameNotOccupied"
        else:
            status = "err"
            reason = last_err or connect_err or "неизвестно"

        async with lock:
            counters["success"] += ok_count
            counters["failed"] += fail_count
            counters["total_attempts"] += REPORTS_PER_SESSION
            counters["total"] += 1
            counters[status] += 1
            counters["done"] += 1
            counters["lines"].append({
                "time": time.strftime("%H:%M:%S"),
                "session": name,
                "status": status,
                "reason": reason,
                "ok": ok_count,
                "fail": fail_count,
            })
            done_now = counters["done"]

        if on_progress:
            try:
                await on_progress(done_now, total_sessions)
            except Exception:
                pass

        try:
            await asyncio.sleep(PRE_DISCONNECT_DELAY)
        except Exception:
            pass
        await asyncio.sleep(0.5)


async def send_cycle(target, method, category, sub, on_progress=None) -> dict:
    proxies = load_proxies()
    sessions = list_sessions()
    counters = {
        "target": target,
        "reason": f"{category} / {sub}",
        "total": 0,
        "total_attempts": 0,
        "success": 0,
        "failed": 0,
        "ok": 0,
        "dead": 0,
        "flood": 0,
        "err": 0,
        "skip": 0,
        "done": 0,
        "lines": [],
    }

    if not proxies or not sessions:
        log.error("нет прокси или сессий")
        return counters

    log.info("старт: %d прокси, %d сессий, цель=%s", len(proxies), len(sessions), target)
    lock = asyncio.Lock()
    sem = asyncio.Semaphore(MAX_CONCURRENT)

    total_sessions = len(sessions)
    counters["total"] = total_sessions

    tasks = []
    for session_path in sessions:
        tasks.append(asyncio.create_task(
            _worker(session_path, target, method, category, sub, counters, lock, sem, on_progress, total_sessions)
        ))

    await asyncio.gather(*tasks)
    log.info("итог: успешно=%d ошибок=%d всего=%d | ok=%d skip=%d err=%d flood=%d dead=%d",
             counters["success"], counters["failed"], counters["total_attempts"],
             counters["ok"], counters["skip"], counters["err"], counters["flood"], counters["dead"])
    return counters


async def check_all_sessions_valid():
    sessions = list_sessions()
    invalid = []
    summary = []
    for s in sessions:
        name = s.stem
        age = session_age_str(s)
        client = TelegramClient(str(s), API_ID, API_HASH)
        try:
            await client.connect()
            if await client.is_user_authorized():
                me = await client.get_me()
                summary.append(f"✅ {name} — {me.first_name} (@{me.username or me.id}) · {age}")
            else:
                summary.append(f"❌ {name} — не авторизована · {age}")
                invalid.append(s)
        except Exception as e:
            summary.append(f"❌ {name} — {e} · {age}")
            invalid.append(s)
        finally:
            await client.disconnect()
    return invalid, summary


async def check_all_sessions_spam():
    sessions = list_sessions()
    summary = []
    for s in sessions:
        name = s.stem
        age = session_age_str(s)
        client = TelegramClient(str(s), API_ID, API_HASH)
        try:
            await client.connect()
            if not await client.is_user_authorized():
                summary.append(f"❌ {name} — не авторизована · {age}")
            else:
                await client.send_message("SpamBot", "/start")
                await asyncio.sleep(2.5)
                reply = None
                async for msg in client.iter_messages("SpamBot", limit=10):
                    if not msg.out and msg.text:
                        reply = msg.text
                        break
                if not reply:
                    summary.append(f"❌ {name} — нет ответа · {age}")
                else:
                    txt = reply.lower()
                    clean = any(k in txt for k in ("no limits", "не наложено", "хорошие новости", "free as a bird"))
                    if clean:
                        summary.append(f"✅ {name} — чисто · {age}")
                    else:
                        summary.append(f"❌ {name} — блок · {age}")
        except Exception as e:
            summary.append(f"❌ {name} — {e}")
        finally:
            await client.disconnect()
    return summary
