# ============================================================
# bot.py — полный (обновлённый визуал, жирный шрифт везде)
# ============================================================
import os
import random
import time
import logging
import asyncio
import signal

from telethon import TelegramClient, events
from telethon.sessions import StringSession
from telethon.tl.custom import Button
from telethon.tl.types import (
    DocumentAttributeSticker,
    InputStickerSetEmpty,
    InputDocument,
)
from telethon.errors import UserNotParticipantError, MessageNotModifiedError

from config import (
    BOT_TOKEN, API_ID, API_HASH, ADMIN_IDS, LOG_FILE,
    SUB_DAYS_DEFAULT, BANNERS_DIR, STICKERS_DIR, INFO_URL, PAYMENT_CONTACT, BUY_TIERS,
    BASE_DIR, SESSIONS_DIR,
)
import db
import keyboards as kb
from sender import (
    send_cycle, check_all_sessions_valid, check_all_sessions_spam,
    list_sessions, progress_bar,
)
from texts import CATEGORIES, make_report_text

root = logging.getLogger()
root.setLevel(logging.INFO)
fh = logging.FileHandler(LOG_FILE, encoding="utf-8")
fh.setLevel(logging.INFO)
sh = logging.StreamHandler()
sh.setLevel(logging.INFO)
fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
fh.setFormatter(fmt)
sh.setFormatter(fmt)
root.handlers = [fh, sh]
logging.getLogger("telethon").setLevel(logging.WARNING)
log = logging.getLogger("bot")

SESSION_STRING = os.environ.get("SESSION_STRING", "").strip()
if SESSION_STRING:
    bot = TelegramClient(StringSession(SESSION_STRING), API_ID, API_HASH)
else:
    bot = TelegramClient("bot_session", API_ID, API_HASH)

state = {}
last_invalid = {}
last_attack = {}
pending_public_logs = {}  # message_id -> {"text": str, "chat_id": int}

PUBLIC_LOG_TEMPLATE = """🛰 <b>СВОДКА ПО АТАКЕ</b>
━━━━━━━━━━━━━━━━━━━━

⚙️ <b>Метод:</b> {method_label}
🎯 <b>Цель:</b> {target}
📁 <b>Раздел:</b> {category}
👤 <b>Отправитель:</b> скрыт

📊 <b>Итоги:</b>
• Успешно: <b>{success}</b>
• Ошибок: <b>{failed}</b>
🕒 <b>Время:</b> {time} (МСК)"""

ADMIN_LOG_TEMPLATE = """🛰 <b>СВОДКА ПО АТАКЕ</b>
━━━━━━━━━━━━━━━━━━━━

⚙️ <b>Метод:</b> {method_label}
🎯 <b>Цель:</b> <code>{target}</code>
📁 <b>Раздел:</b> {category}
📝 <b>Текст:</b>
<i>{text}</i>

👤 <b>Запустил:</b> {sender_name}
🆔 <b>ID:</b> <code>{sender_id}</code>

📊 <b>Итоги:</b>
• Успешно: <b>{success}</b>
• Ошибок: <b>{failed}</b>
• Пропущено: <b>{skip}</b>
• Флуд: <b>{flood}</b>
• Мёртвых: <b>{dead}</b>
🕒 <b>Время:</b> {time} (МСК)"""


def make_preview_text(method: str, category: str, sub: str) -> str:
    try:
        return make_report_text(method, category, sub)
    except Exception:
        return f"[{category} / {sub}]"


def fmt_sub(uid: int) -> str:
    until = db.get_user(uid)["sub_until"]
    if until == -1:
        return "♾ <b>Навсегда</b>"
    if until <= time.time():
        return "❌ <b>Не активна</b>"
    left = int(until - time.time())
    d, rem = divmod(left, 86400)
    h, rem = divmod(rem, 3600)
    m = rem // 60
    return f"💎 <b>{d}д {h}ч {m}м</b>"


def fmt_reg(uid: int) -> str:
    ts = db.get_user(uid).get("reg_date", 0)
    if not ts:
        return "—"
    return time.strftime("%d.%m.%Y", time.localtime(ts))


def fmt_time(ts: int) -> str:
    if not ts:
        return "—"
    return time.strftime("%d.%m.%Y %H:%M:%S", time.localtime(ts))


def fmt_cd(sec: int) -> str:
    m, s = divmod(max(0, sec), 60)
    return f"{m}м {s}с"


def parse_channel(ch: str):
    if "|" in ch:
        check_id, url = ch.split("|", 1)
        check_id = check_id.strip()
        url = url.strip()
    elif ch.startswith("http"):
        return ch, ch
    elif ch.startswith("@"):
        return ch, f"https://t.me/{ch[1:]}"
    else:
        check_id = ch.strip()
        url = f"https://t.me/{check_id}"
    try:
        check_id_val = int(check_id)
    except ValueError:
        check_id_val = check_id
    return check_id_val, url


def channel_url(ch: str) -> str:
    return parse_channel(ch)[1]


def parse_target(target: str):
    t = target.strip()
    if "t.me/" in t:
        rest = t.split("t.me/", 1)[1]
        parts = rest.split("/")
        if len(parts) >= 2 and parts[1].isdigit():
            return parts[0], int(parts[1])
        return parts[0], None
    if t.startswith("@"):
        return t[1:], None
    return t, None


async def resolve_username_on(client, username: str):
    username = username.lstrip("@")
    for attempt in range(3):
        try:
            return await client.get_entity(username)
        except Exception:
            pass
        try:
            from telethon.tl.functions.contacts import ResolveUsernameRequest
            res = await client(ResolveUsernameRequest(username))
            if res.users:
                return res.users[0]
            if res.chats:
                return res.chats[0]
        except Exception:
            pass
        await asyncio.sleep(1 + attempt)
    return None


async def resolve_username(username: str):
    return await resolve_username_on(bot, username)


async def bot_is_admin_in(ch: str) -> bool:
    check_id, _ = parse_channel(ch)
    try:
        me = await bot.get_me()
        perms = await bot.get_permissions(check_id, me)
        return bool(getattr(perms, "is_admin", False) or getattr(perms, "is_creator", False))
    except Exception as e:
        log.error("bot admin check %s: %s", ch, e)
        return False


async def missing_channels(uid: int) -> list[str]:
    if not db.get_settings().get("op_enabled", True):
        return []
    channels = db.get_settings().get("channels", [])
    missing = []
    for ch in channels:
        check_id, _ = parse_channel(ch)
        if not await bot_is_admin_in(ch):
            log.warning("бот не админ в канале %s — пропускаю проверку", ch)
            continue
        try:
            await bot.get_permissions(check_id, uid)
        except UserNotParticipantError:
            missing.append(ch)
        except Exception as e:
            log.error("channel check %s: %s", ch, e)
    return missing


