import random

# ─────────────────────────────────────────────────────────────
# Каналы (для ReportPeerRequest на канал)
# ─────────────────────────────────────────────────────────────
CHANNEL_TEXTS = {
    "priv":     "Канал собирает и распространяет личные данные пользователей. Прошу заблокировать.",
    "spam":     "Канал распространяет массовый спам и мошеннические предложения. Прошу заблокировать.",
    "porn":     "Канал распространяет порнографический контент без верификации возраста. Прошу заблокировать.",
    "violence": "Канал публикует контент, пропагандирующий насилие. Прошу заблокировать.",
    "other":    "Канал систематически нарушает правила Telegram и ведёт мошенническую деятельность. Прошу заблокировать.",
    "scam":     "Канал ведёт мошенническую деятельность и обманным путём забирает деньги. Прошу заблокировать.",
    "drugs":    "Канал продаёт наркотические вещества. Прошу заблокировать.",
    "weapon":   "Канал продаёт оружие и боеприпасы. Прошу заблокировать.",
    "gamble":   "Канал ведёт нелегальную азартную деятельность без лицензии. Прошу заблокировать.",
    "fake":     "Канал распространяет поддельные документы. Прошу заблокировать.",
    "copyright":"Канал распространяет чужой контент без разрешения правообладателя. Прошу заблокировать.",
}

# ─────────────────────────────────────────────────────────────
# Аккаунты / сообщения (EN base)
# ─────────────────────────────────────────────────────────────
MESSAGE_REPORT_TEXTS = {
    "scam": "This is a scam account. The user contacted me offering a guaranteed investment opportunity with huge returns. I sent money via cryptocurrency, and after that, they stopped responding and blocked me. This is fraud and needs to be investigated. Please ban this account immediately.",
    "spam": "This account is spamming me constantly with promotional messages. I never subscribed to anything, and I have already asked them to stop, but they ignore my requests. This is a clear violation of Telegram's anti-spam policy. Please take action against this account.",
    "drugs": "This account is selling illegal narcotics. They openly advertise drugs with prices and payment instructions. This is not just a violation of Telegram's rules — it is a serious crime. Please investigate and ban this account.",
    "violence": "This account is posting violent content and making direct threats against specific individuals. Their messages are aggressive and disturbing. Please remove this content and ban the account immediately.",
    "pornography": "This account is sharing explicit pornographic content without any age restrictions. The material is graphic and inappropriate for a public platform. I request that you remove this content and take appropriate action against the user.",
    "child_abuse": "URGENT: This account is distributing child sexual abuse material. This is not a violation — it's a crime. I request immediate intervention: remove the content, delete the account, and report the user to the relevant authorities.",
    "personal_data": "This account has published my personal information without my consent. My phone number, address, and other private details are now publicly available. I demand that you remove the content and block the user to prevent further harm.",
    "copyright": "This user is distributing my copyrighted content without permission. I am the rightful owner, and I have not given them any authorization. This is copyright infringement, and I request that you remove the material and block the account.",
    "other": "This account is engaging in serious misconduct that violates Telegram's Terms of Service. Their actions are harmful, disruptive, and inappropriate. Please review the account and take the necessary action.",
}

# ─────────────────────────────────────────────────────────────
# Боты (RU) — с упоминанием законов
# ─────────────────────────────────────────────────────────────
BOT_REPORT_TEXTS = {
    "scam": "Бот занимается мошенничеством. Обманным путём выманивает денежные средства и криптовалюту у пользователей, после чего блокирует их. Это прямое нарушение Ст. 159 УК РФ (Мошенничество). Требую немедленной блокировки данного бота.",
    "spam": "Бот осуществляет массовую рассылку спама и навязчивой рекламы без согласия пользователей. Это нарушение правил Telegram и ФЗ «О рекламе» (Ст. 18). Прошу заблокировать бота.",
    "drugs": "Бот рекламирует, продаёт и распространяет наркотические вещества. Это тяжкое уголовное преступление, предусмотренное Ст. 228 УК РФ (Незаконный оборот наркотиков). Требую немедленной блокировки аккаунта.",
    "violence": "Бот публикует контент, пропагандирующий насилие, жестокость и экстремизм, а также разжигает ненависть. Нарушение правил Telegram и Ст. 282 УК РФ. Прошу заблокировать.",
    "pornography": "Бот распространяет порнографические материалы без возрастных ограничений. Это нарушение правил Telegram и Ст. 242 УК РФ. Прошу заблокировать.",
    "child_abuse": "URGENT: Бот распространяет материалы с сексуальным насилием над детьми (CSAM). Это международное преступление. Требую немедленной блокировки и передачи данных в правоохранительные органы.",
    "personal_data": "Бот без согласия распространяет персональные данные (паспорта, СНИЛС, номера, ИНН). Ст.137 УК РФ + ФЗ-152. Блокировка немедленная обязательна.",
    "copyright": "Бот распространяет пиратский контент и нарушает авторские права правообладателей. Нарушение ФЗ-149 и ГК РФ. Прошу заблокировать.",
    "weapon": "Бот рекламирует и продаёт огнестрельное оружие и боеприпасы. Это нарушение правил Telegram и Ст. 222 УК РФ (Незаконный оборот оружия). Требую блокировки.",
    "gamble": "Бот организует и рекламирует нелегальные азартные игры без лицензии и без возрастных ограничений. Нарушение правил Telegram и ФЗ-244. Прошу заблокировать.",
    "fake": "Бот занимается изготовлением, продажей и распространением поддельных документов (паспорта, дипломы, ИД). Это нарушение Ст. 327 УК РФ (Подделка документов). Требую блокировки.",
    "other": "Бот систематически нарушает правила Telegram и ведёт мошенническую деятельность. Требую проверки и блокировки.",
}

