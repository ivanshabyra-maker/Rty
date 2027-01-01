import asyncio
import logging
import os
import random
import re
import sqlite3
import time
import traceback
from pathlib import Path

from pyrogram import Client
from pyrogram.errors import (
    FloodWait, RPCError,
    UserDeactivated, UserDeactivatedBan,
    AuthKeyUnregistered, AuthKeyDuplicated,
    SessionRevoked, SessionExpired,
)
from pyrogram.raw import functions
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
    InputPeerChannel,
    InputPeerChat,
)

from config import API_ID, API_HASH, SESSIONS_DIR, REPORTS_PER_SESSION
from proxies import load_proxies, proxy_to_pyrogram, proxy_label
from texts import make_report_text

log = logging.getLogger("report")

MAX_CONCURRENT = int(os.environ.get("MAX_CONCURRENT", "4"))
REPORT_DELAY = (0.8, 0.8)
PRE_DISCONNECT_DELAY = 0.5
PEER_WARMUP_TIMEOUT = 5.0
START_TIMEOUT = float(os.environ.get("START_TIMEOUT", "15"))
SPAMBOT_TIMEOUT = float(os.environ.get("SPAMBOT_TIMEOUT", "6"))
PROXY_ATTEMPTS = int(os.environ.get("PROXY_ATTEMPTS", "2"))
SQLITE_RETRIES = int(os.environ.get("SQLITE_RETRIES", "3"))

DEAD_EXC = (
    UserDeactivated,
    UserDeactivatedBan,
    AuthKeyUnregistered,
    AuthKeyDuplicated,
    SessionRevoked,
    SessionExpired,
)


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


def ensure_session_schema(session_path: str) -> bool:
    """
    Проверяет схему .session (SQLite) и добавляет недостающие столбцы в peers.
    Возвращает True, если схема в порядке/исправлена, False — если файл не SQLite.
    """
    db_path = session_path if session_path.endswith(".session") else session_path + ".session"
    if not os.path.exists(db_path):
        return True

    try:
        conn = sqlite3.connect(db_path, timeout=5.0)
        try:
            cur = conn.execute("PRAGMA table_info(peers)")
            cols = {row[1] for row in cur.fetchall()}
        except sqlite3.DatabaseError:
            conn.close()
            return False

        if not cols:
            conn.close()
            return True

        needed = {
            "username": "TEXT",
            "phone_number": "TEXT",
            "first_name": "TEXT",
            "last_name": "TEXT",
            "is_deleted": "INTEGER DEFAULT 0",
        }
        changed = False
        for col, typ in needed.items():
            if col not in cols:
                try:
                    conn.execute(f"ALTER TABLE peers ADD COLUMN {col} {typ}")
                    changed = True
                except sqlite3.OperationalError:
                    pass
        if changed:
            conn.commit()
        conn.close()
        return True
    except Exception:
        return False


def _parse_link(target: str):
    if not target:
        return None, None
    target = target.strip()
    m = re.search(r"(?:t\.me|telegram\.me)/([^/?#]+)/(\d+)", target)
    if m:
        return m.group(1), int(m.group(2))
    m = re.search(r"(?:t\.me|telegram\.me)/([^/?#]+)", target)
    if m:
        return m.group(1), None
    if target.startswith("@"):
        return target[1:], None
    return target, None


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


async def _session_status(client) -> tuple[bool, str]:
    try:
        me = await client.get_me()
    except DEAD_EXC as e:
        return False, type(e).__name__
    except FloodWait as e:
        return True, f"flood {e.value}s"
    except RPCError as e:
        s = str(e)
        for k in ("AUTH_KEY_UNREGISTERED", "AUTH_KEY_DUPLICATED", "SESSION_REVOKED",
                  "SESSION_EXPIRED", "USER_DEACTIVATED", "USER_DEACTIVATED_BAN"):
            if k in s:
                return False, k
        return True, s[:80]
    except Exception as e:
        return True, str(e)[:80]

    if not me:
        return False, "NO_ME"
    if getattr(me, "is_deleted", False):
        return False, "DELETED"
    return True, ""