async def send_join_prompt(chat_id: int, missing: list[str]):
    btn_text = db.get_settings().get("op_button_text", "📢 Подписаться")
    buttons = []
    for ch in missing:
        check_id, url = parse_channel(ch)
        buttons.append([Button.url(btn_text, url)])
    buttons.append([Button.inline("✅  Я подписался", b"check_sub")])
    await bot.send_message(
        chat_id,
        "<b>🔒 ТРЕБУЕТСЯ ПОДПИСКА</b>\n\n"
        "Для использования бота подпишись на каналы:",
        buttons=buttons,
        parse_mode="html",
    )


async def main_text():
    return (
        "⚡️ <b>Snoser Panel</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "🚀 <b>Запуск</b> — отправить жалобы\n"
        "👤 <b>Профиль</b> — подписка и статистика\n"
        "ℹ️ <b>Информация</b> — методы и правила\n"
        "👥 <b>Рефералка</b> — пригласить друзей\n"
        "🎟 <b>Промокод</b> — активировать код\n"
        "🛒 <b>Покупка</b> — продлить доступ\n\n"
        "<i>Выбери раздел ниже 👇</i>"
    )


async def safe_delete(msg):
    try:
        await msg.delete()
    except Exception:
        pass


async def safe_edit(event, text, buttons=None):
    try:
        msg = await event.get_message()
        if msg and msg.media:
            await msg.delete()
            await bot.send_message(event.chat_id, text, buttons=buttons, parse_mode="html")
        else:
            await event.edit(text, buttons=buttons, parse_mode="html")
    except MessageNotModifiedError:
        pass


def valid_banners() -> list[str]:
    banners = db.get_settings().get("banners", [])
    out = []
    for b in banners:
        p = db.resolve_path(b)
        if p and os.path.exists(p):
            out.append(p)
        else:
            alt = os.path.join(os.path.dirname(__file__), b)
            if os.path.exists(alt):
                out.append(alt)
            else:
                alt2 = os.path.join(BASE_DIR, b)
                if os.path.exists(alt2):
                    out.append(alt2)
    return out


async def send_main(event, edit=False):
    uid = event.sender_id
    is_adm = db.is_admin(uid, ADMIN_IDS)
    text = await main_text()
    markup = kb.main_menu(is_adm)
    banners = valid_banners()

    if isinstance(event, events.CallbackQuery.Event):
        if banners:
            msg = await event.get_message()
            if msg and msg.media:
                try:
                    await event.edit(text, buttons=markup, parse_mode="html")
                except Exception:
                    await safe_edit(event, text, markup)
            else:
                banner = random.choice(banners)
                await msg.delete()
                await bot.send_file(event.chat_id, banner, caption=text, buttons=markup, parse_mode="html")
        else:
            try:
                await event.edit(text, buttons=markup, parse_mode="html")
            except MessageNotModifiedError:
                pass
    else:
        try:
            await event.delete()
        except Exception:
            pass
        await send_sticker(uid)
        if banners:
            banner = random.choice(banners)
            await bot.send_file(event.chat_id, banner, caption=text, buttons=markup, parse_mode="html")
        else:
            await bot.send_message(event.chat_id, text, buttons=markup, parse_mode="html")


async def send_sticker(chat_id):
    settings = db.get_settings()
    st = settings.get("sticker")

    if isinstance(st, dict) and st.get("id"):
        try:
            doc = InputDocument(
                id=int(st["id"]),
                access_hash=int(st["access_hash"]),
                file_reference=bytes.fromhex(st["file_reference"]),
            )
            await bot.send_file(chat_id, doc)
            return
        except Exception as e:
            log.error("sticker doc send: %s", e)

    if isinstance(st, str) and st:
        p = db.resolve_path(st)
        if p and os.path.exists(p):
            try:
                await bot.send_file(
                    chat_id,
                    p,
                    attributes=[DocumentAttributeSticker(alt="", stickerset=InputStickerSetEmpty())],
                )
            except Exception as e:
                log.error("sticker path send: %s", e)


async def notify_user(uid: int, text: str):
    await send_sticker(uid)
    try:
        await bot.send_message(uid, f"<b>{text}</b>", parse_mode="html")
    except Exception as e:
        log.error("notify %s: %s", uid, e)


@bot.on(events.NewMessage(pattern=r"^/start(\s+ref_(\d+))?$"))
async def cmd_start(event):
    uid = event.sender_id
    u = db.get_user(uid)
    sender = await event.get_sender()
    username = getattr(sender, "username", "") or ""
    if not u.get("id"):
        db.update_user(
            uid, id=uid, sub_until=0, is_admin=False, attacks=0,
            referrals=0, banned=False, username=username, reg_date=int(time.time()),
        )
    await send_main(event)


@bot.on(events.CallbackQuery(data=b"menu:main"))
async def cb_main(event):
    await event.answer()
    await send_main(event, edit=True)


@bot.on(events.CallbackQuery(data=b"menu:profile"))
async def cb_profile(event):
    uid = event.sender_id
    u = db.get_user(uid)
    sender = await event.get_sender()
    username = getattr(sender, "username", "") or ""
    cd = db.get_cooldown_left(uid)
    cd_block = f"\n⏳ <b>Кулдаун:</b> <b>{fmt_cd(cd)}</b>" if cd > 0 else ""
    text = (
        "👤 <b>ПРОФИЛЬ</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"🆔 <b>ID:</b> <code>{uid}</code>\n"
        f"🔗 <b>Username:</b> @{username}\n"
        f"💎 <b>Подписка:</b> {fmt_sub(uid)}\n"
        f"👥 <b>Рефералов:</b> <b>{u['referrals']}</b>\n"
        f"🚀 <b>Запусков:</b> <b>{u['attacks']}</b>\n"
        f"📅 <b>Регистрация:</b> <b>{fmt_reg(uid)}</b>"
        f"{cd_block}"
    )
    await safe_edit(event, text, [[Button.inline("◀️  Назад", b"menu:main")]])


@bot.on(events.CallbackQuery(data=b"menu:info"))
async def cb_info(event):
    text = (
        "ℹ️ <b>ИНФОРМАЦИЯ</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "📡 <b>Методы:</b> <b>Бот</b>, <b>Аккаунт</b>, <b>Линк</b>, <b>Канал</b>\n"
        "🎁 <b>Бонус:</b> 7 рефералов = <b>+1 день</b> подписки\n"
        "⏳ <b>Кулдаун после атаки:</b> <b>20 мин</b>\n\n"
        f"🔗 {INFO_URL}"
    )
    await safe_edit(event, text, [[Button.inline("◀️  Назад", b"menu:main")]])