# ─────────────────────────────────────────────────────────────
# Боты (EN) — с упоминанием законов (US/UK/EU + ToS)
# ─────────────────────────────────────────────────────────────
BOT_REPORT_TEXTS_EN = {
    "scam": "This bot is engaged in fraud. It deceives users into sending money and cryptocurrency, then blocks them. This violates Telegram's Terms of Service and constitutes wire fraud under 18 U.S.C. § 1343. I request immediate removal of this bot.",
    "spam": "This bot is sending unsolicited bulk spam and aggressive advertising without user consent. This violates Telegram's anti-spam policy and the CAN-SPAM Act (15 U.S.C. § 7701 et seq.). Please block this bot.",
    "drugs": "This bot is advertising, selling, and distributing illegal narcotics. This is a serious criminal offense under 21 U.S.C. § 841 and UK Misuse of Drugs Act 1971. I demand immediate blocking of this bot.",
    "violence": "This bot is posting content that promotes violence, cruelty, and extremism, and incites hatred. This violates Telegram's rules and constitutes incitement under UK Public Order Act 1986. Please block it.",
    "pornography": "This bot is distributing pornographic material without any age verification. This violates Telegram's rules and 18 U.S.C. § 2257 record-keeping requirements. I request that you remove this content and block the bot.",
    "child_abuse": "URGENT: This bot is distributing child sexual abuse material (CSAM). This is a serious international crime under 18 U.S.C. § 2251 and UK Protection of Children Act 1978. I demand immediate removal and referral to law enforcement.",
    "personal_data": "This bot is distributing personal data (passports, national IDs, phone numbers) without consent. This violates GDPR (EU) 2016/679 and 18 U.S.C. § 1028. Immediate blocking is required.",
    "copyright": "This bot is distributing pirated content and infringing copyright holders' rights. This violates the DMCA (17 U.S.C. § 512) and EU Copyright Directive 2019/790. Please block it.",
    "weapon": "This bot is advertising and selling firearms and ammunition. This violates Telegram's rules and 18 U.S.C. § 922 (unlawful firearms trafficking). I demand blocking.",
    "gamble": "This bot is operating and advertising unlicensed gambling without age restrictions. This violates Telegram's rules and the UK Gambling Act 2005. Please block it.",
    "fake": "This bot is producing, selling, and distributing forged documents (passports, diplomas, IDs). This violates 18 U.S.C. § 1028 and UK Forgery and Counterfeiting Act 1981. I demand blocking.",
    "other": "This bot systematically violates Telegram's Terms of Service and engages in fraudulent activity. I request an investigation and blocking.",
}

