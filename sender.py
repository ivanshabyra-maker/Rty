import asyncio
import logging
import os
import random
import re
import time
import traceback
from pathlib import Path

from pyrogram import Client
from pyrogram.errors import FloodWait, RPCError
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

MAX_CONCURRENT = int(os.environ.get("MAX_CONCURRENT", "2"))
REPORT_DELAY = (1.7, 1.7)
PRE_DISCONNECT_DELAY = 1.5
PEER_WARMUP_TIMEOUT = 8.0
START_TIMEOUT = float(os.environ.get("START_TIMEOUT", "10"))
SPAMBOT_TIMEOUT = float(os.environ.get("SPAMBOT_TIMEOUT", "12"))
WORKER_CHECK_CONCURRENCY = int(os.environ.get("WORKER_CHECK_CONCURRENCY", "4"))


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

        if method == "link":
            if msg_id is None:
                return False, "no msg_id", "err"
            await client.invoke(functions.messages.Report(
                peer=peer,
                id=[msg_id],
                reason=reason_for(category),
                message=text,
            ))
        else:
            await client.invoke(functions.account.ReportPeer(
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


async def _start_client(client) -> tuple[bool, str]:
    try:
        await asyncio.wait_for(client.start(), timeout=START_TIMEOUT)
        return True, ""
    except asyncio.TimeoutError:
        return False, f"timeout {START_TIMEOUT}s"
    except Exception as e:
        return False, str(e)[:120]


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

        ok_count = 0
        fail_count = 0
        last_err = ""
        last_kind = ""
        connect_err = ""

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
                ok_start, err_start = await _start_client(client)
                if not ok_start:
                    connect_err = err_start
                    log.error("сессия %s / прокси %s: %s", name, label, err_start)
                    continue
                started = True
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
                        break
                    await asyncio.sleep(random.uniform(*REPORT_DELAY))
                break
            except Exception as e:
                connect_err = str(e)[:120]
                log.error("сессия %s / прокси %s: %s", name, label, e)
                await asyncio.sleep(0.5)
                continue
            finally:
                try:
                    if started or getattr(client, "is_connected", False):
                        await client.stop()
                except Exception:
                    pass

        if connect_err and ok_count == 0 and fail_count == 0:
            fail_count = REPORTS_PER_SESSION

        if connect_err and ok_count == 0:
            status = "dead" if ("not authorized" in connect_err.lower() or "auth" in connect_err.lower() or "AUTH_KEY" in connect_err) else "err"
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
            msg = str(e)
            if "AUTH_KEY_UNREGISTERED" in msg:
                summary.append(f"❌ {name} — DEAD (auth key unregistered) · {age}")
            elif "FROZEN" in msg:
                summary.append(f"❌ {name} — FROZEN (account frozen) · {age}")
            else:
                summary.append(f"❌ {name} — {msg[:80]} · {age}")
            invalid.append(s)
        finally:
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
        await asyncio.sleep(1.0)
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
        client = Client(name=name, api_id=API_ID, api_hash=API_HASH, workdir=str(SESSIONS_DIR), in_memory=False)
        try:
            await client.connect()
            me = await client.get_me()
            if not me:
                groups["DEAD"].append(f"❌ {name} — DEAD (not authorized) · {age}")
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

        except Exception as e:
            msg = str(e)
            if "AUTH_KEY_UNREGISTERED" in msg:
                groups["DEAD"].append(f"❌ {name} — DEAD (auth key unregistered) · {age}")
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


async def _check_one_target(session_name: str, target: str) -> tuple[str, str]:
    client = Client(
        name=session_name,
        api_id=API_ID,
        api_hash=API_HASH,
        workdir=str(SESSIONS_DIR),
        in_memory=False,
    )
    try:
        await asyncio.wait_for(client.connect(), timeout=START_TIMEOUT)
        me = await client.get_me()
        if not me:
            return "error", "not authorized"

        username, _ = _parse_link(target)
        if not username:
            return "dead", "bad link"

        try:
            chat = await asyncio.wait_for(client.get_chat(username), timeout=PEER_WARMUP_TIMEOUT)
            if chat:
                return "alive", f"{chat.title or chat.id}"
            return "dead", "get_chat returned None"
        except RPCError as e:
            s = str(e)
            if "USERNAME_NOT_OCCUPIED" in s or "USERNAME_INVALID" in s:
                return "dead", "UsernameNotOccupied"
            return "error", s[:120]
        except asyncio.TimeoutError:
            return "error", "timeout"
        except Exception as e:
            return "error", str(e)[:120]
    except Exception as e:
        return "error", str(e)[:120]
    finally:
        try:
            await client.disconnect()
        except Exception:
            pass


async def check_worker_targets(workers: list[dict], concurrency: int = WORKER_CHECK_CONCURRENCY) -> list[dict]:
    sessions = list_sessions()
    session_names = [s.stem for s in sessions]
    if not session_names:
        now = time.strftime("%Y-%m-%d %H:%M:%S")
        return [
            {**w, "check_status": "error", "check_reason": "no sessions", "check_time": now}
            for w in workers
        ]

    sem = asyncio.Semaphore(concurrency)
    result = []

    async def worker_task(idx: int, w: dict):
        async with sem:
            session_name = session_names[idx % len(session_names)]
            status, reason = await _check_one_target(session_name, w.get("target", ""))
            result.append({
                **w,
                "check_status": status,
                "check_reason": reason,
                "check_time": time.strftime("%Y-%m-%d %H:%M:%S"),
            })

    tasks = [asyncio.create_task(worker_task(i, w)) for i, w in enumerate(workers)]
    await asyncio.gather(*tasks)
    result.sort(key=lambda x: x.get("time", 0))
    return result



def build_workers_report(workers: list[dict]) -> str:
    lines = []
    lines.append("📋 ПОЛНЫЙ СПИСОК ВОРКЕРОВ")
    lines.append(f"Сформировано: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"Всего: {len(workers)}")
    lines.append("=" * 60)

    alive = [w for w in workers if w.get("check_status") == "alive"]
    dead = [w for w in workers if w.get("check_status") == "dead"]
    err = [w for w in workers if w.get("check_status") == "error"]

    def _fmt(w: dict) -> str:
        t = time.strftime("%d.%m.%Y %H:%M:%S", time.localtime(w.get("time", 0))) if w.get("time") else "—"
        status_icon = {
            "alive": "✅",
            "dead": "❌",
            "error": "⚠️",
        }.get(w.get("check_status", "error"), "⚠️")
        return (
            f"{status_icon} {w.get('target', '—')}\n"
            f"   Путь: {w.get('category', '—')} / {w.get('sub', '—')}\n"
            f"   Метод: {w.get('method', '—')} | by: {w.get('by', '—')}\n"
            f"   Время атаки: {t}\n"
            f"   Проверка: {w.get('check_status', '—')} — {w.get('check_reason', '—')}\n"
        )

    lines.append("")
    lines.append(f"✅ ЖИВЫЕ ({len(alive)})")
    lines.append("-" * 60)
    for w in alive:
        lines.append(_fmt(w))

    lines.append("")
    lines.append(f"❌ УДАЛЁННЫЕ / НЕДОСТУПНЫЕ ({len(dead)})")
    lines.append("-" * 60)
    for w in dead:
        lines.append(_fmt(w))

    lines.append("")
    lines.append(f"⚠️ ОШИБКИ ПРОВЕРКИ ({len(err)})")
    lines.append("-" * 60)
    for w in err:
        lines.append(_fmt(w))

    return "\n".join(lines)
