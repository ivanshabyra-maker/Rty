import os
import random
import time
import logging
import asyncio

from telethon import TelegramClient, events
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
from texts import CATEGORIES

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

bot = TelegramClient("bot_session", API_ID, API_HASH).start(bot_token=BOT_TOKEN)
state = {}
last_invalid = {}
last_attack = {}


def fmt_sub(uid: int) -> str:
    until = db.get_user(uid)["sub_until"]
    if until == -1:
        return "✅ Активна (Навсегда)"
    if until <= time.time():
        return "❌ Не активна"
    left = int(until - time.time())
    d, rem = divmod(left, 86400)
    h, rem = divmod(rem, 3600)
    m = rem // 60
    return f"✅ Активна ({d}д {h}ч {m}м)"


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


async def resolve_username(username: str):
    username = username.lstrip("@")
    for attempt in range(3):
        try:
            return await bot.get_entity(username)
        except Exception:
            pass
        try:
            from telethon.tl.functions.contacts import ResolveUsernameRequest
            res = await bot(ResolveUsernameRequest(username))
            if res.users:
                return res.users[0]
            if res.chats:
                return res.chats[0]
        except Exception:
            pass
        await asyncio.sleep(1 + attempt)
    return None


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
        "<b>🔒 Для использования бота подпишись на каналы:</b>",
        buttons=buttons,
        parse_mode="html",
    )