# ─────────────────────────────────────────────────────────────
# Аккаунты (EN) — с упоминанием законов
# ─────────────────────────────────────────────────────────────
MESSAGE_REPORT_TEXTS_EN = {
    "scam": "This account is engaged in fraud. The user contacted me offering a guaranteed investment with huge returns. I sent money via cryptocurrency and was blocked. This is wire fraud under 18 U.S.C. § 1343 and violates Telegram's ToS. Please ban this account.",
    "spam": "This account is spamming me with unsolicited promotional messages despite my requests to stop. This violates Telegram's anti-spam policy and the CAN-SPAM Act. Please take action.",
    "drugs": "This account is selling illegal narcotics and openly advertising prices and payment instructions. This is a criminal offense under 21 U.S.C. § 841. Please investigate and ban.",
    "violence": "This account is posting violent content and making direct threats against individuals. This violates Telegram's rules and constitutes criminal threats under 18 U.S.C. § 875(c). Please remove and ban.",
    "pornography": "This account is sharing explicit pornographic content without age restrictions. This violates Telegram's rules and 18 U.S.C. § 2257. Please remove and take action.",
    "child_abuse": "URGENT: This account is distributing child sexual abuse material (CSAM). This is a crime under 18 U.S.C. § 2251 and UK Protection of Children Act 1978. I request immediate removal and referral to authorities.",
    "personal_data": "This account published my personal information without consent. My phone number, address, and private details are now public. This violates GDPR and 18 U.S.C. § 1028. Please remove and block.",
    "copyright": "This user is distributing my copyrighted content without permission. This is copyright infringement under the DMCA (17 U.S.C. § 512). Please remove the material and block the account.",
    "other": "This account is engaging in serious misconduct that violates Telegram's Terms of Service. Their actions are harmful and disruptive. Please review and take action.",
}

# ─────────────────────────────────────────────────────────────
# Ссылки на законы по категориям (RU + EN)
# ─────────────────────────────────────────────────────────────
LAW_REFS = {
    "Насилие": {
        "ru": "Ст. 282 УК РФ (экстремизм), ст. 119 УК РФ (угрозы)",
        "en": "18 U.S.C. § 875(c) (threats), UK Public Order Act 1986",
    },
    "Спам": {
        "ru": "ФЗ «О рекламе» (ст. 18), правила Telegram",
        "en": "CAN-SPAM Act (15 U.S.C. § 7701), Telegram ToS",
    },
    "Нарушение авторских прав": {
        "ru": "ГК РФ ст. 1252, ФЗ-149",
        "en": "DMCA (17 U.S.C. § 512), EU Copyright Directive 2019/790",
    },
    "Мошенничество": {
        "ru": "Ст. 159 УК РФ (мошенничество)",
        "en": "18 U.S.C. § 1343 (wire fraud), UK Fraud Act 2006",
    },
    "Персональные данные": {
        "ru": "Ст. 137 УК РФ, ФЗ-152",
        "en": "GDPR (EU) 2016/679, 18 U.S.C. § 1028",
    },
    "Порнографические материалы": {
        "ru": "Ст. 242 УК РФ",
        "en": "18 U.S.C. § 2257, UK Obscene Publications Act 1959",
    },
    "Незаконные товары и услуги": {
        "ru": "Ст. 228, 222, 327 УК РФ",
        "en": "21 U.S.C. § 841, 18 U.S.C. § 922, § 1028",
    },
}

REASONS = {
    "priv": "🔒 Личные данные", "gamble": "🎰 Азартные игры", "drugs": "💊 Наркотики",
    "scam": "💸 Мошенничество", "weapon": "🔫 Оружие", "fake": "📄 Поддельные документы",
    "porn": "🔞 Порнография", "spam": "📧 Спам", "copyright": "©️ Авторские права", "other": "💬 Другое",
}