async def report_target(client, target, method, category, sub, text) -> tuple[bool, str, str]:
    try:
        username, msg_id = _parse_link(target)
        log.info("target=%r → username=%r msg_id=%r method=%r", target, username, msg_id, method)

        if not username:
            return False, "bad link", "err"

        try:
            chat = await asyncio.wait_for(client.get_chat(username), timeout=PEER_WARMUP_TIMEOUT)
        except asyncio.TimeoutError:
            return False, "get_chat timeout", "err"
        except RPCError as e:
            s = str(e)
            if "USERNAME_NOT_OCCUPIED" in s or "USERNAME_INVALID" in s:
                return False, "UsernameNotOccupied", "skip"
            log.error("get_chat rpc: %s", e)
            return False, s[:120], "err"
        except Exception as e:
            s = str(e)
            if "USERNAME_NOT_OCCUPIED" in s or "USERNAME_INVALID" in s:
                return False, "UsernameNotOccupied", "skip"
            log.error("get_chat: %s", e)
            return False, s[:120], "err"

        try:
            peer = await client.resolve_peer(chat.id)
        except RPCError as e:
            s = str(e)
            if "PEER_ID_INVALID" in s:
                return False, "PEER_ID_INVALID", "skip"
            log.error("resolve_peer: %s", e)
            return False, s[:120], "err"
        except Exception as e:
            s = str(e)
            if "PEER_ID_INVALID" in s:
                return False, "PEER_ID_INVALID", "skip"
            log.error("resolve_peer: %s", e)
            return False, s[:120], "err"

        reason = reason_for(category)
        log.info("report: method=%s target=%s msg_id=%s reason=%s text_len=%d",
                 method, target, msg_id, type(reason).__name__, len(text))

        if method == "link" or (method == "channel" and msg_id is not None):
            if msg_id is None:
                return False, "no msg_id", "err"
            await client.invoke(functions.messages.Report(
                peer=peer,
                id=[msg_id],
                reason=reason,
                message=text,
            ))
        else:
            await client.invoke(functions.account.ReportPeer(
                peer=peer,
                reason=reason,
                message=text,
            ))
        return True, "", "ok"

    except FloodWait as e:
        log.error("flood wait %ss", e.value)
        await asyncio.sleep(e.value + 1)
        return False, f"flood wait {e.value}s", "flood"
    except DEAD_EXC as e:
        return False, type(e).__name__, "dead"
    except RPCError as e:
        s = str(e)
        if "USERNAME_NOT_OCCUPIED" in s:
            return False, "UsernameNotOccupied", "skip"
        if "PEER_ID_INVALID" in s:
            return False, "PEER_ID_INVALID", "skip"
        log.error("rpc: %s", e)
        return False, s[:120], "err"
    except Exception as e:
        s = str(e)
        log.error("report: %s\n%s", e, traceback.format_exc())
        return False, s[:120], "err"


def progress_bar(done: int, total: int, width: int = 14) -> str:
    if total <= 0:
        return "░" * width + " 0%"
    filled = int(width * done / total)
    bar = "▰" * filled + "▱" * (width - filled)
    pct = int(done * 100 / total)
    return f"{bar} {pct}%"


async def _start_client(client, session_path: str) -> tuple[bool, str]:
    """Запуск с retry на database is locked и проверкой схемы."""
    # проверка схемы перед стартом
    ensure_session_schema(session_path)

    last_err = ""
    for attempt in range(1, SQLITE_RETRIES + 1):
        try:
            await asyncio.wait_for(client.start(), timeout=START_TIMEOUT)
            return True, ""
        except DEAD_EXC as e:
            return False, type(e).__name__
        except asyncio.TimeoutError:
            return False, f"timeout {START_TIMEOUT}s"
        except sqlite3.OperationalError as e:
            last_err = str(e)
            if "database is locked" in last_err.lower() and attempt < SQLITE_RETRIES:
                log.warning("sqlite locked (%s), retry %d/%d", session_path, attempt, SQLITE_RETRIES)
                await asyncio.sleep(1.5 * attempt)
                continue
            return False, last_err[:120]
        except Exception as e:
            last_err = str(e)
            if "database is locked" in last_err.lower() and attempt < SQLITE_RETRIES:
                await asyncio.sleep(1.5 * attempt)
                continue
            return False, last_err[:120]
    return False, last_err[:120] or "start failed"


