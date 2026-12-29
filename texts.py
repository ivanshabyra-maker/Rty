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
    "child_abuse": "Канал систематически распространяет файлы с детской порнографией (CSAM), включая видео и фото несовершеннолетних. Нарушает п. 3.1 правил Telegram (telegram.org/tos) и ст. 242.1 УК РФ. Требую немедленной блокировки канала.",
    "personal_data": "Канал систематически публикует персональные данные третьих лиц без их согласия: номера телефонов, адреса, паспортные данные, ФИО и фотографии. Действия квалифицируются как доксинг и нарушают правила Telegram (telegram.org/tos), а также законодательство о защите персональных данных. Требую немедленной блокировки канала и удаления всех материалов.",
}

# ─────────────────────────────────────────────────────────────
# Аккаунты / сообщения (EN base)
# ─────────────────────────────────────────────────────────────
MESSAGE_REPORT_TEXTS = {
    "scam": "This is a scam account. The user contacted me offering a guaranteed investment opportunity with huge returns. I sent money via cryptocurrency, and after that, they stopped responding and blocked me. This is fraud and needs to be investigated. Please ban this account immediately.",
    "spam": "This account is spamming me constantly with promotional messages. I never subscribed to anything, and I have already asked them to stop, but they ignore my requests. This is a clear violation of Telegram's anti-spam policy. Please take action against this account.",
    "drugs": "Пользователь является оператором наркоторговли. Публикует прайсы на Альфа-Кристалл, Меф, Героин, Лирику с ценами в USDT. Координирует сбыт. Нарушает правила Telegram (telegram.org/tos). Требую блокировки аккаунта",
    "violence": "This account is posting violent content and making direct threats against specific individuals. Their messages are aggressive and disturbing. Please remove this content and ban the account immediately.",
    "pornography": "This account is sharing explicit pornographic content without any age restrictions. The material is graphic and inappropriate for a public platform. I request that you remove this content and take appropriate action against the user.",
    "child_abuse": "URGENT: Этот человек систематически распространяет файлы с детской порнографией (CSAM), включая видео и фото несовершеннолетних. Нарушает п. 3.1 правил Telegram (telegram.org/tos) и ст. 242.1 УК РФ. Требую немедленной блокировки данного человека.",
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
    "drugs": "The user is a drug trafficking operator. Publishes price lists for Alpha-PVP, Mephedrone, Heroin, Lyrica with prices in USDT. Coordinates distribution. Violates Telegram rules (telegram.org/tos). I demand account blocking.",
    "violence": "This account is posting violent content and making direct threats against individuals. This violates Telegram's rules and constitutes criminal threats under 18 U.S.C. § 875(c). Please remove and ban.",
    "pornography": "This account is sharing explicit pornographic content without age restrictions. This violates Telegram's rules and 18 U.S.C. § 2257. Please remove and take action.",
    "child_abuse": "URGENT: This account is systematically distributing child sexual abuse material (CSAM), including videos and photos of minors. Violates Telegram rules (telegram.org/tos) and Art. 242.1 of the Criminal Code of the Russian Federation. I demand immediate blocking of this person.",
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
# Пробив (RU) — с названием бота и законами
# ─────────────────────────────────────────────────────────────
PROBIT_TEXTS = {
    "vector": [
        "Бот «Вектор» без согласия распространяет паспорта, СНИЛС, номера, ИНН — персональные данные. Нарушение Ст. 137 УК РФ и ФЗ-152. Требую немедленной блокировки.",
        "Бот «Вектор» предоставляет доступ к персональным данным граждан без их согласия: паспорта, СНИЛС, номера телефонов. Это нарушение ФЗ-152 и Ст. 137 УК РФ. Прошу заблокировать.",
        "Бот «Вектор» осуществляет пробив персональных данных (паспорта, СНИЛС, ИНН, адреса) без согласия. Нарушение конфиденциальности, Ст. 137 УК РФ + ФЗ-152. Блокировка обязательна.",
        "Бот «Вектор» незаконно собирает и распространяет паспортные данные, ИНН, СНИЛС. Это нарушение ФЗ-152 о персональных данных. Прошу срочно удалить бота.",
        "Бот «Вектор» — инструмент массового пробива персональных данных. Паспорта, СНИЛС, ИНН, номера, адреса. Нарушает ФЗ-152 и Ст. 137 УК РФ. Требую блокировки.",
        "Бот «Вектор» без согласия выдаёт паспорта, СНИЛС, номера, ИНН, адреса — персональные данные. Нарушение Ст. 137 УК РФ и ФЗ-152. Прошу заблокировать.",
        "Бот «Вектор» — пробив персональных данных граждан. Через него можно получить конфиденциальную информацию (номера телефонов, адреса). Это нарушает право на приватность и может использоваться для доксинга. Прошу проверить и заблокировать.",
        "Бот «Вектор» предоставляет персональные данные без авторизации и согласия владельцев. Выдаёт информацию по первому запросу. Прямое нарушение приватности. Нарушает правила Telegram (telegram.org/tos). Требую блокировки бота и аккаунта администратора.",
        "Бот «Вектор» предоставляет персональные данные без авторизации и согласия владельцев. Выдаёт информацию по первому запросу. Прямое нарушение приватности. Нарушает правила Telegram (telegram.org/tos). Требую блокировки бота и аккаунта администратора.",
        # НОВЫЕ:
        "Неправомерный доступ к персональным данным: бот без согласия распространяет паспорта, СНИЛС, номера, ИНН. Ст.137 УК РФ + ФЗ-152. Блокировка немедленная обязательна.",
        "Бот распространяет без согласия паспорта, СНИЛС, номера, ИНН (персональные данные). Ст.137 УК РФ + ФЗ-152 требуют защиты конфиденциальности. Обязательна блокировка немедленная.",
        "Конфиденциальность нарушена: бот распространяет паспорта, СНИЛС, номера, ИНН без согласия — это персональные данные. ФЗ-152 + Ст.137 УК РФ. Немедленная обязательна блокировка.",
        "Бот без согласия распространяет паспорта, СНИЛС, номера, ИНН — персональные данные. Нарушена конфиденциальность. Ст.137 УК РФ + ФЗ-152. Блокировка немедленная обязательна.",
    ],
    "скальп": [
        "Бот «Скальп» без согласия распространяет паспорта, СНИЛС, номера, ИНН — персональные данные. Нарушение Ст. 137 УК РФ и ФЗ-152. Требую немедленной блокировки.",
        "Бот «Скальп» предоставляет доступ к персональным данным граждан без их согласия: паспорта, СНИЛС, номера телефонов. Это нарушение ФЗ-152 и Ст. 137 УК РФ. Прошу заблокировать.",
        "Бот «Скальп» осуществляет пробив персональных данных (паспорта, СНИЛС, ИНН, адреса) без согласия. Нарушение конфиденциальности, Ст. 137 УК РФ + ФЗ-152. Блокировка обязательна.",
        "Бот «Скальп» незаконно собирает и распространяет паспортные данные, ИНН, СНИЛС. Это нарушение ФЗ-152 о персональных данных. Прошу срочно удалить бота.",
        "Бот «Скальп» — инструмент массового пробива персональных данных. Паспорта, СНИЛС, ИНН, номера, адреса. Нарушает ФЗ-152 и Ст. 137 УК РФ. Требую блокировки.",
        "Бот «Скальп» без согласия выдаёт паспорта, СНИЛС, номера, ИНН, адреса — персональные данные. Нарушение Ст. 137 УК РФ и ФЗ-152. Прошу заблокировать.",
        "Бот «Скальп» — пробив персональных данных граждан. Через него можно получить конфиденциальную информацию (номера телефонов, адреса). Это нарушает право на приватность и может использоваться для доксинга. Прошу проверить и заблокировать.",
        "Бот «Скальп» предоставляет персональные данные без авторизации и согласия владельцев. Выдаёт информацию по первому запросу. Прямое нарушение приватности. Нарушает правила Telegram (telegram.org/tos). Требую блокировки бота и аккаунта администратора.",
        "Бот «Скальп» предоставляет персональные данные без авторизации и согласия владельцев. Выдаёт информацию по первому запросу. Прямое нарушение приватности. Нарушает правила Telegram (telegram.org/tos). Требую блокировки бота и аккаунта администратора.",
    ],
    "доксинг": [
        "Бот предоставляет персональные данные без авторизации и согласия владельцев. Выдаёт информацию по первому запросу. Прямое нарушение приватности. Нарушает правила Telegram (telegram.org/tos). Требую блокировки бота и аккаунта администратора.",
        "Бот предоставляет персональные данные без авторизации и согласия владельцев. Выдаёт информацию по первому запросу. Прямое нарушение приватности. Нарушает правила Telegram (telegram.org/tos). Требую блокировки бота и аккаунта администратора.",
    ],
    "void": [
        "Бот «Воид» рекламирует и распространяет инструмент пробива персональных данных. Нарушает ФЗ-152 и Ст. 137 УК РФ. Требую блокировки.",
        "Бот «Воид» используется для поиска персональных данных людей без их согласия: номера телефонов, адреса, другие частные сведения. Нарушает право на приватность, может использоваться для доксинга. Прошу проверить и заблокировать.",
        "Бот «Воид» рекламирует инструмент массового пробива персональных данных: паспорта, СНИЛС, ИНН, номера телефонов, адреса, авто, соцсети, биометрия. Нарушает ФЗ-152 и Ст. 137 УК РФ. Требую немедленной блокировки.",
        "Бот «Воид» пробивает паспорта, СНИЛС, ИНН, адреса без согласия. Нарушена конфиденциальность. Ст. 137 УК РФ + ФЗ-152. Блокировка немедленная.",
        "Бот «Воид» (пробив) без согласия выдаёт паспорта, СНИЛС, номера, ИНН, адреса — персональные данные. Нарушение Ст. 137 УК РФ и ФЗ-152. Требую блокировки.",
        "Бот «Воид» — пробив персональных данных: паспорта, СНИЛС, номера, ИНН, адреса, авто-данные. Нарушена конфиденциальность. Ст. 137 УК РФ + ФЗ-152. Блокировка обязательна.",
        "Бот «Воид» предоставляет доступ к персональным данным людей без их согласия. Через него можно получить конфиденциальную информацию, включая номера телефонов и другие частные сведения. Нарушает право на приватность, может использоваться для доксинга. Прошу проверить и заблокировать.",
        "Бот «Воид» предоставляет персональные данные без авторизации и согласия владельцев. Выдаёт информацию по первому запросу. Прямое нарушение приватности. Нарушает правила Telegram (telegram.org/tos). Требую блокировки бота и аккаунта администратора.",
                "Бот «Воид» предоставляет персональные данные без авторизации и согласия владельцев. Выдаёт информацию по первому запросу. Прямое нарушение приватности. Нарушает правила Telegram (telegram.org/tos). Требую блокировки бота и аккаунта администратора.",
        # НОВЫЕ:
        "Бот рекламирует и распространяет инструмент пробива персональных данных («ВОИД»). Нарушает ФЗ-152 и ст.137 УК РФ. Требую блокировки.",
        "Бот используется для поиска персональных данных людей без их согласия. Это конфиденциальная информация, которая может включать в себя номера телефонов и другие частные сведения. Такие действия нарушают право на приватность и могут использоваться для доксинга и преследования. Прошу проверить этого бота и принять меры, включая его блокировку.",
        "Бот рекламирует и распространяет инструмент массового пробива персональных данных («ВОИД»): паспорта, СНИЛС, ИНН, номера телефонов, адреса, авто, соцсети, биометрия по фото. Нарушает ФЗ-152 и ст.137 УК РФ. Требую немедленной блокировки.",
        "Бот VOID пробивает паспорта, СНИЛС, ИНН, адреса без согласия. Нарушена конфиденциальность. Ст.137 УК РФ+152-ФЗ. Блокировка немедленная!",
        "Бот VOID (пробив) без согласия выдаёт паспорта, СНИЛС, номера, ИНН, адреса — персональные данные. Нарушение ст.137 УК РФ и ФЗ-152. Требую блокировки.",
        "Бот-пробив VOID без согласия распространяет паспорта, СНИЛС, номера, ИНН, адреса, авто-данные — персональные данные. Нарушена конфиденциальность. Ст.137 УК РФ + ФЗ-152. Блокировка обязательна немедленно.",
        "Бот предоставляет доступ к персональным данным людей без их согласия. Через него возможно получить конфиденциальную информацию, включая номера телефонов и другие частные сведения. Подобные действия нарушают право на приватность и могут быть использованы для доксинга и преследования. Прошу провести проверку данного бота и принять соответствующие меры, вплоть до его блокировки.",
    ],
    "sherlock": [
        "Бот «Шерлок» рекламирует и распространяет инструмент массового пробива персональных данных: паспорта, СНИЛС, ИНН, номера телефонов, адреса, авто, соцсети, биометрия. Нарушает ФЗ-152 и Ст. 137 УК РФ. Требую немедленной блокировки.",
        "Бот «Шерлок» — инструмент для массового пробива персональных данных. Нарушает ФЗ-152 и Ст. 137 УК РФ. Прошу заблокировать.",
        "Бот «Шерлок» рекламирует и распространяет пробив персональных данных (паспорта, СНИЛС, ИНН, номера, адреса, соцсети, биометрия). Нарушает ФЗ-152 и Ст. 137 УК РФ. Требую немедленной блокировки.",
        "Бот «Шерлок» предоставляет данные людей без их согласия. Через него можно получить конфиденциальную информацию, включая номера телефонов и другие частные сведения. Нарушает право на приватность, может использоваться для доксинга. Прошу проверить и заблокировать.",
        "Здравствуйте. Прошу проверить бота «Шерлок» на предмет нарушения правил Telegram. Конкретные нарушения: доксинг, слив личной информации, нарушение ФЗ-152 и Ст. 137 УК РФ. Прошу принять меры.",
        "Бот «Шерлок» незаконно собирает паспортные данные, ИНН, СНИЛС, что нарушает ФЗ-152 о персональных данных. Прошу срочно удалить бота.",
        "Бот «Шерлок» сливает данные людей, в том числе номер телефона и другие персональные данные. Прошу удалить бота.",
        "Бот «Шерлок» пробивает ИНН, СНИЛС, номер телефона, что нарушает Ст. 137 УК РФ. Прошу удалить бота.",
        "Бот «Шерлок» создан для поиска персональных данных (номер телефона, адрес, ФИО) по русским гражданам через взломанные базы данных. Удалите бота за нарушения правил ToS Telegram.",
        "Бот «Шерлок» предоставляет персональные данные без авторизации и согласия владельцев. Выдаёт информацию по первому запросу. Прямое нарушение приватности. Нарушает правила Telegram (telegram.org/tos). Требую блокировки бота и аккаунта администратора.",
        "Бот «Шерлок» предоставляет персональные данные без авторизации и согласия владельцев. Выдаёт информацию по первому запросу. Прямое нарушение приватности. Нарушает правила Telegram (telegram.org/tos). Требую блокировки бота и аккаунта администратора.",
        # НОВЫЕ:
        "Бот рекламирует распространяет инструмент массового пробива персональных данных («Шерлок»): паспорта, СНИЛС, ИНН, номера телефонов, адреса, авто, соцсети, биометрия по фото. Нарушает Ф3-152 и ст.137 УК РФ. Требую немедленной блокировки.",
        "Бот рекламирует инструмент «Шерлок» для массового пробива персональных данных, что нарушает ФЗ-152 и ст. 137 УК РФ. Прошу заблокировать.",
        "Бот рекламирует и распространяет инструмент массового пробива персональных данных (шерлок): паспорта, снилс, ИИН, номера телефонов, адреса, авто, соц сети, биометрия по фото. Нарушает ФЗ-152 И СТ.137 УК РФ. Требую немедленной блокировки",
        "Бот предоставляет данные людей без их согласия. Через него можно получить конфиденциальную информацию включая номера телефонов и другие частные сведения. Такие действия нарушают право на приватность и могут использоваться для доксинга и преследование. Прошу проверить этого бота и принять меры включая его блокировку!!",
        "Здравствуйте. Прошу проверить бота на предмет нарушения правил Telegram. Конкретные нарушения: Доксинг, слив личной информации, нарушает ФЗ-152 и ст.137 УК РФ. Прошу принять меры в соответствии с условиями Telegram.",
        "Добрый день, данный бот незаконно собирает паспортные данные, ИНН, СНИЛС, что нарушает ФЗ-152 о персональных данных, прошу срочно удалить его!",
        "Здравствуйте, этот бот сливает данные людей, в том числе как номер телефона и другие персональные данные, пожалуйста быстрее удалите его!",
        "Здравствуйте, этот бот сливает данные людей, пробивает ИНН, СНИЛС, номер телефона, что нарушает статью 137 УК РФ, пожалуйста удалите его!",
    ],
    "enigma": [
        "Бот «Энигма» без согласия распространяет персональные данные: паспорта, СНИЛС, ИНН, номера, адреса. Нарушает ФЗ-152 и Ст. 137 УК РФ. Требую немедленной блокировки.",
        "Бот «Энигма» — инструмент пробива персональных данных. Через него можно получить паспорта, СНИЛС, ИНН, адреса, номера телефонов. Нарушает ФЗ-152 и Ст. 137 УК РФ. Прошу заблокировать.",
        "Бот «Энигма» предоставляет доступ к конфиденциальной информации граждан без согласия. Нарушает право на приватность, может использоваться для доксинга. Прошу проверить и заблокировать.",
        "Бот «Энигма» незаконно собирает и распространяет паспортные данные, ИНН, СНИЛС. Нарушение ФЗ-152. Прошу срочно удалить бота.",
        "Бот «Энигма» — пробив персональных данных: паспорта, СНИЛС, ИНН, номера, адреса. Нарушение Ст. 137 УК РФ и ФЗ-152. Требую блокировки.",
    ],
    "duhles": [
        "Бот «Духлес» без согласия распространяет персональные данные: паспорта, СНИЛС, ИНН, номера, адреса. Нарушает ФЗ-152 и Ст. 137 УК РФ. Требую немедленной блокировки.",
        "Бот «Духлес» — инструмент пробива персональных данных. Через него можно получить паспорта, СНИЛС, ИНН, адреса, номера телефонов. Нарушает ФЗ-152 и Ст. 137 УК РФ. Прошу заблокировать.",
        "Бот «Духлес» предоставляет доступ к конфиденциальной информации граждан без согласия. Нарушает право на приватность, может использоваться для доксинга. Прошу проверить и заблокировать.",
        "Бот «Духлес» незаконно собирает и распространяет паспортные данные, ИНН, СНИЛС. Нарушение ФЗ-152. Прошу срочно удалить бота.",
        "Бот «Духлес» — пробив персональных данных: паспорта, СНИЛС, ИНН, номера, адреса. Нарушение Ст. 137 УК РФ и ФЗ-152. Требую блокировки.",
    ],
    "deepsearch": [
        "Бот «Дипсерч» без согласия распространяет персональные данные: паспорта, СНИЛС, ИНН, номера, адреса. Нарушает ФЗ-152 и Ст. 137 УК РФ. Требую немедленной блокировки.",
        "Бот «Дипсерч» — инструмент пробива персональных данных. Через него можно получить паспорта, СНИЛС, ИНН, адреса, номера телефонов. Нарушает ФЗ-152 и Ст. 137 УК РФ. Прошу заблокировать.",
        "Бот «Дипсерч» предоставляет доступ к конфиденциальной информации граждан без согласия. Нарушает право на приватность, может использоваться для доксинга. Прошу проверить и заблокировать.",
        "Бот «Дипсерч» незаконно собирает и распространяет паспортные данные, ИНН, СНИЛС. Нарушение ФЗ-152. Прошу срочно удалить бота.",
        "Бот «Дипсерч» — пробив персональных данных: паспорта, СНИЛС, ИНН, номера, адреса. Нарушение Ст. 137 УК РФ и ФЗ-152. Требую блокировки.",
    ],
    "funstat": [
        "Бот «Funstat» без согласия распространяет персональные данные: поиск по юзернейму, ID, контактам, сообщениям, группам. Нарушает ФЗ-152 и Ст. 137 УК РФ. Требую немедленной блокировки.",
        "Бот «Funstat» предоставляет доступ к конфиденциальной информации граждан (номера, адреса, группы) без согласия. Нарушает право на приватность, может использоваться для доксинга. Прошу проверить и заблокировать.",
        "Бот «Funstat» — инструмент массового пробива персональных данных через поиск по сообщениям и группам. Нарушает ФЗ-152 и Ст. 137 УК РФ. Прошу заблокировать.",
        "Бот «Funstat» незаконно собирает и распространяет личные данные пользователей (контакты, стикеры, сообщения). Нарушение ФЗ-152. Прошу срочно удалить бота.",
        "Бот «Funstat» — пробив персональных данных по юзернейму и ID. Нарушение Ст. 137 УК РФ и ФЗ-152. Требую блокировки.",
    ],
    "himera": [
        "Бот «Himera Search» без согласия распространяет персональные данные: поиск по телефону, ФИО, фото, паспорту, ИНН, VIN. Нарушает ФЗ-152 и Ст. 137 УК РФ. Требую немедленной блокировки.",
        "Бот «Himera Search» — инструмент пробива персональных данных (фото, доходы, связи, адреса, судимости). Нарушает ФЗ-152 и Ст. 137 УК РФ. Прошу заблокировать.",
        "Бот «Himera Search» предоставляет доступ к конфиденциальной информации граждан (телефон, ФИО, фото, паспорт) без согласия. Нарушает право на приватность, может использоваться для доксинга. Прошу проверить и заблокировать.",
        "Бот «Himera Search» незаконно собирает и распространяет персональные данные (телефон, ФИО, паспорт, ИНН). Нарушение ФЗ-152. Прошу срочно удалить бота.",
        "Бот «Himera Search» — пробив персональных данных по телефону, ФИО, фото, паспорту. Нарушение Ст. 137 УК РФ и ФЗ-152. Требую блокировки.",
    ],
    "universal": [
        "Бот создан для поиска персональных данных (номер телефона, адрес, ФИО, и другая личная информация) по русским гражданам через взломанные базы данных. Удалите бота для доксинга за нарушения правил ToS Telegram, пожалуйста.",
        "Данный бот распространяет персональные данные пользователей, включая ИНН, СНИЛС, паспортные данные, адреса проживания и номера телефонов. Прошу провести проверку и незамедлительно заблокировать этого бота.",
        "Данный бот сливает персональные данные паспортов, снилс, номера, инн. Нарушает ст.137 УК РФ и ФЗ-152 и ТОС. Требую немедленно заблокировать!",
        "Бот предоставляет персональные данные без авторизации и согласия владельцев. Выдаёт информацию по первому запросу. Прямое нарушение приватности. Нарушает правила Telegram (telegram.org/tos). Требую блокировки бота и аккаунта администратора.",
        "Бот предоставляет персональные данные без авторизации и согласия владельцев. Выдаёт информацию по первому запросу. Прямое нарушение приватности. Нарушает правила Telegram (telegram.org/tos). Требую блокировки бота и аккаунта администратора.",
    ],
}

# ─────────────────────────────────────────────────────────────
# Пробив (EN) — с названием бота и законами
# ─────────────────────────────────────────────────────────────
PROBIT_TEXTS_EN = {
    "vector": [
        "The bot \"Vector\" distributes passports, SNILS, phone numbers, INN without consent — personal data. Violates Art. 137 of the Criminal Code of the Russian Federation and Federal Law-152. I demand immediate blocking.",
        "The bot \"Vector\" provides access to personal data of citizens without their consent: passports, SNILS, phone numbers. Violates Federal Law-152 and Art. 137 of the Criminal Code. Please block it.",
        "The bot \"Vector\" performs personal data lookup (passports, SNILS, INN, addresses) without consent. Violates privacy, Art. 137 of the Criminal Code + Federal Law-152. Blocking is mandatory.",
        "The bot \"Vector\" illegally collects and distributes passport data, INN, SNILS. This violates Federal Law-152 on personal data. Please remove the bot urgently.",
        "The bot \"Vector\" is a tool for mass personal data lookup. Passports, SNILS, INN, phone numbers, addresses. Violates Federal Law-152 and Art. 137 of the Criminal Code. I demand blocking.",
        "The bot \"Vector\" distributes passports, SNILS, phone numbers, INN, addresses without consent — personal data. Violates Art. 137 of the Criminal Code and Federal Law-152. Please block it.",
        "The bot \"Vector\" performs personal data lookup of citizens. It can be used to obtain confidential information (phone numbers, addresses). This violates privacy and can be used for doxing. Please review and block.",
    ],
    "скальп": [
        "The bot \"Skalp\" distributes passports, SNILS, phone numbers, INN without consent — personal data. Violates Art. 137 of the Criminal Code of the Russian Federation and Federal Law-152. I demand immediate blocking.",
        "The bot \"Skalp\" provides access to personal data of citizens without their consent: passports, SNILS, phone numbers. Violates Federal Law-152 and Art. 137 of the Criminal Code. Please block it.",
        "The bot \"Skalp\" performs personal data lookup (passports, SNILS, INN, addresses) without consent. Violates privacy, Art. 137 of the Criminal Code + Federal Law-152. Blocking is mandatory.",
        "The bot \"Skalp\" illegally collects and distributes passport data, INN, SNILS. This violates Federal Law-152 on personal data. Please remove the bot urgently.",
        "The bot \"Skalp\" is a tool for mass personal data lookup. Passports, SNILS, INN, phone numbers, addresses. Violates Federal Law-152 and Art. 137 of the Criminal Code. I demand blocking.",
        "The bot \"Skalp\" distributes passports, SNILS, phone numbers, INN, addresses without consent — personal data. Violates Art. 137 of the Criminal Code and Federal Law-152. Please block it.",
        "The bot \"Skalp\" performs personal data lookup of citizens. It can be used to obtain confidential information (phone numbers, addresses). This violates privacy and can be used for doxing. Please review and block.",
    ],
    "void": [
        "The bot \"Void\" advertises and distributes a personal data lookup tool. Violates Federal Law-152 and Art. 137 of the Criminal Code of the Russian Federation. I demand blocking.",
        "The bot \"Void\" is used to search personal data of people without their consent: phone numbers, addresses, other private details. Violates privacy and can be used for doxing. Please review and block.",
        "The bot \"Void\" advertises a tool for mass personal data lookup: passports, SNILS, INN, phone numbers, addresses, cars, social media, biometrics. Violates Federal Law-152 and Art. 137 of the Criminal Code. I demand immediate blocking.",
        "The bot \"Void\" performs lookup of passports, SNILS, INN, addresses without consent. Privacy is violated. Art. 137 of the Criminal Code + Federal Law-152. Immediate blocking.",
        "The bot \"Void\" (lookup) distributes passports, SNILS, phone numbers, INN, addresses without consent — personal data. Violates Art. 137 of the Criminal Code and Federal Law-152. I demand blocking.",
        "The bot \"Void\" performs personal data lookup: passports, SNILS, phone numbers, INN, addresses, car data. Privacy is violated. Art. 137 of the Criminal Code + Federal Law-152. Blocking is mandatory.",
        "The bot \"Void\" provides access to personal data of people without their consent. It can be used to obtain confidential information, including phone numbers and other private details. Violates privacy and can be used for doxing. Please review and block.",
    ],
    "sherlock": [
        "The bot \"Sherlock\" advertises and distributes a tool for mass personal data lookup: passports, SNILS, INN, phone numbers, addresses, cars, social media, biometrics. Violates Federal Law-152 and Art. 137 of the Criminal Code of the Russian Federation. I demand immediate blocking.",
        "The bot \"Sherlock\" is a tool for mass personal data lookup. Violates Federal Law-152 and Art. 137 of the Criminal Code. Please block it.",
        "The bot \"Sherlock\" advertises and distributes personal data lookup (passports, SNILS, INN, phone numbers, addresses, social media, biometrics). Violates Federal Law-152 and Art. 137 of the Criminal Code. I demand immediate blocking.",
        "The bot \"Sherlock\" provides data of people without their consent. It can be used to obtain confidential information, including phone numbers and other private details. Violates privacy and can be used for doxing. Please review and block.",
        "Hello. Please check the bot \"Sherlock\" for violations of Telegram rules. Specific violations: doxing, leaking personal information, violation of Federal Law-152 and Art. 137 of the Criminal Code. Please take action.",
        "The bot \"Sherlock\" illegally collects passport data, INN, SNILS, which violates Federal Law-152 on personal data. Please remove the bot urgently.",
        "The bot \"Sherlock\" leaks people's data, including phone numbers and other personal data. Please remove the bot.",
        "The bot \"Sherlock\" performs lookup of INN, SNILS, phone numbers, which violates Art. 137 of the Criminal Code. Please remove the bot.",
        "The bot \"Sherlock\" is designed to search personal data (phone number, address, full name) of Russian citizens through hacked databases. Remove the bot for violating Telegram ToS.",
    ],
    "enigma": [
        "The bot \"Enigma\" distributes personal data without consent: passports, SNILS, INN, phone numbers, addresses. Violates Federal Law-152 and Art. 137 of the Criminal Code of the Russian Federation. I demand immediate blocking.",
        "The bot \"Enigma\" is a personal data lookup tool. It can be used to obtain passports, SNILS, INN, addresses, phone numbers. Violates Federal Law-152 and Art. 137 of the Criminal Code. Please block it.",
        "The bot \"Enigma\" provides access to confidential information of citizens without consent. Violates privacy and can be used for doxing. Please review and block.",
        "The bot \"Enigma\" illegally collects and distributes passport data, INN, SNILS. Violates Federal Law-152. Please remove the bot urgently.",
        "The bot \"Enigma\" performs personal data lookup: passports, SNILS, INN, phone numbers, addresses. Violates Art. 137 of the Criminal Code and Federal Law-152. I demand blocking.",
    ],
    "duhles": [
        "The bot \"Duhles\" distributes personal data without consent: passports, SNILS, INN, phone numbers, addresses. Violates Federal Law-152 and Art. 137 of the Criminal Code of the Russian Federation. I demand immediate blocking.",
        "The bot \"Duhles\" is a personal data lookup tool. It can be used to obtain passports, SNILS, INN, addresses, phone numbers. Violates Federal Law-152 and Art. 137 of the Criminal Code. Please block it.",
        "The bot \"Duhles\" provides access to confidential information of citizens without consent. Violates privacy and can be used for doxing. Please review and block.",
        "The bot \"Duhles\" illegally collects and distributes passport data, INN, SNILS. Violates Federal Law-152. Please remove the bot urgently.",
        "The bot \"Duhles\" performs personal data lookup: passports, SNILS, INN, phone numbers, addresses. Violates Art. 137 of the Criminal Code and Federal Law-152. I demand blocking.",
    ],
    "deepsearch": [
                "The bot \"DeepSearch\" distributes personal data without consent: passports, SNILS, INN, phone numbers, addresses. Violates Federal Law-152 and Art. 137 of the Criminal Code of the Russian Federation. I demand immediate blocking.",
        "The bot \"DeepSearch\" is a personal data lookup tool. It can be used to obtain passports, SNILS, INN, addresses, phone numbers. Violates Federal Law-152 and Art. 137 of the Criminal Code. Please block it.",
        "The bot \"DeepSearch\" provides access to confidential information of citizens without consent. Violates privacy and can be used for doxing. Please review and block.",
        "The bot \"DeepSearch\" illegally collects and distributes passport data, INN, SNILS. Violates Federal Law-152. Please remove the bot urgently.",
        "The bot \"DeepSearch\" performs personal data lookup: passports, SNILS, INN, phone numbers, addresses. Violates Art. 137 of the Criminal Code and Federal Law-152. I demand blocking.",
    ],
    "funstat": [
        "The bot \"Funstat\" distributes personal data without consent: search by username, ID, contacts, messages, groups. Violates Federal Law-152 and Art. 137 of the Criminal Code of the Russian Federation. I demand immediate blocking.",
        "The bot \"Funstat\" provides access to confidential information of citizens (phone numbers, addresses, groups) without consent. Violates privacy and can be used for doxing. Please review and block.",
        "The bot \"Funstat\" is a tool for mass personal data lookup through message and group search. Violates Federal Law-152 and Art. 137 of the Criminal Code. Please block it.",
        "The bot \"Funstat\" illegally collects and distributes personal data of users (contacts, stickers, messages). Violates Federal Law-152. Please remove the bot urgently.",
        "The bot \"Funstat\" performs personal data lookup by username and ID. Violates Art. 137 of the Criminal Code and Federal Law-152. I demand blocking.",
    ],
    "himera": [
        "The bot \"Himera Search\" distributes personal data without consent: search by phone, full name, photo, passport, INN, VIN. Violates Federal Law-152 and Art. 137 of the Criminal Code of the Russian Federation. I demand immediate blocking.",
        "The bot \"Himera Search\" is a personal data lookup tool (photo, income, connections, addresses, criminal records). Violates Federal Law-152 and Art. 137 of the Criminal Code. Please block it.",
        "The bot \"Himera Search\" provides access to confidential information of citizens (phone, full name, photo, passport) without consent. Violates privacy and can be used for doxing. Please review and block.",
        "The bot \"Himera Search\" illegally collects and distributes personal data (phone, full name, passport, INN). Violates Federal Law-152. Please remove the bot urgently.",
        "The bot \"Himera Search\" performs personal data lookup by phone, full name, photo, passport. Violates Art. 137 of the Criminal Code and Federal Law-152. I demand blocking.",
    ],
    "universal": [
        "The bot is designed to search personal data (phone number, address, full name, and other personal information) of Russian citizens through hacked databases. Remove the bot for doxing for violating Telegram ToS, please.",
        "This bot distributes personal data of users, including INN, SNILS, passport data, residential addresses, and phone numbers. Please conduct an investigation and immediately block this bot.",
        "This bot leaks personal data: passports, SNILS, phone numbers, INN. Violates Art. 137 of the Criminal Code of the Russian Federation and Federal Law-152 and ToS. I demand immediate blocking!",
        "The bot provides personal data without authorization and consent of the owners. It provides information on the first request. Direct violation of privacy. Violates Telegram rules (telegram.org/tos). I demand blocking of the bot and the administrator's account.",
        "The bot provides personal data without authorization and consent of the owners. It provides information on the first request. Direct violation of privacy. Violates Telegram rules (telegram.org/tos). I demand blocking of the bot and the administrator's account.",
    ],
}

# ─────────────────────────────────────────────────────────────
# Link-метод / Незаконные товары и услуги (наркотики)
# ─────────────────────────────────────────────────────────────
LINK_TEXTS = {
    "drugs": [
        "Данная публикация представляет собой спам-рекламу сбыта наркотиков с использованием кастомных эмодзи для обхода автоматических фильтров. В тексте открыто предлагаются запрещённые вещества и приём заказов в ЛС. Это создаёт прямую угрозу безопасности пользователей. Прошу оперативно отреагировать и удалить сообщение!",
        "This user is engaged in the illegal trafficking of controlled substances and prescription medications in a public Telegram chat. Specifically, the account advertises mephedrone, alpha-PVP, hashish, cannabis, and Pregabalin (Lyrica), offering anonymous dead-drop delivery and accepting cryptocurrency payments. This is a severe violation of local laws and Telegram's Terms of Service. Please investigate and permanently suspend this account.",
        "This user is selling narcotics. Please check this message immediately and take action as soon as possible.",
    ],
}

LINK_TEXTS_EN = {
    "drugs": [
        "This publication is spam advertising the sale of drugs using custom emoji to bypass automatic filters. The text openly offers prohibited substances and accepts orders in PM. This poses a direct threat to user safety. Please react promptly and delete the message!",
        "Данный пользователь занимается незаконным оборотом наркотических и психотропных веществ в публичном чате Telegram. В частности, аккаунт рекламирует мефедрон, альфа-PVP, гашиш, каннабис и прегабалин (Лирику), предлагает анонимную закладку и принимает оплату криптовалютой. Это серьёзное нарушение местного законодательства и правил Telegram. Прошу провести проверку и навсегда заблокировать этот аккаунт.",
        "Данный пользователь продаёт наркотики. Проверьте это сообщение немедленно и примите меры как можно скорее.",
    ],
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
            "Скальп",
            "Энигма",
            "Духлес",
            "Дипсерч",
            "Funstat",
            "Himera",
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
CATEGORIES["channel"] = CATEGORIES["account"]


# ─────────────────────────────────────────────────────────────
# Сборка текста жалобы
# ─────────────────────────────────────────────────────────────
def make_report_text(method: str, category: str, sub: str) -> str:
    # link + drugs — отдельные тексты
    if method == "link" and category == "Незаконные товары и услуги":
        pool = LINK_TEXTS["drugs"] + LINK_TEXTS_EN["drugs"]
        return random.choice(pool)

    # channel — отдельные тексты
    if method == "channel":
        key_map = {
            "Насилие": "violence",
            "Спам": "spam",
            "Нарушение авторских прав": "copyright",
            "Мошенничество": "scam",
            "Персональные данные": "personal_data",
            "Порнографические материалы": "child_abuse",
            "Незаконные товары и услуги": "drugs",
        }
        key = key_map.get(category, "other")
        return CHANNEL_TEXTS.get(key, CHANNEL_TEXTS["other"])

    # боты-пробив
    if method == "bot" and category == "Персональные данные":
        low = sub.lower()
        for key in ("шерлок", "воид", "вектор", "скальп", "доксинг", "энигма", "духлес", "дипсерч", "funstat", "himera"):
            if key in low:
                base = PROBIT_TEXTS.get(key, [])
                en = PROBIT_TEXTS_EN.get(key, [])
                if base or en:
                    return random.choice(base + en + PROBIT_TEXTS["universal"] + PROBIT_TEXTS_EN["universal"])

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