@bot.on(events.CallbackQuery(data=b"menu:attack"))
async def cb_attack(event):
    uid = event.sender_id
    if db.is_banned(uid):
        await event.answer("❌ Вы забанены.", alert=True)
        return
    missing = await missing_channels(uid)
    if missing:
        await event.answer("❌ Подпишись на каналы.", alert=True)
        await send_join_prompt(event.chat_id, missing)
        return
    if not db.is_sub_active(uid):
        await event.answer("❌ Нужна подписка.", alert=True)
        return
    cd = db.get_cooldown_left(uid)
    if cd > 0:
        await event.answer(f"⏳ Кулдаун: {fmt_cd(cd)}", alert=True)
        return
    text = (
        "🚀 <b>ВЫБОР МЕТОДА</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "🤖 <b>Бот</b> — жалоба на бота\n"
        "👤 <b>Аккаунт</b> — жалоба на аккаунт\n"
        "🔗 <b>Линк</b> — жалоба на сообщение\n"
        "📺 <b>Канал</b> — жалоба на канал"
    )
    await safe_edit(event, text, kb.methods_menu())


@bot.on(events.CallbackQuery(pattern=r"^m:"))
async def cb_method(event):
    method = event.data.decode().split(":", 1)[1]
    labels = {"bot": "бота", "account": "аккаунт", "link": "сообщение", "channel": "канал"}
    text = (
        f"📁 <b>КАТЕГОРИИ</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"Жалоба на <b>{labels.get(method, method)}</b>\n"
        f"Выбери категорию нарушения:"
    )
    await safe_edit(event, text, kb.categories_menu(method))


@bot.on(events.CallbackQuery(pattern=r"^cat:"))
async def cb_category(event):
    _, method, idx_s = event.data.decode().split(":", 2)
    idx = int(idx_s)
    cats = list(CATEGORIES.get(method, {}).keys())
    category = cats[idx]
    text = (
        f"{kb.cat_emoji(category)} <b>{category}</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"Выбери подкатегорию:"
    )
    await safe_edit(event, text, kb.subcategories_menu(method, idx))


@bot.on(events.CallbackQuery(pattern=r"^sub:"))
async def cb_sub(event):
    _, method, cat_idx_s, sub_idx_s = event.data.decode().split(":", 3)
    cat_idx = int(cat_idx_s)
    sub_idx = int(sub_idx_s)
    cats = list(CATEGORIES.get(method, {}).keys())
    category = cats[cat_idx]
    sub = CATEGORIES[method][category][sub_idx]

    uid = event.sender_id
    state[uid] = {"method": method, "category": category, "sub": sub, "await": "target"}

    hint = {
        "bot": "Отправь @юзернейм бота:",
        "account": "Отправь @юзернейм или ссылку на аккаунт:",
        "link": "Отправь ссылку на сообщение:",
        "channel": "Отправь @юзернейм канала или ссылку на сообщение из канала:",
    }.get(method, "Отправь ссылку или @юзернейм:")

    text = (
        "🎯 <b>ЦЕЛЬ АТАКИ</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"📁 <b>Путь:</b> <b>{category}</b> → <b>{sub}</b>\n\n"
        f"{hint}"
    )
    await safe_edit(event, text, [[Button.inline("◀️  Назад", b"menu:attack")]])


@bot.on(events.NewMessage)
async def on_text(event):
    if event.text.startswith("/"):
        return
    uid = event.sender_id
    st = state.get(uid)
    if not st:
        return
    action = st.get("await")
    text = event.text.strip()

    if action == "target":
        if db.is_banned(uid):
            await event.reply("<b>❌ Вы забанены.</b>", parse_mode="html")
            state.pop(uid, None)
            return
        missing = await missing_channels(uid)
        if missing:
            await send_join_prompt(event.chat_id, missing)
            state.pop(uid, None)
            return
        if not db.is_sub_active(uid):
            await event.reply("<b>❌ Подписка истекла.</b>", parse_mode="html")
            state.pop(uid, None)
            return
        cd = db.get_cooldown_left(uid)
        if cd > 0:
            await event.reply(f"<b>⏳ Кулдаун: {fmt_cd(cd)}</b>", parse_mode="html")
            state.pop(uid, None)
            return

        method, category, sub = st["method"], st["category"], st["sub"]

        username, msg_id = parse_target(text)

        if method == "bot":
            if not text.startswith("@") and "t.me/" not in text:
                await event.reply("<b>❌ Введите юзернейм бота (@username)</b>", parse_mode="html")
                return
            if msg_id is not None:
                await event.reply("<b>❌ Введите юзернейм бота, а не ссылку на сообщение</b>", parse_mode="html")
                return
            if "t.me/c/" in text or "t.me/+" in text:
                await event.reply("<b>❌ Это закрытый канал/ссылка. Отправьте @юзернейм бота</b>", parse_mode="html")
                return
        elif method == "account":
            if not text.startswith("@") and "t.me/" not in text:
                await event.reply("<b>❌ Введите юзернейм аккаунта (@username)</b>", parse_mode="html")
                return
            if msg_id is not None:
                await event.reply("<b>❌ Введите юзернейм аккаунта, а не ссылку на сообщение</b>", parse_mode="html")
                return
            if "t.me/c/" in text or "t.me/+" in text:
                await event.reply("<b>❌ Это закрытый канал/ссылка. Отправьте @юзернейм аккаунта</b>", parse_mode="html")
                return
        elif method == "link":
            if msg_id is None:
                await event.reply("<b>❌ Введите ссылку на сообщение (t.me/.../123)</b>", parse_mode="html")
                return
            if "t.me/c/" in text or "t.me/+" in text:
                await event.reply("<b>❌ Это закрытый канал/ссылка. Отправьте ссылку на открытый канал</b>", parse_mode="html")
                return
        elif method == "channel":
            if msg_id is None and not text.startswith("@") and "t.me/" not in text:
                await event.reply("<b>❌ Введите @юзернейм канала или ссылку на сообщение из канала</b>", parse_mode="html")
                return
            if "t.me/c/" in text or "t.me/+" in text:
                await event.reply("<b>❌ Это закрытый канал/ссылка. Отправьте @юзернейм канала или ссылку на сообщение из открытого канала</b>", parse_mode="html")
                return

        state.pop(uid, None)
        last_attack[uid] = {"method": method, "category": category, "sub": sub, "target": text}

        sender = await event.get_sender()
        sender_name = f"@{sender.username}" if getattr(sender, "username", "") else (sender.first_name or "—")
        sender_id = uid

        await event.delete()

        total_sessions = len(list_sessions())
        msg = await event.reply(
            "<b>⏳ АТАКА ЗАПУЩЕНА</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            f"🎯 <b>Цель:</b> <code>{text}</code>\n"
            f"📁 <b>Путь:</b> <b>{category}</b> → <b>{sub}</b>\n"
            f"📦 <b>Сессий:</b> <b>{total_sessions}</b>\n\n"
            f"<b>{progress_bar(0, total_sessions)}</b>",
            parse_mode="html",
        )

        last_edit = {"ts": 0.0}

        async def on_progress(done, total):
            now = time.time()
            if now - last_edit["ts"] < 1.0 and done < total:
                return
            last_edit["ts"] = now
            try:
                await msg.edit(
                    "<b>⏳ АТАКА ИДЁТ...</b>\n"
                    "━━━━━━━━━━━━━━━━━━━━\n\n"
                    f"🎯 <b>Цель:</b> <code>{text}</code>\n"
                    f"📁 <b>Путь:</b> <b>{category}</b> → <b>{sub}</b>\n"
                    f"📦 <b>Сессий:</b> <b>{total}</b>\n\n"
                    f"<b>{progress_bar(done, total)}</b>\n"
                    f"<b>Готово:</b> <b>{done}/{total}</b>",
                    parse_mode="html",
                )
            except Exception:
                pass

        counters = await send_cycle(text, method, category, sub, on_progress=on_progress)
        u = db.get_user(uid)
        db.update_user(uid, attacks=u["attacks"] + 1)
        db.set_cooldown(uid, 1200)
        db.add_worker_record(text, method, category, sub, uid)

        method_label = {"bot": "Ботовый-снос", "account": "Аккаунт", "link": "Линк", "channel": "Канал"}.get(method, method)
        now_msk = time.strftime("%H:%M:%S", time.localtime(time.time() + 3 * 3600))

        public_report = PUBLIC_LOG_TEMPLATE.format(
            method_label=method_label,
            target=text,
            category=category,
            success=counters["success"],
            failed=counters["failed"],
            time=now_msk,
        )

        admin_report = ADMIN_LOG_TEMPLATE.format(
            method_label=method_label,
            target=text,
            category=category,
            text=make_preview_text(method, category, sub),
            sender_name=sender_name,
            sender_id=sender_id,
            success=counters["success"],
            failed=counters["failed"],
            skip=counters["skip"],
            flood=counters["flood"],
            dead=counters["dead"],
            time=now_msk,
        )

        buttons = [
            [Button.inline("📡 Поставить на мониторинг", b"monitor_add")],
            [Button.inline("◀️  Назад", b"menu:attack")],
        ]

        await msg.edit(admin_report, buttons=buttons, parse_mode="html")

        rows_html = []
        for ln in counters["lines"]:
            status = ln["status"]
            reason = ln["reason"]
            if status == "ok":
                color = "#22c55e"
                mark = "✅ доставлено"
            elif status == "skip":
                color = "#f59e0b"
                mark = f"⚠️ пропуск: {reason}"
            elif status == "flood":
                color = "#3b82f6"
                mark = f"⏳ флуд: {reason}"
            elif status == "dead":
                color = "#6b7280"
                mark = f"💀 мёртвая: {reason}"
            else:
                color = "#ef4444"
                mark = f"❌ ошибка: {reason}"
            rows_html.append(
                f"<tr>"
                f"<td style='color:{color};font-weight:bold'>{status}</td>"
                f"<td>{ln['session']}</td>"
                f"<td>{ln['time']}</td>"
                f"<td style='color:{color}'>{mark}</td>"
                f"<td>{ln['ok']}</td>"
                f"<td>{ln['fail']}</td>"
                f"</tr>"
            )

        html = f"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<title>Лог атаки — {counters['target']}</title>