async def main_text():
    return (
        "<b>⚡️ Snoser Panel</b>\n"
        "──────────────\n"
        "<b>🚀  Запуск</b> — отправить жалобы\n"
        "<b>👤  Профиль</b> — подписка и статистика\n"
        "<b>ℹ️  Информация</b> — методы и правила\n"
        "<b>👥  Рефераль</b> — пригласить друзей\n"
        "<b>🎟  Промокод</b> — активировать код\n"
        "<b>🛒  Покупка</b> — продлить доступ"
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


async def send_main(event, edit=False):
    uid = event.sender_id
    is_adm = db.is_admin(uid, ADMIN_IDS)
    text = await main_text()
    markup = kb.main_menu(is_adm)
    settings = db.get_settings()
    banners = settings.get("banners", [])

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

    if isinstance(st, str) and st and os.path.exists(st):
        try:
            await bot.send_file(
                chat_id,
                st,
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
    else:
        db.update_user(uid, username=username)

    m = event.pattern_match
    if m and m.group(2):
        ref_uid = int(m.group(2))
        if ref_uid != uid and not u.get("referrer"):
            db.update_user(uid, referrer=ref_uid)
            db.add_referral(ref_uid, uid)

    state.pop(uid, None)
    await send_sticker(event.chat_id)

    missing = await missing_channels(uid)
    if missing:
        await event.delete()
        await send_join_prompt(event.chat_id, missing)
        return

    await send_main(event, edit=False)


@bot.on(events.CallbackQuery(data=b"check_sub"))
async def cb_check_sub(event):
    uid = event.sender_id
    missing = await missing_channels(uid)
    if missing:
        await event.answer("❌ Ты ещё не подписан.", alert=True)
        return
    await event.answer("✅ Подписка подтверждена")
    await send_main(event, edit=True)


@bot.on(events.CallbackQuery(data=b"menu:main"))
async def cb_main(event):
    state.pop(event.sender_id, None)
    missing = await missing_channels(event.sender_id)
    if missing:
        await send_join_prompt(event.chat_id, missing)
        await event.answer()
        return
    await send_main(event, edit=True)


@bot.on(events.CallbackQuery(data=b"menu:profile"))
async def cb_profile(event):
    uid = event.sender_id
    u = db.get_user(uid)
    sender = await event.get_sender()
    username = getattr(sender, "username", "") or ""
    cd = db.get_cooldown_left(uid)
    cd_line = f"\n<b>└─ ⏳ Кулдаун: {fmt_cd(cd)}</b>" if cd > 0 else ""
    text = (
        "<b>👤 Профиль</b>\n"
        "──────────────\n"
        f"<b>└─ 🆔 ID: {uid}</b>\n"
        f"<b>└─ 🔗 Username: @{username}</b>\n"
        f"<b>└─ 💎 Подписка: {fmt_sub(uid)}</b>\n"
        f"<b>└─ 👥 Рефералов: {u['referrals']}</b>\n"
        f"<b>└─ 🚀 Запусков задач: {u['attacks']}</b>\n"
        f"<b>└─ 📅 Регистрация: {fmt_reg(uid)}</b>"
        f"{cd_line}"
    )
    await safe_edit(event, text, [[Button.inline("◀️  Назад", b"menu:main")]])


@bot.on(events.CallbackQuery(data=b"menu:info"))
async def cb_info(event):
    text = (
        "<b>ℹ️ Информация</b>\n"
        "──────────────\n"
        "<b>└─ Доступны методы: Бот, Снежный и Линк</b>\n"
        "<b>└─ За каждые 7 рефералов: +1 день подписки</b>\n"
        "<b>└─ После атаки: кулдаун 20 мин на все методы</b>\n\n"
        f"<b>🔗 {INFO_URL}</b>"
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
        "<b>🚀 Выбор метода</b>\n"
        "──────────────\n"
        "<b>└─ 🤖 Бот — жалоба на бота</b>\n"
        "<b>└─ 👤 Аккаунт — жалоба на аккаунт</b>\n"
        "<b>└─ 🔗 Линк — жалоба на сообщение</b>"
    )
    await safe_edit(event, text, kb.methods_menu())


@bot.on(events.CallbackQuery(pattern=r"^m:"))
async def cb_method(event):
    method = event.data.decode().split(":", 1)[1]
    labels = {"bot": "бота", "account": "аккаунт", "link": "сообщение"}
    text = (
        f"<b>📁 Категории — жалоба на {labels.get(method, method)}</b>\n"
        "──────────────\n"
        "<b>└─ Выбери категорию нарушения:</b>"
    )
    await safe_edit(event, text, kb.categories_menu(method))


@bot.on(events.CallbackQuery(pattern=r"^cat:"))
async def cb_category(event):
    _, method, idx_s = event.data.decode().split(":", 2)
    idx = int(idx_s)
    cats = list(CATEGORIES.get(method, {}).keys())
    category = cats[idx]
    text = (
        f"<b>{kb.cat_emoji(category)} {category}</b>\n"
        "──────────────\n"
        "<b>└─ Выбери подкатегорию:</b>"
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

    text = (
        "<b>🎯 Цель атаки</b>\n"
        "──────────────\n"
        f"<b>└─ 📁 Путь: {category} → {sub}</b>\n\n"
        "<b>└─ Отправь ссылку или @юзернейм:</b>"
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
        state.pop(uid, None)
        last_attack[uid] = {"method": method, "category": category, "sub": sub, "target": text}

        await event.delete()

        total_sessions = len(list_sessions())
        msg = await event.reply(
            "<b>⏳ Атака запущена</b>\n"
            "──────────────\n"
            f"<b>└─ 🎯 Цель: {text}</b>\n"
            f"<b>└─ 📁 Путь: {category} → {sub}</b>\n"
            f"<b>└─ 📦 Сессий: {total_sessions}</b>\n\n"
            f"<b>└─ Прогресс: {progress_bar(0, total_sessions)}</b>",
            parse_mode="html",
        )

        last_edit = {"ts": 0.0}

        async def on_progress(done, total):
            now = time.time()
            if now - last_edit["ts"] < 1.5 and done < total:
                return
            last_edit["ts"] = now
            try:
                await msg.edit(
                    "<b>⏳ Атака идёт...</b>\n"
                    "──────────────\n"
                    f"<b>└─ 🎯 Цель: {text}</b>\n"
                    f"<b>└─ 📁 Путь: {category} → {sub}</b>\n"
                    f"<b>└─ 📦 Сессий: {total}</b>\n\n"
                    f"<b>└─ Прогресс: {progress_bar(done, total)}</b>\n"
                    f"<b>└─ Готово: {done}/{total}</b>",
                    parse_mode="html",
                )
            except Exception:
                pass

        counters = await send_cycle(text, method, category, sub, on_progress=on_progress)
        u = db.get_user(uid)
        db.update_user(uid, attacks=u["attacks"] + 1)
        db.set_cooldown(uid, 1200)
        db.add_worker_record(text, method, category, sub, uid)

        result = (
            "<b>✅ Атака завершена</b>\n"
            "──────────────\n"
            f"<b>└─ 🎯 Цель: {text}</b>\n"
            f"<b>└─ 📁 Путь: {category} → {sub}</b>\n"
            f"<b>└─ 📦 Сессий: {counters['total']}</b>\n\n"
            f"<b>└─ 📊 Успешно: {counters['success']}</b>\n"
            f"<b>└─ ❌ Ошибок: {counters['failed']}</b>\n"
            f"<b>└─ 📈 Всего: {counters['total_attempts']}</b>\n\n"
            "<b>└─ Причина ошибок — в логах</b>"
        )
        buttons = [
            [Button.inline("📡 Поставить на мониторинг", b"monitor_add")],
            [Button.inline("◀️  Назад", b"menu:attack")],
        ]
        await msg.edit(result, buttons=buttons, parse_mode="html")

        plain_lines = []
        for ln in counters["lines"]:
            status = ln["status"]
            reason = ln["reason"]
            if status == "ok":
                mark = "✅ доставлено"
            elif status == "skip":
                mark = f"⚠️ пропуск: {reason}"
            elif status == "flood":
                mark = f"⏳ флуд: {reason}"
            elif status == "dead":
                mark = f"💀 мёртвая: {reason}"
            else:
                mark = f"❌ ошибка: {reason}"
            plain_lines.append(
                f"[{status:<4}] {ln['session']} ({ln['time']}) — {mark} | ok={ln['ok']} fail={ln['fail']}"
            )

        plain = (
            f"target: {counters['target']}\n"
            f"reason: {counters['reason']}\n"
            f"total sessions: {counters['total']}\n"
            f"success: {counters['success']}  failed: {counters['failed']}  total: {counters['total_attempts']}\n"
            f"ok: {counters['ok']}  dead: {counters['dead']}  flood: {counters['flood']}  err: {counters['err']}  skip: {counters['skip']}\n"
            "------------------------------------------------------------\n"
            + "\n".join(plain_lines)
        )
        path = BASE_DIR / "attack_log.html"
        path.write_text(plain, encoding="utf-8")
        await bot.send_file(
            event.chat_id,
            str(path),
            caption="<b>📄 Лог атаки</b>",
            parse_mode="html",
        )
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
            f"<b>👤 ID: {target}</b>\n\n<b>└─ Выбери срок подписки:</b>",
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
        if len(parts) != 2 or not parts[1].isdigit():
            await event.reply("<b>⚠️ Формат: КОД ДНЕЙ</b>", parse_mode="html")
            return
        db.create_promo(parts[0].upper(), int(parts[1]))
        await event.reply(
            f"<b>🎟 Промокод создан</b>\n\n"
            f"<b>└─ 🔑 Код: {parts[0].upper()}</b>\n"
            f"<b>└─ 📅 Дней: {parts[1]}</b>",
            parse_mode="html",
        )
        state.pop(uid, None)
        return

    if action == "admin_channel_add":
        db.add_channel(text)
        await event.reply(
            "<b>✅ Канал добавлен</b>\n\n"
            "<b>Формат:</b> <code>-100xxxxxxxxxx|https://t.me/+xxxx</code>",
            parse_mode="html",
        )
        state.pop(uid, None)
        return

    if action == "admin_op_btn_text":
        db.set_setting("op_button_text", text)
        await event.reply(f"<b>✅ Текст кнопки ОП: {text}</b>", parse_mode="html")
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
        f"<b>└─ 👤 ID: {target}</b>\n"
        f"<b>└─ 📅 Срок: {label}</b>",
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
        f"<b>└─ 🎯 Цель: {att['target']}</b>\n"
        f"<b>└─ 📁 Путь: {att['category']} → {att['sub']}</b>\n"
        "<b>└─ Проверка каждые 10 минут</b>",
        [
            [Button.inline("🗑 Убрать мониторинг", f"monitor_del:{att['target']}".encode()[:64])],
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
        f"<b>🗑 Мониторинг убран</b>\n\n<b>└─ 🎯 Цель: {target}</b>",
        [[Button.inline("◀️  Назад", b"menu:attack")]],
    )


@bot.on(events.CallbackQuery(data=b"menu:promo"))
async def cb_promo(event):
    state[event.sender_id] = {"await": "promo"}
    await safe_edit(
        event,
        "<b>🎟 Активация промокода</b>\n\n"
        "<b>└─ Отправь код в чат:</b>",
        [[Button.inline("◀️  Назад", b"menu:main")]],
    )


@bot.on(events.CallbackQuery(data=b"menu:ref"))
async def cb_ref(event):
    uid = event.sender_id
    me = await bot.get_me()
    link = f"https://t.me/{me.username}?start=ref_{uid}"
    u = db.get_user(uid)
    text = (
        "<b>👥 Реферальная система</b>\n"
        "──────────────\n"
        f"<b>└─ 👥 Приглашено: {u['referrals']}</b>\n"
        "<b>└─ 🎁 За каждые 7 рефералов: +1 день</b>\n\n"
        f"<b>🔗 {link}</b>"
    )
    await safe_edit(event, text, [[Button.inline("◀️  Назад", b"menu:main")]])


@bot.on(events.CallbackQuery(data=b"menu:buy"))
async def cb_buy(event):
    lines = ["<b>🛒 Покупка подписки</b>", "──────────────", ""]
    for label, stars, usd, _ in BUY_TIERS:
        lines.append(f"<b>└─ {label} — ⭐️ {stars} / {usd}</b>")
    lines.append("")
    lines.append(f"<b>Оплата в 💵 USDT через xrocket, stars/gram/₽ через {PAYMENT_CONTACT}</b>")
    text = "\n".join(lines)
    await safe_edit(event, text, kb.buy_menu())


@bot.on(events.CallbackQuery(pattern=r"^buy:"))
async def cb_buy_tier(event):
    idx = int(event.data.decode().split(":", 1)[1])
    label, stars, usd, link = BUY_TIERS[idx]
    text = (
        f"<b>🧾 Счёт для покупки на {label}</b>\n\n"
        f"<b>💵 К оплате: {usd}</b>\n\n"
        f"<b>🔗 {link}</b>"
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
    banners = len(settings.get("banners", []))
    channels = len(settings.get("channels", []))
    monitors = len(settings.get("monitors", {}))
    workers = len(settings.get("workers", []))
    op_on = "вкл" if settings.get("op_enabled", True) else "выкл"
    text = (
        "<b>👑 Админ-панель</b>\n"
        "──────────────\n"
        f"<b>└─ 👥 Юзеров: {total} (акт. подписок: {active}, в бане: {banned})</b>\n"
        f"<b>└─ 🗂 Сессий: {sessions}</b>\n"
        f"<b>└─ 📋 Задачи: {workers}</b>\n"
        f"<b>└─ 📡 Мониторингов: {monitors}</b>\n"
        f"<b>└─ 🖼 Баннеров: {banners}/7 | Каналов: {channels} | ОП: {op_on}</b>"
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
        "<b>└─ Введи ID пользователя:</b>",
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
        "<b>└─ Введи ID пользователя:</b>",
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
        "<b>└─ Введи ID пользователя:</b>",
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
        "<b>└─ Введи в формате: КОД ДНЕЙ</b>",
        [[Button.inline("◀️  Назад", b"admin:main")]],
    )


@bot.on(events.CallbackQuery(data=b"admin:users"))
async def cb_users(event):
    if not admin_only(event):
        return
    users = db.all_users()
    if not users:
        text = "<b>👥 Юзеры</b>\n\n<b>└─ Пусто.</b>"
    else:
        lines = []
        for uid_s in list(users.keys())[:50]:
            uid = int(uid_s)
            u = db.get_user(uid)
            uname = f" (@{u['username']})" if u.get("username") else ""
            adm = " 👑" if u.get("is_admin") else ""
            sub = fmt_sub(uid)
            reg = fmt_reg(uid)
            lines.append(f"<b>└─ {uid_s}{uname}{adm} — {sub} | рег. {reg}</b>")
        text = "<b>👥 Юзеры</b>\n\n" + "\n".join(lines)
    if len(text) > 3500:
        text = text[:3500] + "\n<b>└─ ...обрезано</b>"
    await safe_edit(event, text, [[Button.inline("◀️  Назад", b"admin:main")]])


@bot.on(events.CallbackQuery(data=b"admin:sessions"))
async def cb_sessions(event):
    if not admin_only(event):
        return
    ss = list_sessions()
    if not ss:
        text = "<b>📦 Сессии</b>\n\n<b>└─ Пусто.</b>"
    else:
        lines = [f"<b>└─ {s.stem}</b>" for s in ss]
        text = f"<b>📦 Сессии ({len(ss)})</b>\n\n" + "\n".join(lines)
    if len(text) > 3500:
        text = text[:3500] + "\n<b>└─ ...обрезано</b>"
    await safe_edit(event, text, [[Button.inline("◀️  Назад", b"admin:main")]])


@bot.on(events.CallbackQuery(data=b"admin:check_sessions"))
async def cb_check_sessions(event):
    if not admin_only(event):
        return
    await safe_edit(event, "<b>⏳ Проверка сессий...</b>", [[Button.inline("◀️  Назад", b"admin:main")]])
    invalid, summary = await check_all_sessions_valid()
    last_invalid[event.sender_id] = [p.name for p in invalid]
    text = "<b>✅ Проверка сессий</b>\n\n" + "\n".join(f"<b>{s}</b>" for s in summary)
    if len(text) > 3500:
        text = text[:3500] + "\n<b>└─ ...обрезано</b>"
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
    text = "<b>🚫 Проверка СБ</b>\n\n" + "\n".join(f"<b>{s}</b>" for s in summary)
    if len(text) > 3500:
        text = text[:3500] + "\n<b>└─ ...обрезано</b>"
    await safe_edit(event, text, [[Button.inline("◀️  Назад", b"admin:main")]])


@bot.on(events.CallbackQuery(data=b"admin:logs"))
async def cb_logs(event):
    if not admin_only(event):
        return
    if not LOG_FILE.exists():
        await safe_edit(
            event,
            "<b>📄 Логи</b>\n\n<b>└─ Пусто.</b>",
            [[Button.inline("◀️  Назад", b"admin:main")]],
        )
        return
    content = LOG_FILE.read_text(encoding="utf-8", errors="ignore")
    if len(content) <= 3500:
        await safe_edit(
            event,
            f"<b>📄 Логи</b>\n<pre>{content}</pre>",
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
        "<b>└─ Отправь фото в чат — сохраню как баннер.</b>",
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
        "<b>└─ Отправь стикер в чат — сохраню его.</b>",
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
            count = db.add_banner(str(path))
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
    lines = [f"<b>└─ {ch}</b>" for ch in channels] or ["<b>└─ Пусто.</b>"]
    text = "<b>📢 Каналы (ОП)</b>\n\n" + "\n".join(lines)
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
        "<b>└─ Отправь новый текст (например: 📢 Подписаться):</b>",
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
    lines = []
    for ch in channels:
        ok = await bot_is_admin_in(ch)
        lines.append(f"<b>└─ {ch} — {'✅ админ' if ok else '❌ не админ'}</b>")
    await safe_edit(
        event,
        "<b>🔍 Права бота в каналах</b>\n\n" + "\n".join(lines),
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
        "<b>└─ Формат: <code>-100xxxxxxxxxx|https://t.me/+xxxx</code></b>",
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
        text = "<b>📡 Мониторинги</b>\n\n<b>└─ Пусто.</b>"
        buttons = [[Button.inline("◀️  Назад", b"admin:main")]]
    else:
        lines = []
        buttons = []
        for i, (target, m) in enumerate(monitors.items()):
            lines.append(
                f"<b>└─ {target} — {'✅ жив' if m.get('alive') else '❌ мёртв'} | by <code>{m.get('by')}</code></b>"
            )
            buttons.append([Button.inline(f"🗑 Убрать {target[:20]}", f"monitor_del:{target}".encode()[:64])])
        text = f"<b>📡 Мониторинги ({len(monitors)})</b>\n\n" + "\n".join(lines)
        buttons.append([Button.inline("◀️  Назад", b"admin:main")])
    if len(text) > 3500:
        text = text[:3500] + "\n<b>└─ ...обрезано</b>"
    await safe_edit(event, text, buttons)


@bot.on(events.CallbackQuery(data=b"admin:workers"))
async def cb_workers(event):
    if not admin_only(event):
        return
    workers = db.get_settings().get("workers", [])
    if not workers:
        text = "<b>📋 Воркеры</b>\n\n<b>└─ Пусто.</b>"
    else:
        lines = []
        for w in workers[-30:]:
            lines.append(
                f"<b>└─ 🎯 {w['target']} — {fmt_time(w['time'])} | by <code>{w['by']}</code></b>"
            )
        text = f"<b>📋 Воркеры (последние {len(lines)})</b>\n\n" + "\n".join(lines)
    if len(text) > 3500:
        text = text[:3500] + "\n<b>└─ ...обрезано</b>"
    await safe_edit(event, text, [[Button.inline("◀️  Назад", b"admin:main")]])


async def check_target_alive(target: str, method: str) -> bool:
    try:
        username, msg_id = parse_target(target)
        if not username:
            return True
        entity = await resolve_username(username)
        if not entity:
            return True
        if msg_id:
            msgs = await bot.get_messages(entity, ids=msg_id)
            return bool(msgs)
        return True
    except Exception:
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


if __name__ == "__main__":
    print("Бот запущен")
    loop = asyncio.get_event_loop()
    loop.create_task(monitor_loop())
    bot.run_until_disconnected()