import asyncio
import logging
import random
import re
import time
from pathlib import Path

from pyrogram import Client
from pyrogram.errors import FloodWait, RPCError
from pyrogram.raw import functions
from pyrogram.raw.functions.account import ReportPeer
from pyrogram.raw.types import (
    InputReportReasonSpam,
    InputReportReasonViolence,
    InputReportReasonPornography,
    InputReportReasonChildAbuse,
    InputReportReasonOther,
    InputReportReasonFake,
    InputReportReasonIllegalDrugs,
    InputReportReasonPersonalDetails,
    InputReportReasonCopyright,
)

from config import API_ID, API_HASH, SESSIONS_DIR, REPORTS_PER_SESSION
from proxies import load_proxies, proxy_to_pyrogram, proxy_label
from texts import make_report_text

log = logging.getLogger("report")

MAX_CONCURRENT = 2
REPORT_DELAY = (1.7, 1.7)
PRE_DISCONNECT_DELAY = 1.5
CONNECT_TIMEOUT = 15

# Кэш разрешённых сущностей, чтобы не дёргать get_users/get_chat для каждой сессии
_ENTITY_CACHE: dict[str, object] = {}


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


async def resolve_target(client, username: str, method: str = ""):
    username = username.lstrip("@")
    if username in _ENTITY_CACHE:
        return _ENTITY_CACHE[username]

    last_err = None
    fns = (client.get_users,) if method in ("bot", "account") else (client.get_chat, client.get_users)
    for attempt in range(3):
        for fn in fns:
            try:
                res = await fn(username)
                if isinstance(res, list):
                    res = res[0] if res else None
                if res:
                    _ENTITY_CACHE[username] = res
                return res
            except Exception as e:
                last_err = e
                s = str(e)
                if "USERNAME_NOT_OCCUPIED" in s or "No user has" in s:
                    continue
        await asyncio.sleep(1 + attempt)
    log.error("resolve %s: %s", username, last_err)
    return None


def reason_for(category: str):
    return {
        "Насилие": InputReportReasonViolence(),
        "Спам": InputReportReasonSpam(),
        "Нарушение авторских прав": InputReportReasonCopyright(),
        "Мошенничество": InputReportReasonFake(),
        "Персональные данные": InputReportReasonPersonalDetails(),
        "Порнографические материалы": InputReportReasonPornography(),
        "Незаконные товары и услуги": InputReportReasonIllegalDrugs(),
    }.get(category, InputReportReasonOther())


async def report_target(client, target, method, category, sub, text) -> tuple[bool, str, str]:
    try:
        username, msg_id = _parse_link(target)
        entity = await resolve_target(client, username, method)
        if not entity:
            return False, "UsernameNotOccupied", "skip"

        peer = await client.resolve_peer(entity.id)

        if method == "link" and msg_id:
            await client.invoke(functions.messages.ReportRequest(
                peer=peer,
                id=[msg_id],
                reason=reason_for(category),
                message=text,
            ))
        else:
            await client.invoke(ReportPeer(
                peer=peer,
                reason=reason_for(category),
                message=text,
            ))
        return True, "", "ok"

    except FloodWait as e:
        log.error("flood wait %ss", e.value)
        await asyncio.sleep(e.value + 2)
        return False, f"flood wait {e.value}s", "flood"
    except RPCError as e:
        s = str(e)
        if "USERNAME_NOT_OCCUPIED" in s:
            return False, "UsernameNotOccupied", "skip"
        log.error("rpc: %s", e)
        return False, s[:120], "err"
    except IndexError:
        return False, "UsernameNotOccupied", "skip"
    except Exception as e:
        s = str(e)
        if "USERNAME_NOT_OCCUPIED" in s or "No user has" in s or "list index out of range" in s:
            return False, "UsernameNotOccupied", "skip"
        log.error("report: %s", e)
        return False, s[:120], "err"


def progress_bar(done: int, total: int, width: int = 14) -> str:
    if total <= 0:
        return "░" * width + " 0%"
    filled = int(width * done / total)
    bar = "▰" * filled + "▱" * (width - filled)
    pct = int(done * 100 / total)
    return f"{bar} {pct}%"


async def _try_connect(session_path: Path, proxy: dict, timeout: int) -> tuple[Client | None, str]:
    name = session_path.stem
    label = proxy_label(proxy)
    client = Client(
        name=name,
        api_id=API_ID,
        api_hash=API_HASH,
        workdir=str(SESSIONS_DIR),
        proxy=proxy_to_pyrogram(proxy),
        in_memory=False,
        sleep_threshold=15,
    )
    try:
        log.info("сессия %s → прокси %s", name, label)
        await asyncio.wait_for(client.start(), timeout=timeout)
        me = await client.get_me()
        log.info("зашла %s (%s) под %s", name, getattr(me, "first_name", "?"), label)
        return client, ""
    except asyncio.TimeoutError:
        err = f"timeout {timeout}s"
        log.error("сессия %s / прокси %s: %s", name, label, err)
        try:
            await client.disconnect()
        except Exception:
            pass
        return None, err
    except Exception as e:
        err = str(e)[:120]
        log.error("сессия %s / прокси %s: %s", name, label, err)
        try:
            await client.disconnect()
        except Exception:
            pass
        return None, err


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

        for proxy in proxies:
            client, connect_err = await _try_connect(session_path, proxy, CONNECT_TIMEOUT)
            if client is None:
                continue
            try:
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

                # Все жалобы ушли — выходим из перебора прокси, не жжём лимиты
                if ok_count >= REPORTS_PER_SESSION:
                    connect_err = ""
                    break

                if last_kind in ("skip", "flood"):
                    connect_err = ""
                    break
            except Exception as e:
                last_err = str(e)[:120]
                last_kind = "err"
                log.error("сессия %s / прокси %s: %s", name, proxy_label(proxy), last_err)
            finally:
                try:
                    if client.is_connected:
                        await client.stop()
                except Exception:
                    pass
                client = None
                await asyncio.sleep(0.5)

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

        await asyncio.sleep(PRE_DISCONNECT_DELAY)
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
        log.error("нет прокси или сессий (прокси=%d, сессий=%d)", len(proxies), len(sessions))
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
        client = Client(name=name, api_id=API_ID, api_hash=API_HASH, workdir=str(SESSIONS_DIR), in_memory=False)
        try:
            await client.connect()
            me = await client.get_me()
            if me:
                summary.append(f"✅ {name} — {me.first_name} (@{me.username or me.id}) · {age}")
            else:
                summary.append(f"❌ {name} — не авторизована · {age}")
                invalid.append(s)
        except Exception as e:
            summary.append(f"❌ {name} — {e} · {age}")
            invalid.append(s)
        finally:
            try:
                await client.disconnect()
            except Exception:
                pass
    return invalid, summary


async def check_all_sessions_spam():
    sessions = list_sessions()
    summary = []
    for s in sessions:
        name = s.stem
        age = session_age_str(s)
        client = Client(name=name, api_id=API_ID, api_hash=API_HASH, workdir=str(SESSIONS_DIR), in_memory=False)
        try:
            await client.connect()
            me = await client.get_me()
            if not me:
                summary.append(f"❌ {name} — не авторизована · {age}")
                continue
            await client.send_message("SpamBot", "/start")
            await asyncio.sleep(2.5)
            reply = None
            async for msg in client.get_chat_history("SpamBot", limit=5):
                if msg.text:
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
            try:
                await client.disconnect()
            except Exception:
                pass
    return summary