<style>
  body {{
    background: #0b0f17;
    color: #e5e7eb;
    font-family: 'Segoe UI', Arial, sans-serif;
    padding: 24px;
  }}
  h1 {{ font-size: 20px; margin-bottom: 4px; color: #f9fafb; }}
  .meta {{ color: #9ca3af; font-size: 14px; margin-bottom: 16px; }}
  .meta b {{ color: #f9fafb; }}
  table {{
    width: 100%;
    border-collapse: collapse;
    background: #111827;
    border-radius: 8px;
    overflow: hidden;
    font-size: 14px;
  }}
  th {{
    background: #1f2937;
    color: #93c5fd;
    padding: 10px;
    text-align: left;
    font-weight: 600;
  }}
  td {{
    padding: 10px;
    border-top: 1px solid #1f2937;
  }}
  tr:hover {{ background: #1a2233; }}
  .summary {{
    display: flex;
    gap: 24px;
    margin: 16px 0;
    flex-wrap: wrap;
  }}
  .summary div {{
    background: #111827;
    padding: 10px 16px;
    border-radius: 8px;
    font-size: 14px;
  }}
  .summary b {{ color: #93c5fd; font-size: 16px; }}
</style>
</head>
<body>
<h1>🎯 Лог атаки</h1>
<div class="meta">Цель: <b>{counters['target']}</b> · Путь: <b>{counters['reason']}</b></div>
<div class="summary">
   <div>Всего сессий: <b>{counters['total']}</b></div>
  <div>Успешно: <b style="color:#22c55e">{counters['success']}</b></div>
  <div>Ошибок: <b style="color:#ef4444">{counters['failed']}</b></div>
  <div>Попыток: <b>{counters['total_attempts']}</b></div>
  <div>ok: <b>{counters['ok']}</b> · err: <b>{counters['err']}</b> · skip: <b>{counters['skip']}</b> · flood: <b>{counters['flood']}</b> · dead: <b>{counters['dead']}</b></div>
</div>
<table>
<tr>
  <th>Статус</th>
  <th>Сессия</th>
  <th>Время</th>
  <th>Причина / результат</th>
  <th>OK</th>
  <th>FAIL</th>
</tr>
{''.join(rows_html)}
</table>
</body>
</html>"""

        path = BASE_DIR / "attack_log.html"
        path.write_text(html, encoding="utf-8")
        await bot.send_file(
            event.chat_id,
            str(path),
            caption="<b>📄 ЛОГ АТАКИ</b>",
            parse_mode="html",
        )

        log_channel = db.get_settings().get("log_channel", "").strip()
        if log_channel:
            try:
                ch_id = int(log_channel) if log_channel.lstrip("-").isdigit() else log_channel
                await bot.send_message(ch_id, public_report, parse_mode="html")
            except Exception as e:
                log.error("log channel send: %s", e)

        admin_log_channel = db.get_settings().get("admin_log_channel", "").strip()
        if admin_log_channel:
            try:
                ch_id = int(admin_log_channel) if admin_log_channel.lstrip("-").isdigit() else admin_log_channel
                send_btn = [[Button.inline("📤 Отправить в обычный лог", b"send_public_log")]]
                sent = await bot.send_message(ch_id, admin_report, buttons=send_btn, parse_mode="html")
                pending_public_logs[sent.id] = {
                    "text": public_report,
                    "chat_id": ch_id,
                }
            except Exception as e:
                log.error("admin log channel send: %s", e)
        return

    if action == "promo":
        res = db.activate_promo(text, uid)
        await event.reply(f"<b>{res}</b>", parse_mode="html")
        state.pop(uid, None)
        return

    if action == "admin_uid":
        target = int(text) if text.isdigit() else 0
        if target == 0:
            await event.reply("<b>⚠️ Введи числовой ID.</b>", parse_mode="html")
            return
        state[uid] = {"await": "admin_days", "target_uid": target}
        await event.reply(
            f"<b>👤 ID:</b> {target}\n\n<b>Выбери срок подписки:</b>",
            buttons=kb.give_days_menu(target),
            parse_mode="html",
        )
        return

    if action == "admin_revoke":
        target = int(text) if text.isdigit() else 0
        db.revoke_sub(target)
        await event.reply(f"<b>✅ Подписка снята → {target}</b>", parse_mode="html")
        state.pop(uid, None)
        return

    if action == "admin_make_admin":
        target = int(text) if text.isdigit() else 0
        db.update_user(target, is_admin=True)
        db.give_sub(target, forever=True)
        await event.reply(f"<b>👑 Админ выдан → {target} (подписка навсегда)</b>", parse_mode="html")
        await notify_user(target, "👑 Вам выдана админка и подписка навсегда")
        state.pop(uid, None)
        return

    if action == "admin_promo":
        parts = text.split()
        if len(parts) != 3:
            await event.reply("<b>⚠️ Формат: КОД ДНЕЙ ЛИМИТ</b>", parse_mode="html")
            return
        code = parts[0].upper()
        if not parts[1].isdigit() or not parts[2].isdigit():
            await event.reply("<b>⚠️ Дни и лимит должны быть числами.</b>", parse_mode="html")
            return
        days = int(parts[1])
        limit = int(parts[2])
        db.create_promo(code, days, limit)
        await event.reply(
            f"<b>🎟 Промокод создан</b>\n"
            f"🔑 Код: <code>{code}</code>\n"
            f"📅 Дней: <b>{days}</b>\n"
            f"🔢 Лимит активаций: <b>{limit}</b>",
            parse_mode="html",
        )
        state.pop(uid, None)
        return

    if action == "admin_channel_add":
        db.add_channel(text)
        await event.reply(
            "<b>✅ Канал добавлен</b>\n\n"
            "Формат: <code>-100xxxxxxxxxx|https://t.me/+xxxx</code>",
            parse_mode="html",
        )
        state.pop(uid, None)
        return

    if action == "admin_op_btn_text":
        db.set_setting("op_button_text", text)
        await event.reply(f"<b>✅ Текст кнопки ОП: {text}</b>", parse_mode="html")
        state.pop(uid, None)
        return

    if action == "admin_log_channel":
        db.set_setting("log_channel", text.strip())
        await event.reply(f"<b>✅ Лог-канал установлен: {text.strip()}</b>", parse_mode="html")
        state.pop(uid, None)
        return

    if action == "admin_admin_log_channel":
        db.set_setting("admin_log_channel", text.strip())
        await event.reply(f"<b>✅ Админ-лог установлен: {text.strip()}</b>", parse_mode="html")
        state.pop(uid, None)
        return


@bot.on(events.CallbackQuery(pattern=r"^givedays:"))
async def cb_givedays(event):
    if not db.is_admin(event.sender_id, ADMIN_IDS):
        return
    _, target_s, days_s = event.data.decode().split(":", 2)
    target = int(target_s)
    days = int(days_s)
    if days == -1:
        db.give_sub(target, forever=True)
        label = "Навсегда"
    else:
        db.give_sub(target, days=days)
        label = f"{days} дн."
    await safe_edit(
        event,
        f"<b>✅ Подписка выдана</b>\n\n"
        f"👤 <b>ID:</b> <code>{target}</code>\n"
        f"📅 <b>Срок:</b> <b>{label}</b>",
        [[Button.inline("◀️  Назад", b"admin:main")]],
    )
    await notify_user(target, f"💎 Вам выдана подписка: {label}")


@bot.on(events.CallbackQuery(data=b"monitor_add"))
async def cb_monitor_add(event):
    uid = event.sender_id
    att = last_attack.get(uid)
    if not att:
        await event.answer("❌ Нет данных об атаке.", alert=True)
        return
    db.add_monitor(uid, att["target"], att["method"], att["category"], att["sub"])
    await event.answer("✅ Мониторинг поставлен", alert=True)
    await safe_edit(
        event,
        f"<b>📡 Мониторинг поставлен</b>\n\n"
        f"🎯 <b>Цель:</b> <code>{att['target']}</code>\n"
        f"📁 <b>Путь:</b> <b>{att['category']}</b> → <b>{att['sub']}</b>\n\n"
        "Проверка каждые <b>10 минут</b>",
        [
            [Button.inline("◀️  Назад", b"menu:attack")],
        ],
    )


@bot.on(events.CallbackQuery(pattern=r"^monitor_del:"))
async def cb_monitor_del(event):
    target = event.data.decode().split(":", 1)[1]
    db.remove_monitor(target)
    await event.answer("✅ Мониторинг убран", alert=True)
    await safe_edit(
        event,
        f"<b>🗑 Мониторинг убран</b>\n\n"
        f"🎯 <b>Цель:</b> <code>{target}</code>",
        [[Button.inline("◀️  Назад", b"menu:attack")]],
    )


@bot.on(events.CallbackQuery(data=b"menu:promo"))
async def cb_promo(event):
    state[event.sender_id] = {"await": "promo"}
    await safe_edit(
        event,
        "<b>🎟 Активация промокода</b>\n\n"
        "Отправь код в чат:",
        [[Button.inline("◀️  Назад", b"menu:main")]],
    )


@bot.on(events.CallbackQuery(data=b"menu:ref"))
async def cb_ref(event):
    uid = event.sender_id
    me = await bot.get_me()
    link = f"https://t.me/{me.username}?start=ref_{uid}"
    u = db.get_user(uid)
    text = (
        "👥 <b>РЕФЕРАЛКА</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"👥 <b>Приглашено:</b> <b>{u['referrals']}</b>\n"
        "🎁 <b>За каждые 7 рефералов:</b> <b>+1 день</b>\n\n"
        f"🔗 <code>{link}</code>"
    )
    await safe_edit(event, text, [[Button.inline("◀️  Назад", b"menu:main")]])


@bot.on(events.CallbackQuery(data=b"menu:buy"))
async def cb_buy(event):
    lines = [
        "🛒 <b>ПОКУПКА ПОДПИСКИ</b>",
        "━━━━━━━━━━━━━━━━━━━━",
        "",
    ]
    for label, stars, usd, _ in BUY_TIERS:
        lines.append(f"• {label} — <b>⭐️ {stars}</b> / <b>${usd}</b>")
    lines.append("")
    lines.append("💵 USDT — <b>xrocket</b>")
    lines.append(f"⭐️ stars, gram, ₽ — <b>{PAYMENT_CONTACT}</b>")
    text = "\n".join(lines)
    await safe_edit(event, text, kb.buy_menu())


@bot.on(events.CallbackQuery(pattern=r"^buy:"))
async def cb_buy_tier(event):
    idx = int(event.data.decode().split(":", 1)[1])
    label, stars, usd, link = BUY_TIERS[idx]
    text = (
        f"<b>🧾 Счёт для покупки на {label}</b>\n\n"
        f"💵 <b>К оплате:</b> <b>{usd}</b>\n\n"
        f"🔗 {link}"
    )
    await safe_edit(event, text, [[Button.inline("◀️  Назад", b"menu:buy")]])


def admin_only(event):
    return db.is_admin(event.sender_id, ADMIN_IDS)


@bot.on(events.CallbackQuery(data=b"admin:main"))
async def cb_admin(event):
    if not admin_only(event):
        await event.answer("Нет доступа.", alert=True)
        return
    users = db.all_users()
    total = len(users)
    active = sum(1 for u in users.values() if u.get("sub_until") == -1 or u.get("sub_until", 0) > time.time())
    banned = sum(1 for u in users.values() if u.get("banned"))
    sessions = len(list_sessions())
    settings = db.get_settings()
    banners = len(valid_banners())
    channels = len(settings.get("channels", []))
    monitors = len(settings.get("monitors", {}))
    workers = len(settings.get("workers", []))
    op_on = "вкл" if settings.get("op_enabled", True) else "выкл"
    log_ch = settings.get("log_channel", "") or "—"
    admin_log_ch = settings.get("admin_log_channel", "") or "—"
    text = (
        "👑 <b>АДМИН-ПАНЕЛЬ</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"👥 <b>Юзеров:</b> <b>{total}</b> (акт. <b>{active}</b>, бан: <b>{banned}</b>)\n"
        f"🗂 <b>Сессий:</b> <b>{sessions}</b>\n"
        f"📋 <b>Задачи:</b> <b>{workers}</b>\n"
        f"📡 <b>Мониторинги:</b> <b>{monitors}</b>\n"
        f"📢 <b>Лог-канал:</b> <b>{log_ch}</b>\n"
        f"📢 <b>Админ-лог:</b> <b>{admin_log_ch}</b>\n"
        f"🖼 <b>Баннеры:</b> <b>{banners}/7</b> | Каналы: <b>{channels}</b> | ОП: <b>{op_on}</b>"
    )
    await safe_edit(event, text, kb.admin_menu())


@bot.on(events.CallbackQuery(data=b"admin:give_sub"))
async def cb_give_sub(event):
    if not admin_only(event):
        return
    state[event.sender_id] = {"await": "admin_uid"}
    await safe_edit(
        event,
        "<b>➕ Выдать подписку</b>\n\n"
        "Введи ID пользователя:",
        [[Button.inline("◀️  Назад", b"admin:main")]],
    )


@bot.on(events.CallbackQuery(data=b"admin:revoke_sub"))
async def cb_revoke_sub(event):
    if not admin_only(event):
        return
    state[event.sender_id] = {"await": "admin_revoke"}
    await safe_edit(
        event,
        "<b>➖ Забрать подписку</b>\n\n"
        "Введи ID пользователя:",
        [[Button.inline("◀️  Назад", b"admin:main")]],
    )


@bot.on(events.CallbackQuery(data=b"admin:make_admin"))
async def cb_make_admin(event):
    if not admin_only(event):
        return
    state[event.sender_id] = {"await": "admin_make_admin"}
    await safe_edit(
        event,
        "<b>👑 Выдать Админа</b>\n\n"
        "Введи ID пользователя:",
        [[Button.inline("◀️  Назад", b"admin:main")]],
    )


@bot.on(events.CallbackQuery(data=b"admin:promo"))
async def cb_admin_promo(event):
    if not admin_only(event):
        return
    state[event.sender_id] = {"await": "admin_promo"}
    await safe_edit(
        event,
        "<b>🎟 Создание промокода</b>\n\n"
        "Введи в формате: <code>КОД ДНЕЙ ЛИМИТ</code>",
        [[Button.inline("◀️  Назад", b"admin:main")]],
    )


@bot.on(events.CallbackQuery(data=b"admin:users"))
async def cb_users(event):
    if not admin_only(event):
        return
    users = db.all_users()
    if not users:
        text = "<b>👥 ЮЗЕРЫ</b>\n\nПусто."
    else:
        lines = ["<b>👥 ЮЗЕРЫ</b>", ""]
        for uid_s in list(users.keys())[:50]:
            uid = int(uid_s)
            u = db.get_user(uid)
            uname = f" (@{u['username']})" if u.get("username") else ""
            adm = " 👑" if u.get("is_admin") else ""
            sub = fmt_sub(uid)
            reg = fmt_reg(uid)
            lines.append(f"• {uid_s}{uname}{adm} — {sub} | рег. {reg}")
        text = "\n".join(lines)
    if len(text) > 3500:
        text = text[:3500] + "\n...обрезано"
    await safe_edit(event, text, [[Button.inline("◀️  Назад", b"admin:main")]])


@bot.on(events.CallbackQuery(data=b"admin:sessions"))
async def cb_sessions(event):
    if not admin_only(event):
        return
    ss = list_sessions()
    if not ss:
        text = "<b>📦 СЕССИИ</b>\n\nПусто."
    else:
        lines = [f"<b>📦 Сессии ({len(ss)})</b>", ""]
        for s in ss:
            lines.append(f"• <code>{s.stem}</code>")
        text = "\n".join(lines)
    if len(text) > 3500:
        text = text[:3500] + "\n...обрезано"
    await safe_edit(event, text, [[Button.inline("◀️  Назад", b"admin:main")]])


@bot.on(events.CallbackQuery(data=b"admin:check_sessions"))
async def cb_check_sessions(event):
    if not admin_only(event):
        return
    await safe_edit(event, "<b>⏳ Проверка сессий...</b>", [[Button.inline("◀️  Назад", b"admin:main")]])
    invalid, summary = await check_all_sessions_valid()
    last_invalid[event.sender_id] = [p.name for p in invalid]
    text = "<b>✅ Проверка сессий</b>\n\n" + "\n".join(summary)
    if len(text) > 3500:
        text = text[:3500] + "\n...обрезано"
    buttons = []
    if invalid:
        buttons.append([Button.inline(f"🗑 Удалить невалидные ({len(invalid)})", b"admin:del_invalid")])
    buttons.append([Button.inline("◀️  Назад", b"admin:main")])
    await safe_edit(event, text, buttons)


@bot.on(events.CallbackQuery(data=b"admin:del_invalid"))
async def cb_del_invalid(event):
    if not admin_only(event):
        return
    names = last_invalid.get(event.sender_id, [])
    if not names:
        await event.answer("Нечего удалять.", alert=True)
        return
    removed = 0
    for name in names:
        p = SESSIONS_DIR / name
        try:
            if p.exists():
                p.unlink()
                removed += 1
        except Exception as e:
            log.error("delete %s: %s", p, e)
    last_invalid[event.sender_id] = []
    await safe_edit(
        event,
        f"<b>🗑 Удалено невалидных сессий: {removed}</b>",
        [[Button.inline("◀️  Назад", b"admin:main")]],
    )


@bot.on(events.CallbackQuery(data=b"admin:check_spam"))
async def cb_check_spam(event):
    if not admin_only(event):
        return
    await safe_edit(event, "<b>⏳ Проверка SpamBot...</b>", [[Button.inline("◀️  Назад", b"admin:main")]])
    summary = await check_all_sessions_spam()
    text = "<b>🚫 Проверка СБ</b>\n\n" + "\n".join(summary)
    if len(text) > 3500:
        text = text[:3500] + "\n...обрезано"
    await safe_edit(event, text, [[Button.inline("◀️  Назад", b"admin:main")]])


@bot.on(events.CallbackQuery(data=b"admin:logs"))
async def cb_logs(event):
    if not admin_only(event):
        return
    if not LOG_FILE.exists():
        await safe_edit(
            event,
            "<b>📄 ЛОГИ</b>\n\nПусто.",
            [[Button.inline("◀️  Назад", b"admin:main")]],
        )
        return
    content = LOG_FILE.read_text(encoding="utf-8", errors="ignore")
    if len(content) <= 3500:
        await safe_edit(
            event,
            f"<b>📄 ЛОГИ</b>\n<pre>{content}</pre>",
            [[Button.inline("◀️  Назад", b"admin:main")]],
        )
    else:
        await safe_edit(
            event,
            "<b>📄 Логи отправлены файлом ниже.</b>",
            [[Button.inline("◀️  Назад", b"admin:main")]],
        )
        await bot.send_file(event.chat_id, LOG_FILE, caption="<b>📄 report.log</b>", parse_mode="html")


@bot.on(events.CallbackQuery(data=b"admin:banner"))
async def cb_banner(event):
    if not admin_only(event):
        return
    state[event.sender_id] = {"await": "admin_banner"}
    await safe_edit(
        event,
        "<b>🖼 Баннер для меню</b>\n\n"
        "Отправь фото в чат — сохраню как баннер.",
        [[Button.inline("◀️  Назад", b"admin:main")]],
    )


@bot.on(events.CallbackQuery(data=b"admin:sticker"))
async def cb_sticker(event):
    if not admin_only(event):
        return
    state[event.sender_id] = {"await": "admin_sticker"}
    await safe_edit(
        event,
        "<b>🎨 Стикер приветствия</b>\n\n"
        "Отправь стикер в чат — сохраню его.",
        [[Button.inline("◀️  Назад", b"admin:main")]],
    )


@bot.on(events.NewMessage(func=lambda e: e.photo or e.sticker))
async def on_media(event):
    uid = event.sender_id
    st = state.get(uid)
    if not st or st.get("await") not in ("admin_banner", "admin_sticker"):
        return
    if not db.is_admin(uid, ADMIN_IDS):
        return
    action = st.get("await")

    if action == "admin_sticker":
        if not event.sticker:
            await event.reply("<b>⚠️ Это не стикер.</b>", parse_mode="html")
            return
        try:
            sticker = event.sticker
            pack_info = {}
            for attr in sticker.attributes:
                if isinstance(attr, DocumentAttributeSticker):
                    pack = attr.stickerset
                    if hasattr(pack, "id"):
                        pack_info = {"pack_id": pack.id, "pack_access_hash": getattr(pack, "access_hash", 0)}
                    elif hasattr(pack, "short_name"):
                        pack_info = {"pack_short_name": pack.short_name}
                    break

            data = {
                "id": sticker.id,
                "access_hash": sticker.access_hash,
                "file_reference": sticker.file_reference.hex(),
                **pack_info,
            }
            db.set_setting("sticker", data)
            await event.reply("<b>✅ Стикер сохранён (по ID)</b>", parse_mode="html")
        except Exception as e:
            log.error("sticker save: %s", e)
            await event.reply(f"<b>⚠️ Ошибка: {e}</b>", parse_mode="html")
        state.pop(uid, None)
        return

    if action == "admin_banner":
        if not event.photo:
            await event.reply("<b>⚠️ Это не фото.</b>", parse_mode="html")
            return
        try:
            path = BANNERS_DIR / f"banner_{int(time.time())}.jpg"
            await event.download_media(str(path))
            rel = f"banners/{path.name}"
            count = db.add_banner(rel)
            await event.reply(f"<b>✅ Баннер сохранён (всего: {count})</b>", parse_mode="html")
        except Exception as e:
            log.error("banner save: %s", e)
            await event.reply(f"<b>⚠️ Ошибка: {e}</b>", parse_mode="html")
        state.pop(uid, None)
        return


@bot.on(events.CallbackQuery(data=b"admin:channels"))
async def cb_channels(event):
    if not admin_only(event):
        return
    channels = db.get_settings().get("channels", [])
    lines = ["<b>📢 Каналы (ОП)</b>", ""]
    if channels:
        for ch in channels:
            lines.append(f"• {ch}")
    else:
        lines.append("Пусто.")
    text = "\n".join(lines)
    buttons = [[Button.inline("➕  Добавить канал", b"admin:ch_add")]]
    buttons.append([Button.inline("🔄  Вкл/Выкл ОП", b"admin:op_toggle")])
    buttons.append([Button.inline("✏️  Текст кнопки ОП", b"admin:op_btn_text")])
    for i, ch in enumerate(channels):
        buttons.append([Button.inline(f"❌  Удалить {ch}", f"admin:ch_del:{i}".encode())])
    buttons.append([Button.inline("🔍  Проверить права бота", b"admin:op_check")])
    buttons.append([Button.inline("◀️  Назад", b"admin:main")])
    await safe_edit(event, text, buttons)


@bot.on(events.CallbackQuery(data=b"admin:op_toggle"))
async def cb_op_toggle(event):
    if not admin_only(event):
        return
    cur = db.get_settings().get("op_enabled", True)
    db.set_setting("op_enabled", not cur)
    await event.answer("ОП включена" if not cur else "ОП выключена")
    await cb_channels(event)


@bot.on(events.CallbackQuery(data=b"admin:op_btn_text"))
async def cb_op_btn_text(event):
    if not admin_only(event):
        return
    state[event.sender_id] = {"await": "admin_op_btn_text"}
    await safe_edit(
        event,
        "<b>✏️ Текст кнопки ОП</b>\n\n"
        "Отправь новый текст (например: 📢 Подписаться):",
        [[Button.inline("◀️  Назад", b"admin:channels")]],
    )


@bot.on(events.CallbackQuery(data=b"admin:op_check"))
async def cb_op_check(event):
    if not admin_only(event):
        return
    channels = db.get_settings().get("channels", [])
    if not channels:
        await event.answer("Каналов нет.", alert=True)
        return
    lines = ["<b>🔍 Права бота в каналах</b>", ""]
    for ch in channels:
        ok = await bot_is_admin_in(ch)
        lines.append(f"• {ch} — {'✅ админ' if ok else '❌ не админ'}")
    await safe_edit(
        event,
        "\n".join(lines),
        [[Button.inline("◀️  Назад", b"admin:channels")]],
    )


@bot.on(events.CallbackQuery(data=b"admin:ch_add"))
async def cb_ch_add(event):
    if not admin_only(event):
        return
    state[event.sender_id] = {"await": "admin_channel_add"}
    await safe_edit(
        event,
        "<b>➕ Добавить канал</b>\n\n"
        "Формат: <code>-100xxxxxxxxxx|https://t.me/+xxxx</code>",
        [[Button.inline("◀️  Назад", b"admin:channels")]],
    )


@bot.on(events.CallbackQuery(pattern=r"^admin:ch_del:"))
async def cb_ch_del(event):
    if not admin_only(event):
        return
    idx = int(event.data.decode().split(":", 2)[2])
    db.remove_channel(idx)
    await cb_channels(event)


@bot.on(events.CallbackQuery(data=b"admin:monitors"))
async def cb_monitors(event):
    if not admin_only(event):
        return
    monitors = db.get_settings().get("monitors", {})
    if not monitors:
        text = "<b>📡 Мониторинги</b>\n\nПусто."
        buttons = [[Button.inline("◀️  Назад", b"admin:main")]]
    else:
        lines = [f"<b>📡 Мониторинги ({len(monitors)})</b>", ""]
        buttons = []
        for i, (target, m) in enumerate(monitors.items()):
            lines.append(
                f"• {target} — {'✅ жив' if m.get('alive') else '❌ мёртв'} | by <code>{m.get('by')}</code>"
            )
            buttons.append([Button.inline(f"🗑 Убрать {target[:20]}", f"monitor_del:{target}".encode()[:64])])
        text = "\n".join(lines)
        buttons.append([Button.inline("◀️  Назад", b"admin:main")])
    if len(text) > 3500:
        text = text[:3500] + "\n...обрезано"
    await safe_edit(event, text, buttons)


@bot.on(events.CallbackQuery(data=b"admin:log_channel"))
async def cb_log_channel(event):
    if not admin_only(event):
        return
    state[event.sender_id] = {"await": "admin_log_channel"}
    current = db.get_settings().get("log_channel", "") or "—"
    await safe_edit(
        event,
        f"<b>📢 Лог-канал</b>\n\n"
        f"Текущий: <code>{current}</code>\n\n"
        f"Отправь ID канала/чата (например <code>-1001234567890</code>). "
        f"Бот должен быть админом в этом канале.",
        [[Button.inline("◀️  Назад", b"admin:main")]],
    )


@bot.on(events.CallbackQuery(data=b"admin:admin_log_channel"))
async def cb_admin_log_channel(event):
    if not admin_only(event):
        return
    state[event.sender_id] = {"await": "admin_admin_log_channel"}
    current = db.get_settings().get("admin_log_channel", "") or "—"
    await safe_edit(
        event,
        f"<b>📢 Админ-лог</b>\n\n"
        f"Текущий: <code>{current}</code>\n\n"
        f"Отправь ID канала/чата (например <code>-1001234567890</code>). "
        f"Бот должен быть админом в этом канале.",
        [[Button.inline("◀️  Назад", b"admin:main")]],
    )


@bot.on(events.CallbackQuery(data=b"send_public_log"))
async def cb_send_public_log(event):
    if not db.is_admin(event.sender_id, ADMIN_IDS):
        await event.answer("Нет доступа.", alert=True)
        return
    msg = await event.get_message()
    data = pending_public_logs.get(msg.id)
    if not data:
        await event.answer("Лог уже отправлен или не найден.", alert=True)
        return
    log_channel = db.get_settings().get("log_channel", "").strip()
    if not log_channel:
        await event.answer("Обычный лог-канал не настроен.", alert=True)
        return
    try:
        ch_id = int(log_channel) if log_channel.lstrip("-").isdigit() else log_channel
        await bot.send_message(ch_id, data["text"], parse_mode="html")
        pending_public_logs.pop(msg.id, None)
        await event.answer("✅ Отправлено в обычный лог", alert=True)
        try:
            await msg.edit(buttons=None)
        except Exception:
            pass
    except Exception as e:
        log.error("send public log: %s", e)
        await event.answer(f"Ошибка: {e}", alert=True)


async def check_target_alive(target: str, method: str) -> bool:
    from telethon import TelegramClient
    from config import API_ID, API_HASH

    username, msg_id = parse_target(target)
    if not username:
        return True

    sessions = list_sessions()
    if not sessions:
        return True

    for s in sessions[:10]:
        client = TelegramClient(str(s), API_ID, API_HASH)
        try:
            await client.connect()
            if not await client.is_user_authorized():
                await client.disconnect()
                continue
            entity = await resolve_username_on(client, username)
            if not entity:
                continue
            if msg_id:
                msgs = await client.get_messages(entity, ids=msg_id)
                alive = bool(msgs)
            else:
                alive = True
            await client.disconnect()
            return alive
        except Exception:
            try:
                await client.disconnect()
            except Exception:
                pass
            continue

    return True


async def monitor_loop():
    while True:
        await asyncio.sleep(600)
        monitors = db.get_settings().get("monitors", {})
        if not monitors:
            continue
        for target, m in list(monitors.items()):
            alive = await check_target_alive(target, m.get("method", "link"))
            prev = m.get("alive", True)
            m["alive"] = alive
            m["last_check"] = int(time.time())
            if not alive and prev:
                try:
                    await bot.send_message(
                        m["by"],
                        f"<b>❌ Цель умерла:</b> <code>{target}</code>",
                        parse_mode="html",
                    )
                except Exception:
                    pass
            monitors[target] = m
            db.set_setting("monitors", monitors)


async def run_bot():
    delay = int(os.environ.get("TELEGRAM_STARTUP_DELAY", "60"))
    if delay > 0:
        print(f"⏳ Ждём {delay} секунд перед подключением...")
        await asyncio.sleep(delay)
    await bot.start(bot_token=BOT_TOKEN)
    print("Бот запущен")
    asyncio.create_task(monitor_loop())
    await bot.run_until_disconnected()


def handle_sigterm(signum, frame):
    print("SIGTERM получен, отключаемся...")
    try:
        bot.loop.create_task(bot.disconnect())
    except Exception:
        pass


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, handle_sigterm)
    try:
        bot.loop.run_until_complete(run_bot())
    except KeyboardInterrupt:
        pass