async def _worker(session_path, target, method, category, sub, counters, lock, sem, on_progress, total_sessions):
    async with sem:
        name = session_path.stem
        proxies = load_proxies()
        if not proxies:
            async with lock:
                counters["failed"] += REPORTS_PER_SESSION
                counters["total_attempts"] += REPORTS_PER_SESSION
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
        proxies = proxies[:max(PROXY_ATTEMPTS, 1)]

        ok_count = 0
        fail_count = 0
        last_err = ""
        last_kind = ""
        connect_err = ""
        dead_reason = ""

        for proxy in proxies:
            label = proxy_label(proxy)
            client = Client(
                name=name,
                api_id=API_ID,
                api_hash=API_HASH,
                workdir=str(SESSIONS_DIR),
                proxy=proxy_to_pyrogram(proxy),
                in_memory=False,
            )
            started = False
            try:
                log.info("сессия %s → прокси %s", name, label)
                ok_start, err_start = await _start_client(client, str(session_path))
                if not ok_start:
                    connect_err = err_start
                    if err_start in ("UserDeactivated", "UserDeactivatedBan", "AuthKeyUnregistered",
                                     "AuthKeyDuplicated", "SessionRevoked", "SessionExpired"):
                        dead_reason = err_start
                        break
                    log.error("сессия %s / прокси %s: %s", name, label, err_start)
                    continue
                started = True

                alive, why = await _session_status(client)
                if not alive:
                    dead_reason = why
                    log.error("сессия %s мёртвая: %s", name, why)
                    break

                me = await client.get_me()
                log.info("зашла %s (%s) под %s", name, me.first_name, label)

                for n in range(1, REPORTS_PER_SESSION + 1):
                    text = make_report_text(method, category, sub)
                    ok, err, kind = await report_target(client, target, method, category, sub, text)
                    if ok:
                        ok_count += 1
                    else:
                        fail_count += 1
                        last_err = err
                        last_kind = kind
                        if kind == "dead":
                            dead_reason = err
                        break
                    await asyncio.sleep(random.uniform(*REPORT_DELAY))
                break
            except Exception as e:
                connect_err = str(e)[:120]
                log.error("сессия %s / прокси %s: %s", name, label, e)
                await asyncio.sleep(0.3)
                continue
            finally:
                try:
                    if started or getattr(client, "is_connected", False):
                        await client.stop()
                except Exception:
                    pass

        if dead_reason:
            fail_count = REPORTS_PER_SESSION
            status = "dead"
            reason = f"сессия мертва: {dead_reason}"
        elif connect_err and ok_count == 0 and fail_count == 0:
            fail_count = REPORTS_PER_SESSION
            status = "dead" if any(k in connect_err.lower() for k in (
                "not authorized", "auth", "auth_key", "deactivated", "revoked")) else "err"
            reason = f"подключение: {connect_err}"
        elif connect_err and ok_count == 0:
            status = "dead" if any(k in connect_err.lower() for k in (
                "not authorized", "auth", "auth_key", "deactivated", "revoked")) else "err"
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
        elif last_kind == "skip" or "UsernameNotOccupied" in last_err or "No user has" in last_err or "PEER_ID_INVALID" in last_err or "empty users list" in last_err:
            status = "skip"
            reason = last_err or "skip"
        else:
            status = "err"
            reason = last_err or connect_err or "неизвестно"

        async with lock:
            counters["success"] += ok_count
            counters["failed"] += fail_count
            counters["total_attempts"] += ok_count + fail_count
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


