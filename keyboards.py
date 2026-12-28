# ============================================================
# keyboards.py — кнопки бота (Telethon, без HTML в кнопках)
# ============================================================
from telethon.tl.custom import Button
from texts import CATEGORIES
from config import BUY_TIERS


CAT_EMOJI = {
    "Насилие": "⚠️",
    "Спам": "📢",
    "Нарушение авторских прав": "©️",
    "Мошенничество": "🎣",
    "Персональные данные": "🗂",
    "Порнографические материалы": "🔞",
    "Незаконные товары и услуги": "💊",
}

SUB_EMOJI = {
    "Оскорбления": "🤬",
    "Изображение насилия": "🩸",
    "Крайняя": "☠️",
    "Пропаганда": "📣",
    "Призывы": "🗣",
    "Организованная": "🕶",
    "Терроризм": "💣",
    "Животными": "🐾",
    "Реклама": "📺",
    "Прочая": "📰",
    "Комментарий": "📝",
    "Выдача": "🎭",
    "Ложные": "📉",
    "Вредоносное": "🦠",
    "Сомнительный": "❓",
    "Развод": "🪤",
    "Фиктивная": "💸",
    "Личные": "🖼",
    "Номер": "📞",
    "Адрес": "🏠",
    "Украденные": "🔓",
    "Другие": "📌",
    "детьми": "🚫",
    "интимные": "🔒",
    "Порнографический": "🔞",
    "Оружие": "🔫",
    "Наркотики": "💊",
    "Подделка": "📄",
    "Фальшивомонетничество": "💵",
    "Контрафактные": "🛍",
    "Секс-услуги": "🔞",
    "кладменом": "📦",
}


def sub_emoji(sub: str) -> str:
    for k, v in SUB_EMOJI.items():
        if k.lower() in sub.lower():
            return v
    return "•"


def cat_emoji(cat: str) -> str:
    return CAT_EMOJI.get(cat, "📁")


def main_menu(is_admin: bool):
    rows = [
        [Button.inline("🚀  Запуск атаки", b"menu:attack"),
         Button.inline("👤  Профиль", b"menu:profile")],
        [Button.inline("ℹ️  Информация", b"menu:info"),
         Button.inline("👥  Рефералка", b"menu:ref")],
        [Button.inline("🎟  Промокод", b"menu:promo"),
         Button.inline("🛒  Покупка", b"menu:buy")],
    ]
    if is_admin:
        rows.append([Button.inline("⚙️  Админ-панель", b"admin:main")])
    return rows


def methods_menu():
    return [
        [Button.inline("🤖  Бот", b"m:bot"),
         Button.inline("👤  Аккаунт", b"m:account")],
        [Button.inline("🔗  Линк", b"m:link"),
         Button.inline("📺  Канал", b"m:channel")],
        [Button.inline("◀️  Назад", b"menu:main")],
    ]


def categories_menu(method: str):
    cats = list(CATEGORIES.get(method, {}).keys())
    rows = []
    for i, cat in enumerate(cats):
        rows.append([Button.inline(f"{cat_emoji(cat)}  {cat}", f"cat:{method}:{i}".encode())])
    rows.append([Button.inline("◀️  Назад", b"menu:attack")])
    return rows


def subcategories_menu(method: str, cat_idx: int):
    cats = list(CATEGORIES.get(method, {}).keys())
    if cat_idx >= len(cats):
        return [[Button.inline("◀️  Назад", f"m:{method}".encode())]]
    category = cats[cat_idx]
    subs = CATEGORIES[method][category]
    rows = []
    for i, sub in enumerate(subs):
        rows.append([Button.inline(f"{sub_emoji(sub)}  {sub}", f"sub:{method}:{cat_idx}:{i}".encode())])
    rows.append([Button.inline("◀️  Назад", f"m:{method}".encode())])
    return rows


def buy_menu():
    rows = []
    for i, (label, stars, usd, link) in enumerate(BUY_TIERS):
        rows.append([Button.inline(f"💎  {label}  —  ⭐️ {stars}  /  ${usd}", f"buy:{i}".encode())])
    rows.append([Button.inline("◀️  Назад", b"menu:main")])
    return rows


def admin_menu():
    return [
        [Button.inline("👥  Юзеры", b"admin:users"),
         Button.inline("📦  Сессии", b"admin:sessions")],
        [Button.inline("✅  Проверить сессии", b"admin:check_sessions"),
         Button.inline("🚫  Проверить СБ", b"admin:check_spam")],
        [Button.inline("➕  Выдать подписку", b"admin:give_sub"),
         Button.inline("➖  Забрать подписку", b"admin:revoke_sub")],
        [Button.inline("👑  Выдать Админа", b"admin:make_admin"),
         Button.inline("🎟  Промокод", b"admin:promo")],
        [Button.inline("🖼  Баннер меню", b"admin:banner"),
         Button.inline("🎨  Стикер приветствия", b"admin:sticker")],
        [Button.inline("📢  Каналы (ОП)", b"admin:channels"),
         Button.inline("📄  Логи", b"admin:logs")],
        [Button.inline("📡  Мониторинги", b"admin:monitors"),
         Button.inline("📢  Лог-канал", b"admin:log_channel")],
        [Button.inline("📢  Админ-лог", b"admin:admin_log_channel")],
        [Button.inline("🏠  Главное меню", b"menu:main")],
    ]


def give_days_menu(target_uid: int):
    opts = [
        ("1 день", 1),
        ("3 дня", 3),
        ("7 дней", 7),
        ("14 дней", 14),
        ("30 дней", 30),
        ("Навсегда", -1),
    ]
    rows = []
    for label, days in opts:
        rows.append([Button.inline(f"📅  {label}", f"givedays:{target_uid}:{days}".encode())])
    rows.append([Button.inline("◀️  Назад", b"admin:main")])
    return rows