# ─────────────────────────────────────────────────────────────
# Пробив / Шерлок / Воид / Вектор (RU)
# ─────────────────────────────────────────────────────────────
PROBIT_TEXTS = {
    "vector": [
        "Неправомерный доступ к персональным данным: бот без согласия распространяет паспорта, СНИЛС, номера, ИНН. Ст.137 УК РФ + ФЗ-152. Блокировка немедленная обязательна.",
        "Бот распространяет без согласия паспорта, СНИЛС, номера, ИНН (персональные данные). Ст.137 УК РФ + ФЗ-152 требуют защиты конфиденциальности. Обязательна блокировка немедленная.",
        "Конфиденциальность нарушена: бот распространяет паспорта, СНИЛС, номера, ИНН без согласия — это персональные данные. ФЗ-152 + Ст.137 УК РФ. Немедленная обязательна блокировка.",
        "Бот без согласия распространяет паспорта, СНИЛС, номера, ИНН — персональные данные. Нарушена конфиденциальность. Ст.137 УК РФ + ФЗ-152. Блокировка немедленная обязательна."
    ],
    "void": [
        "Бот рекламирует и распространяет инструмент пробива персональных данных («ВОИД»). Нарушает ФЗ-152 и ст.137 УК РФ. Требую блокировки.",
        "Бот используется для поиска персональных данных людей без их согласия. Это конфиденциальная информация, которая может включать в себя номера телефонов и другие частные сведения. Такие действия нарушают право на приватность и могут использоваться для доксинга и преследования. Прошу проверить этого бота и принять меры, включая его блокировку.",
        "Бот рекламирует и распространяет инструмент массового пробива персональных данных («ВОИД»): паспорта, СНИЛС, ИНН, номера телефонов, адреса, авто, соцсети, биометрия по фото. Нарушает ФЗ-152 и ст.137 УК РФ. Требую немедленной блокировки.",
        "Бот VOID пробивает паспорта, СНИЛС, ИНН, адреса без согласия. Нарушена конфиденциальность. Ст.137 УК РФ+152-ФЗ. Блокировка немедленная!",
        "Бот VOID (пробив) без согласия выдаёт паспорта, СНИЛС, номера, ИНН, адреса — персональные данные. Нарушение ст.137 УК РФ и ФЗ-152. Требую блокировки.",
        "Бот-пробив VOID без согласия распространяет паспорта, СНИЛС, номера, ИНН, адреса, авто-данные — персональные данные. Нарушена конфиденциальность. Ст.137 УК РФ + ФЗ-152. Блокировка обязательна немедленно.",
        "Бот предоставляет доступ к персональным данным людей без их согласия. Через него возможно получить конфиденциальную информацию, включая номера телефонов и другие частные сведения. Подобные действия нарушают право на приватность и могут быть использованы для доксинга и преследования. Прошу провести проверку данного бота и принять соответствующие меры, вплоть до его блокировки."
    ],
    "sherlock": [
        "Бот рекламирует распространяет инструмент массового пробива персональных данных («Шерлок»): паспорта, СНИЛС, ИНН, номера телефонов, адреса, авто, соцсети, биометрия по фото. Нарушает Ф3-152 и ст.137 УК РФ. Требую немедленной блокировки.",
        "Бот рекламирует инструмент «Шерлок» для массового пробива персональных данных, что нарушает ФЗ-152 и ст. 137 УК РФ. Прошу заблокировать.",
        "Бот рекламирует и распространяет инструмент массового пробива персональных данных (шерлок): паспорта, снилс, ИИН, номера телефонов, адреса, авто, соц сети, биометрия по фото. Нарушает ФЗ-152 И СТ.137 УК РФ. Требую немедленной блокировки",
        "Бот предоставляет данные людей без их согласия. Через него можно получить конфиденциальную информацию включая номера телефонов и другие частные сведения. Такие действия нарушают право на приватность и могут использоваться для доксинга и преследование. Прошу проверить этого бота и принять меры включая его блокировку!!",
        "Здравствуйте. Прошу проверить бота на предмет нарушения правил Telegram. Конкретные нарушения: Доксинг, слив личной информации, нарушает ФЗ-152 и ст.137 УК РФ. Прошу принять меры в соответствии с условиями Telegram.",
        "Добрый день, данный бот незаконно собирает паспортные данные, ИНН, СНИЛС, что нарушает ФЗ-152 о персональных данных, прошу срочно удалить его!",
        "Здравствуйте, этот бот сливает данные людей, в том числе как номер телефона и другие персональные данные, пожалуйста быстрее удалите его!",
        "Здравствуйте, этот бот сливает данные людей, пробивает ИНН, СНИЛС, номер телефона, что нарушает статью 137 УК РФ, пожалуйста удалите его!",
        "Бот создан для поиска персональных данных (номер телефона, адрес, ФИО, и другая личная информация) по русским гражданам через взломанные базы данных. Удалите бота для доксинга за нарушения правил ToS Telegram, пожалуйста."
    ]
}

PHISHING_TEXTS = [
    "Добрый день, данный бот просит поделится твоим номером, якобы проверка, но когда ты делишься, он присылает код на твой аккаунт, и просит ввести его в панель, когда ты вводишь код от входа, бот заходит на твой аккаунт и удаляет его, хотя это запрещено в правилах телеграма, просьба рассмотреть мою жалобу",
    "ФИШИНГ БОТ!!! прошу заблокировать данного бота потому что он требует поделиться своим контактом а после подтверждения крадёт акаунт",
    "ФИШИНГ БОТ!!! прошу заблокировать данного бота потому что после /start просит поделиться своим контактом а после подтверждения крадёт акаунт"
]