async def send_cycle(target, method, category, sub, on_progress=None) -> dict:
    proxies = load_proxies()
    sessions = list_sessions()
    counters = {
        "target": target,
        "reason": f"{category} / {sub}",
        "total": len(sessions),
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
        ensure_session_schema(str(s))
        client = Client(
            name=name,
            api_id=API_ID,
            api_hash=API_HASH,
            workdir=str(SESSIONS_DIR),
            in_memory=False,
        )
        try:
            await client.start()
            alive, why = await _session_status(client)
            if not alive:
                summary.append(f"❌ {name} — DEAD ({why}) · {age}")
                invalid.append(s)
                continue
            me = await client.get_me()
            summary.append(f"✅ {name} — {me.first_name} (@{me.username or me.id}) · {age}")
        except DEAD_EXC as e:
            summary.append(f"❌ {name} — DEAD ({type(e).__name__}) · {age}")
            invalid.append(s)
        except FloodWait as e:
            summary.append(f"⏳ {name} — flood wait {e.value}s · {age}")
        except Exception as e:
            msg = str(e)
            low = msg.lower()
            if any(k in low for k in ("auth key", "session revoked", "session expired",
                                      "user deactivated", "deactivated", "not authorized")):
                summary.append(f"❌ {name} — DEAD ({msg[:80]}) · {age}")
                invalid.append(s)
            else:
                summary.append(f"❌ {name} — {msg[:80]} · {age}")
        finally:
            try:
                await client.stop()
            except Exception:
                try:
                    await client.disconnect()
                except Exception:
                    pass
    return invalid, summary


async def _spambot_reply(client, timeout: float = 12.0) -> str | None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            async for msg in client.get_chat_history("SpamBot", limit=5):
                if msg.text and msg.text.strip() != "/start":
                    return msg.text
        except Exception:
            pass
        await asyncio.sleep(0.8)
    return None


async def check_all_sessions_spam():
    sessions = list_sessions()
    groups = {
        "CLEAN": [],
        "SPAM": [],
        "TEMP_SPAM": [],
        "FROZEN": [],
        "BANNED": [],
        "NO_REPLY": [],
        "DEAD": [],
        "ERROR": [],
    }

    for s in sessions:
        name = s.stem
        age = session_age_str(s)
        ensure_session_schema(str(s))
        client = Client(name=name, api_id=API_ID, api_hash=API_HASH, workdir=str(SESSIONS_DIR), in_memory=False)
        try:
            await client.connect()
            alive, why = await _session_status(client)
            if not alive:
                groups["DEAD"].append(f"❌ {name} — DEAD ({why}) · {age}")
                continue

            await client.send_message("SpamBot", "/start")
            reply = await _spambot_reply(client, timeout=SPAMBOT_TIMEOUT)

            if not reply:
                groups["NO_REPLY"].append(f"❌ {name} — NO_REPLY (SpamBot did not answer) · {age}")
                continue

            txt = reply.lower()

            if any(k in txt for k in ("no limits", "не наложено", "хорошие новости", "free as a bird")):
                groups["CLEAN"].append(f"✅ {name} — CLEAN · {age}")
            elif "frozen" in txt or "заморожен" in txt or "verify" in txt:
                groups["FROZEN"].append(f"❌ {name} — FROZEN (account frozen) · {age}")
            elif "blocked" in txt or "violations" in txt or "заблокирован" in txt:
                groups["BANNED"].append(f"❌ {name} — BANNED (account blocked) · {age}")
            elif "spam" in txt or "спам" in txt:
                date_line = ""
                for line in reply.splitlines():
                    if "until" in line.lower() or "до" in line.lower():
                        date_line = line.strip()
                        break
                if date_line:
                    groups["TEMP_SPAM"].append(f"❌ {name} — TEMP_SPAM ({date_line}) · {age}")
                else:
                    groups["SPAM"].append(f"❌ {name} — SPAM · {age}")
            else:
                groups["ERROR"].append(f"❓ {name} — UNKNOWN ({reply[:120].replace(chr(10), ' ')}) · {age}")

        except DEAD_EXC as e:
            groups["DEAD"].append(f"❌ {name} — DEAD ({type(e).__name__}) · {age}")
        except Exception as e:
            msg = str(e)
            low = msg.lower()
            if any(k in low for k in ("auth key", "session revoked", "session expired",
                                      "user deactivated", "deactivated", "not authorized")):
                groups["DEAD"].append(f"❌ {name} — DEAD ({msg[:80]}) · {age}")
            else:
                groups["ERROR"].append(f"❌ {name} — ERROR ({msg[:80]}) · {age}")
        finally:
            try:
                await client.disconnect()
            except Exception:
                pass

    summary = []
    summary.append("📊 Проверка СБ")
    summary.append("")

    summary.append(f"✅ CLEAN ({len(groups['CLEAN'])})")
    summary.extend(groups["CLEAN"] or ["—"])
    summary.append("")

    summary.append(f"❌ SPAM ({len(groups['SPAM'])})")
    summary.extend(groups["SPAM"] or ["—"])
    summary.append("")

    summary.append(f"❌ TEMP_SPAM ({len(groups['TEMP_SPAM'])})")
    summary.extend(groups["TEMP_SPAM"] or ["—"])
    summary.append("")

    summary.append(f"❌ FROZEN ({len(groups['FROZEN'])})")
    summary.extend(groups["FROZEN"] or ["—"])
    summary.append("")

    summary.append(f"❌ BANNED ({len(groups['BANNED'])})")
    summary.extend(groups["BANNED"] or ["—"])
    summary.append("")

    summary.append(f"❌ NO_REPLY ({len(groups['NO_REPLY'])})")
    summary.extend(groups["NO_REPLY"] or ["—"])
    summary.append("")

    summary.append(f"❌ DEAD ({len(groups['DEAD'])})")
    summary.extend(groups["DEAD"] or ["—"])
    summary.append("")

    summary.append(f"❓ ERROR ({len(groups['ERROR'])})")
    summary.extend(groups["ERROR"] or ["—"])

    return summary