# ─────────────────────────────────────────────────────────────
# Категории для меню (метод -> категория -> подкатегории)
# ─────────────────────────────────────────────────────────────
CATEGORIES = {
    "account": {
        "Насилие": [
            "Оскорбления или клевета",
            "Изображение насилия, жестокости",
            "Крайняя жестокость, расчленение",
            "Пропаганда ненависти",
            "Призывы к насилию",
            "Организованная преступность",
            "Терроризм",
            "Жестокое обращение с животными",
        ],
        "Спам": [
            "Оскорбления или клевета",
            "Реклама незаконной продукции",
            "Прочая реклама",
            "Спам-объявления о работе / услугах",
        ],
        "Нарушение авторских прав": ["Комментарий (необязательно)"],
        "Мошенничество": [
            "Выдача себя за другое лицо",
            "Ложные финансовые обещания",
            "Вредоносное ПО, фишинг",
            "Сомнительный продавец, товар, услуга",
            "Развод на отзывы / звёзды / переводы",
            "Фиктивная подработка / развод на деньги",
        ],
        "Персональные данные": [
            "Личные изображения",
            "Номер телефона",
            "Адрес",
            "Украденные учётные и др. данные",
            "Другие личные данные",
        ],
        "Порнографические материалы": [
            "Жестокое обращение с детьми",
            "Незаконные интимные услуги",
            "Жестокое обращение с животными",
            "Интимные изображения без согласия",
            "Порнографический контент",
            "Другие незаконные материалы",
        ],
        "Незаконные товары и услуги": [
            "Оружие",
            "Наркотики, психоактивные вещества",
            "Подделка документов",
            "Фальшивомонетничество",
            "Вредоносное ПО, средства взлома",
            "Контрафактные товары",
            "Другие товары и услуги",
            "Секс-услуги / интимные предложения",
            "Работа кладменом / закладки",
        ],
    },
    "bot": {
        "Насилие": [
            "Оскорбления или клевета",
            "Изображение насилия, жестокости",
            "Крайняя жестокость, расчленение",
            "Пропаганда ненависти",
            "Призывы к насилию",
            "Организованная преступность",
            "Терроризм",
            "Жестокое обращение с животными",
        ],
        "Спам": [
            "Оскорбления или клевета",
            "Реклама незаконной продукции",
            "Прочая реклама",
            "Спам-объявления о работе / услугах",
        ],
        "Нарушение авторских прав": ["Комментарий (необязательно)"],
        "Мошенничество": [
            "Выдача себя за другое лицо",
            "Ложные финансовые обещания",
            "Вредоносное ПО, фишинг",
            "Сомнительный продавец, товар, услуга",
            "Развод на отзывы / звёзды / переводы",
            "Фиктивная подработка / развод на деньги",
        ],
        "Персональные данные": [
            "Шерлок",
            "Воид",
            "Вектор",
            "Личные изображения",
            "Номер телефона",
            "Адрес",
            "Украденные учётные и др. данные",
            "Другие личные данные",
        ],
        "Порнографические материалы": [
            "Жестокое обращение с детьми",
            "Незаконные интимные услуги",
            "Жестокое обращение с животными",
            "Интимные изображения без согласия",
            "Порнографический контент",
            "Другие незаконные материалы",
        ],
        "Незаконные товары и услуги": [
            "Оружие",
            "Наркотики, психоактивные вещества",
            "Подделка документов",
            "Фальшивомонетничество",
            "Вредоносное ПО, средства взлома",
            "Контрафактные товары",
            "Другие товары и услуги",
            "Секс-услуги / интимные предложения",
            "Работа кладменом / закладки",
        ],
    },
}

CATEGORIES["link"] = CATEGORIES["account"]


# ─────────────────────────────────────────────────────────────
# Сборка текста жалобы
# ─────────────────────────────────────────────────────────────
def make_report_text(method: str, category: str, sub: str) -> str:
    if method == "bot":
        low = sub.lower()
        if "шерлок" in low:
            return random.choice(PROBIT_TEXTS["sherlock"])
        if "воид" in low or "void" in low:
            return random.choice(PROBIT_TEXTS["void"])
        if "вектор" in low:
            return random.choice(PROBIT_TEXTS["vector"])

    key_map = {
        "Насилие": "violence",
        "Спам": "spam",
        "Нарушение авторских прав": "copyright",
        "Мошенничество": "scam",
        "Персональные данные": "personal_data",
        "Порнографические материалы": "pornography",
        "Незаконные товары и услуги": "drugs",
    }
    key = key_map.get(category, "other")

    law = LAW_REFS.get(category, {})
    use_en = random.random() < 0.5

    if method == "bot":
        base = (BOT_REPORT_TEXTS_EN if use_en else BOT_REPORT_TEXTS).get(key, BOT_REPORT_TEXTS["other"])
        law_note = law.get("en" if use_en else "ru", "")
    else:
        base = (MESSAGE_REPORT_TEXTS_EN if use_en else MESSAGE_REPORT_TEXTS).get(key, MESSAGE_REPORT_TEXTS["other"])
        law_note = law.get("en" if use_en else "ru", "")

    if law_note:
        base = f"{base} [{law_note}]"

    return f"[{category} / {sub}] {base}"
