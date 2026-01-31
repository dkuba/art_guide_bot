# app/bot/messages.py
# Centralized i18n for bot messages.
# Usage:
#   from .messages import msg, lang_label
#   await message.answer(msg("start", user.language))
#   await message.answer(msg("balance_active", user.language, valid_until=date_str, used=3, total=10))

from typing import Dict, Mapping, Any

# Default language to fall back to when a translation is missing.
DEFAULT_LANG = "en"

# Visible labels for language picker / confirmations.
LANG_NAMES_WITH_FLAGS: Dict[str, str] = {
    "en": "English 🇬🇧",
    "ru": "Русский 🇷🇺",
    # "uk": "Українська 🇺🇦", пока оставим 4 языка
    "de": "Deutsch 🇩🇪",
    # "fr": "Français 🇫🇷",
    # "es": "Español 🇪🇸",
    # "it": "Italiano 🇮🇹",
    # "pt": "Português 🇵🇹",
    # "pl": "Polski 🇵🇱",
    # "tr": "Türkçe 🇹🇷",
    # "zh": "简体中文 🇨🇳",
    # "ja": "日本語 🇯🇵",
    # "ko": "한국어 🇰🇷",
    # "ar": "العربية 🇸🇦",
    # "hi": "हिन्दी 🇮🇳",
    # add more as needed...
}

def lang_label(code: str) -> str:
    """Return a human-friendly language label with a flag, if available."""
    return LANG_NAMES_WITH_FLAGS.get(code, code.upper())

def supported_languages() -> list[str]:
    """List of languages that have *any* keys defined."""
    langs = set()
    for _k, trans in MESSAGES.items():
        langs.update(trans.keys())
    return sorted(langs)

# -----------------------------------------------------------------------------
# Translations
# -----------------------------------------------------------------------------
# Each key is a logical message ID. Values are per-language templates.
# Interpolation is done with Python's str.format(**kwargs).
MESSAGES: Dict[str, Dict[str, str]] = {
    # --- Onboarding / Commands ------------------------------------------------
    "start": {
        "ru": (
            "👋 Привет! Это Artivo — аудиогид по картинам.\n\n"
            "Чтобы начать, просто отправь название картины и имя автора (например: Мона Лиза Леонардо да Винчи).\n"
            "Посмотреть срок подписки: /balance\n"
            "Изменить язык: /language"
        ),
        "en": (
            "👋 Hello! This is Artivo—an audio guide to paintings.\n\n"
            "To start, send the painting title and the author's name (e.g.: Mona Lisa Leonardo da Vinci).\n"
            "Check subscription: /balance\n"
            "Change language: /language"
        ),
        "uk": (
            "👋 Вітаємо! Це Artivo — аудіогід по картинах.\n\n"
            "Щоб почати, надішліть назву картини та ім'я автора (наприклад: Мона Ліза Леонардо да Вінчі).\n"
            "Перевірити підписку: /balance\n"
            "Змінити мову: /language"
        ),
        "de": (
            "👋 Hallo! Das ist Artivo – ein Audio-Guide zu Gemälden.\n\n"
            "Zum Starten sende den Gemäldetitel und den Namen des Künstlers (z. B.: Mona Lisa Leonardo da Vinci).\n"
            "Abo prüfen: /balance\n"
            "Sprache ändern: /language"
        ),
        "fr": (
            "👋 Bonjour ! Voici Artivo — un guide audio des peintures.\n\n"
            "Pour commencer, envoie le titre du tableau et le nom de l’artiste (ex. : Mona Lisa Léonard de Vinci).\n"
            "Voir l’abonnement : /balance\n"
            "Changer la langue : /language"
        ),
        "es": (
            "👋 ¡Hola! Esto es Artivo, una guía de audio sobre pinturas.\n\n"
            "Para empezar, envía el título del cuadro y el nombre del autor (ej.: Mona Lisa Leonardo da Vinci).\n"
            "Ver suscripción: /balance\n"
            "Cambiar idioma: /language"
        ),
        "it": (
            "👋 Ciao! Questo è Artivo — una guida audio ai dipinti.\n\n"
            "Per iniziare, invia il titolo del dipinto e il nome dell’autore (es.: Mona Lisa Leonardo da Vinci).\n"
            "Controlla l’abbonamento: /balance\n"
            "Cambia lingua: /language"
        ),
        "pt": (
            "👋 Olá! Este é o Artivo — um guia de áudio sobre pinturas.\n\n"
            "Para começar, envie o título da obra e o nome do autor (ex.: Mona Lisa Leonardo da Vinci).\n"
            "Ver assinatura: /balance\n"
            "Alterar idioma: /language"
        ),
        "pl": (
            "👋 Cześć! To jest Artivo — przewodnik audio po obrazach.\n\n"
            "Aby zacząć, wyślij tytuł obrazu i nazwisko autora (np.: Mona Lisa Leonardo da Vinci).\n"
            "Sprawdź subskrypcję: /balance\n"
            "Zmień język: /language"
        ),
        "tr": (
            "👋 Merhaba! Burası Artivo — tablolar için bir sesli rehber.\n\n"
            "Başlamak için tablo adını ve sanatçının adını gönder (ör.: Mona Lisa Leonardo da Vinci).\n"
            "Aboneliği kontrol et: /balance\n"
            "Dili değiştir: /language"
        ),
        "zh": (
            "👋 你好！这是 Artivo——一款绘画语音导览。\n\n"
            "开始使用：发送画作名称和作者姓名（例如：蒙娜丽莎 列奥纳多·达·芬奇）。\n"
            "查看订阅：/balance\n"
            "更改语言：/language"
        ),
        "ja": (
            "👋 こんにちは！Artivo は絵画の音声ガイドです。\n\n"
            "はじめるには、作品名と作者名を送ってください（例：モナ・リザ レオナルド・ダ・ヴィンチ）。\n"
            "サブスクリプション確認：/balance\n"
            "言語を変更：/language"
        ),
        "ko": (
            "👋 안녕하세요! Artivo는 회화를 위한 오디오 가이드입니다.\n\n"
            "시작하려면 작품 제목과 작가 이름을 보내주세요 (예: 모나리자 레오나르도 다 빈치).\n"
            "구독 확인: /balance\n"
            "언어 변경: /language"
        ),
        "ar": (
            "👋 أهلاً بك! هذا هو Artivo — دليل صوتي للوحات.\n\n"
            "للبدء، أرسل اسم اللوحة واسم الفنان (مثال: الموناليزا ليوناردو دا فينشي).\n"
            "تحقق من الاشتراك: /balance\n"
            "تغيير اللغة: /language"
        ),
        "hi": (
            "👋 नमस्ते! यह Artivo है — चित्रों के लिए ऑडियो गाइड।\n\n"
            "शुरू करने के लिए, पेंटिंग का शीर्षक और लेखक का नाम भेजें (उदा.: मोना लिसा लियोनार्डो दा विंची)।\n"
            "सदस्यता देखें: /balance\n"
            "भाषा बदलें: /language"
        ),
    },

    "language_prompt": {
        "ru": "Выберите язык общения с ботом:",
        "en": "Choose your language:",
        "uk": "Оберіть мову спілкування з ботом:",
        "de": "Wähle die Sprache für den Bot:",
        "fr": "Choisissez la langue de conversation avec le bot :",
        "es": "Elige el idioma para hablar con el bot:",
        "it": "Scegli la lingua per interagire con il bot:",
        "pt": "Escolha o idioma para falar com o bot:",
        "pl": "Wybierz język rozmowy z botem:",
        "tr": "Bot ile iletişim dili seçin:",
        "zh": "请选择与机器人的交流语言：",
        "ja": "ボットとの会話に使う言語を選んでください：",
        "ko": "봇과 대화할 언어를 선택하세요:",
        "ar": "اختر لغة المحادثة مع البوت:",
        "hi": "बॉट से बातचीत की भाषा चुनें:",
    },

    "language_set": {
        "ru": "Язык установлен: {lang_label}",
        "en": "Language set to: {lang_label}",
        "uk": "Мову встановлено: {lang_label}",
        "de": "Sprache eingestellt auf: {lang_label}",
        "fr": "Langue définie sur : {lang_label}",
        "es": "Idioma establecido en: {lang_label}",
        "it": "Lingua impostata su: {lang_label}",
        "pt": "Idioma definido para: {lang_label}",
        "pl": "Ustawiono język: {lang_label}",
        "tr": "Dil ayarlandı: {lang_label}",
        "zh": "语言已设置为：{lang_label}",
        "ja": "言語を {lang_label} に設定しました",
        "ko": "언어가 {lang_label} 로 설정되었습니다",
        "ar": "تم ضبط اللغة إلى: {lang_label}",
        "hi": "भाषा सेट की गई: {lang_label}",
    },

    # --- Balance / Subscription ----------------------------------------------
    "balance_active": {
        "ru": (
            "✅ Подписка активна до <b>{valid_until}</b>.\n"
            "Бесплатные описания: {used}/{total} израсходовано."
        ),
        "en": (
            "✅ Subscription active until <b>{valid_until}</b>.\n"
            "Free descriptions used: {used}/{total}."
        ),
        "uk": (
            "✅ Підписка активна до <b>{valid_until}</b>.\n"
            "Безкоштовні описи використано: {used}/{total}."
        ),
        "de": (
            "✅ Abonnement aktiv bis <b>{valid_until}</b>.\n"
            "Kostenlose Beschreibungen genutzt: {used}/{total}."
        ),
        "fr": (
            "✅ Abonnement actif jusqu’au <b>{valid_until}</b>.\n"
            "Descriptions gratuites utilisées : {used}/{total}."
        ),
        "es": (
            "✅ Suscripción activa hasta <b>{valid_until}</b>.\n"
            "Descripciones gratuitas usadas: {used}/{total}."
        ),
        "it": (
            "✅ Abbonamento attivo fino al <b>{valid_until}</b>.\n"
            "Descrizioni gratuite usate: {used}/{total}."
        ),
        "pt": (
            "✅ Assinatura ativa até <b>{valid_until}</b>.\n"
            "Descrições gratuitas usadas: {used}/{total}."
        ),
        "pl": (
            "✅ Subskrypcja aktywna do <b>{valid_until}</b>.\n"
            "Wykorzystane darmowe opisy: {used}/{total}."
        ),
        "tr": (
            "✅ Abonelik <b>{valid_until}</b> tarihine kadar aktif.\n"
            "Kullanılan ücretsiz açıklama: {used}/{total}."
        ),
        "zh": (
            "✅ 订阅有效期至 <b>{valid_until}</b>。\n"
            "已使用的免费说明：{used}/{total}。"
        ),
        "ja": (
            "✅ サブスクリプションは <b>{valid_until}</b> まで有効です。\n"
            "無料説明の使用数：{used}/{total}。"
        ),
        "ko": (
            "✅ 구독은 <b>{valid_until}</b>까지 유효합니다.\n"
            "사용한 무료 설명: {used}/{total}."
        ),
        "ar": (
            "✅ الاشتراك فعّال حتى <b>{valid_until}</b>.\n"
            "الوصف المجاني المستخدم: {used}/{total}."
        ),
        "hi": (
            "✅ सदस्यता <b>{valid_until}</b> तक सक्रिय है।\n"
            "मुफ़्त विवरण उपयोग किए गए: {used}/{total}."
        ),
    },

    "balance_no_sub": {
        "ru": (
            "❌ У вас нет активной подписки.\n"
            "Осталось бесплатных описаний: <b>{left}</b>/{total}.\n"
            "Чтобы продолжить без ограничений — оформите год за {stars}⭐"
        ),
        "en": (
            "❌ You don’t have an active subscription.\n"
            "Free descriptions left: <b>{left}</b>/{total}.\n"
            "To continue without limits, get a yearly plan for {stars}⭐"
        ),
        "uk": (
            "❌ У вас немає активної підписки.\n"
            "Залишилось безкоштовних описів: <b>{left}</b>/{total}.\n"
            "Щоб користуватися без обмежень — оформіть річний план за {stars}⭐"
        ),
        "de": (
            "❌ Du hast kein aktives Abonnement.\n"
            "Verbleibende kostenlose Beschreibungen: <b>{left}</b>/{total}.\n"
            "Für unbegrenzten Zugriff: Jahresplan für {stars}⭐"
        ),
        "fr": (
            "❌ Vous n’avez pas d’abonnement actif.\n"
            "Descriptions gratuites restantes : <b>{left}</b>/{total}.\n"
            "Pour continuer sans limites, prenez la formule annuelle à {stars}⭐"
        ),
        "es": (
            "❌ No tienes una suscripción activa.\n"
            "Descripciones gratuitas restantes: <b>{left}</b>/{total}.\n"
            "Para seguir sin límites, elige el plan anual por {stars}⭐"
        ),
        "it": (
            "❌ Non hai un abbonamento attivo.\n"
            "Descrizioni gratuite rimanenti: <b>{left}</b>/{total}.\n"
            "Per continuare senza limiti, scegli il piano annuale a {stars}⭐"
        ),
        "pt": (
            "❌ Você não tem uma assinatura ativa.\n"
            "Descrições gratuitas restantes: <b>{left}</b>/{total}.\n"
            "Para continuar sem limites, assine o plano anual por {stars}⭐"
        ),
        "pl": (
            "❌ Nie masz aktywnej subskrypcji.\n"
            "Pozostało darmowych opisów: <b>{left}</b>/{total}.\n"
            "Aby korzystać bez ograniczeń, wybierz plan roczny za {stars}⭐"
        ),
        "tr": (
            "❌ Aktif bir aboneliğiniz yok.\n"
            "Kalan ücretsiz açıklama: <b>{left}</b>/{total}.\n"
            "Sınırsız devam için yıllık plan: {stars}⭐"
        ),
        "zh": (
            "❌ 您没有有效订阅。\n"
            "剩余免费说明：<b>{left}</b>/{total}。\n"
            "如需不限量使用，请购买年套餐 {stars}⭐"
        ),
        "ja": (
            "❌ 有効なサブスクリプションがありません。\n"
            "残りの無料説明：<b>{left}</b>/{total}。\n"
            "制限なしで利用するには年額プラン {stars}⭐ をご購入ください"
        ),
        "ko": (
            "❌ 활성 구독이 없습니다.\n"
            "남은 무료 설명: <b>{left}</b>/{total}.\n"
            "제한 없이 이용하려면 연간 플랜 {stars}⭐를 이용하세요"
        ),
        "ar": (
            "❌ لا يوجد لديك اشتراك نشط.\n"
            "الوصفات المجانية المتبقية: <b>{left}</b>/{total}.\n"
            "للاستخدام بلا حدود، اشترك في الخطة السنوية مقابل {stars}⭐"
        ),
        "hi": (
            "❌ आपकी सक्रिय सदस्यता नहीं है।\n"
            "शेष मुफ़्त विवरण: <b>{left}</b>/{total}.\n"
            "बिना सीमा जारी रखने के लिए वार्षिक योजना लें — {stars}⭐"
        ),
    },

    "free_limit_reached": {
        "ru": "🔒 Бесплатный лимит израсходован ({used}/{total}). Оформите годовую подписку за {stars}⭐",
        "en": "🔒 Free quota exhausted ({used}/{total}). Get a yearly plan for {stars}⭐",
        "uk": "🔒 Безкоштовна квота вичерпана ({used}/{total}). Оформіть річну підписку за {stars}⭐",
        "de": "🔒 Kostenloses Kontingent aufgebraucht ({used}/{total}). Jahresplan für {stars}⭐",
        "fr": "🔒 Quota gratuit épuisé ({used}/{total}). Passez à la formule annuelle à {stars}⭐",
        "es": "🔒 Cupo gratuito agotado ({used}/{total}). Plan anual por {stars}⭐",
        "it": "🔒 Quota gratuita esaurita ({used}/{total}). Piano annuale a {stars}⭐",
        "pt": "🔒 Cota gratuita esgotada ({used}/{total}). Plano anual por {stars}⭐",
        "pl": "🔒 Darmowy limit wyczerpany ({used}/{total}). Plan roczny za {stars}⭐",
        "tr": "🔒 Ücretsiz kota tükendi ({used}/{total}). Yıllık plan {stars}⭐",
        "zh": "🔒 免费额度已用完（{used}/{total}）。购买年套餐 {stars}⭐",
        "ja": "🔒 無料枠を使い切りました（{used}/{total}）。年額プラン {stars}⭐",
        "ko": "🔒 무료 할당량이 소진되었습니다 ({used}/{total}). 연간 플랜 {stars}⭐",
        "ar": "🔒 نُفِذَت الحصة المجانية ({used}/{total}). خطة سنوية بقيمة {stars}⭐",
        "hi": "🔒 मुफ़्त कोटा समाप्त ({used}/{total}). वार्षिक प्लान {stars}⭐",
    },

    # --- Payments / Invoices --------------------------------------------------
    "buy_failed_generic": {
        "ru": "❌ Не удалось выставить счёт. Попробуйте ещё раз через /buy.",
        "en": "❌ Failed to create an invoice. Try /buy again.",
        "uk": "❌ Не вдалося створити рахунок. Спробуйте ще раз через /buy.",
        "de": "❌ Rechnung konnte nicht erstellt werden. Versuche /buy erneut.",
        "fr": "❌ Échec de la création de la facture. Réessayez avec /buy.",
        "es": "❌ No se pudo crear la factura. Intenta de nuevo con /buy.",
        "it": "❌ Impossibile creare la fattura. Riprova con /buy.",
        "pt": "❌ Falha ao criar a fatura. Tente /buy novamente.",
        "pl": "❌ Nie udało się utworzyć faktury. Spróbuj ponownie: /buy.",
        "tr": "❌ Fatura oluşturulamadı. /buy ile tekrar deneyin.",
        "zh": "❌ 无法创建账单。请再次使用 /buy 尝试。",
        "ja": "❌ 請求書の作成に失敗しました。/buy をもう一度お試しください。",
        "ko": "❌ 청구서를 만들지 못했습니다. /buy로 다시 시도하세요.",
        "ar": "❌ تعذّر إنشاء الفاتورة. جرّب مرة أخرى باستخدام /buy.",
        "hi": "❌ चालान बन नहीं सका। /buy फिर से आज़माएँ.",
    },

    "buy_inline_alert": {
        "ru": "Откройте чат с ботом и нажмите /buy.",
        "en": "Open a private chat with the bot and press /buy.",
        "uk": "Відкрийте приватний чат із ботом і натисніть /buy.",
        "de": "Öffne einen privaten Chat mit dem Bot und tippe /buy.",
        "fr": "Ouvrez une conversation privée avec le bot et appuyez sur /buy.",
        "es": "Abre un chat privado con el bot y pulsa /buy.",
        "it": "Apri una chat privata con il bot e premi /buy.",
        "pt": "Abra um chat privado com o bot e pressione /buy.",
        "pl": "Otwórz prywatny czat z botem i wpisz /buy.",
        "tr": "Bot ile özel sohbet açıp /buy yazın.",
        "zh": "请打开与机器人的私聊并输入 /buy。",
        "ja": "ボットとの個人チャットを開き、/buy を押してください。",
        "ko": "봇과의 개인 채팅을 열고 /buy를 누르세요.",
        "ar": "افتح محادثة خاصة مع البوت واضغط /buy.",
        "hi": "बॉट के साथ निजी चैट खोलें और /buy दबाएँ.",
    },

    "buy_dm_hint": {
        "ru": "Нажмите /buy для оформления подписки.",
        "en": "Press /buy to purchase a subscription.",
        "uk": "Натисніть /buy, щоб оформити підписку.",
        "de": "Tippe /buy, um ein Abonnement zu kaufen.",
        "fr": "Appuyez sur /buy pour souscrire un abonnement.",
        "es": "Pulsa /buy para suscribirte.",
        "it": "Premi /buy per acquistare un abbonamento.",
        "pt": "Pressione /buy para assinar.",
        "pl": "Wpisz /buy, aby wykupić subskrypcję.",
        "tr": "/buy yazarak abonelik satın alın.",
        "zh": "输入 /buy 以购买订阅。",
        "ja": "/buy を押してサブスクリプションを購入してください。",
        "ko": "/buy를 눌러 구독을 구매하세요.",
        "ar": "اضغط /buy لشراء الاشتراك.",
        "hi": "सदस्यता लेने के लिए /buy दबाएँ.",
    },

    "invoice_error_bad_request": {
        "ru": (
            "❌ Не удалось выставить счёт через Telegram Stars.\n"
            "Возможные причины: оплата Stars не подключена у бота или ваш клиент/регион не поддерживает оплату.\n"
            "Попробуйте позже или свяжитесь с администратором."
        ),
        "en": (
            "❌ Couldn't issue an invoice via Telegram Stars.\n"
            "Possible reasons: Stars payments are not enabled for the bot or your app/region doesn't support it.\n"
            "Try again later or contact support."
        ),
        "uk": (
            "❌ Не вдалося виставити рахунок через Telegram Stars.\n"
            "Можливі причини: у бота не підключено оплату Stars або ваш застосунок/регіон не підтримує оплату.\n"
            "Спробуйте пізніше або зверніться до підтримки."
        ),
        "de": (
            "❌ Rechnung über Telegram Stars konnte nicht erstellt werden.\n"
            "Mögliche Gründe: Stars-Zahlungen sind für den Bot nicht aktiviert oder deine App/Region unterstützt es nicht.\n"
            "Bitte später erneut versuchen oder den Support kontaktieren."
        ),
        "fr": (
            "❌ Impossible d’émettre une facture via Telegram Stars.\n"
            "Raisons possibles : les paiements Stars ne sont pas activés pour le bot ou votre application/région ne les prend pas en charge.\n"
            "Réessayez plus tard ou contactez le support."
        ),
        "es": (
            "❌ No se pudo emitir la factura mediante Telegram Stars.\n"
            "Posibles causas: los pagos con Stars no están habilitados para el bot o tu app/región no los admite.\n"
            "Vuelve a intentarlo más tarde o contacta con soporte."
        ),
        "it": (
            "❌ Impossibile emettere la fattura tramite Telegram Stars.\n"
            "Possibili cause: i pagamenti Stars non sono abilitati per il bot o la tua app/regione non li supporta.\n"
            "Riprova più tardi o contatta l’assistenza."
        ),
        "pt": (
            "❌ Não foi possível emitir a fatura via Telegram Stars.\n"
            "Possíveis motivos: pagamentos via Stars não estão ativados para o bot ou seu app/região não é compatível.\n"
            "Tente novamente mais tarde ou contate o suporte."
        ),
        "pl": (
            "❌ Nie udało się wystawić faktury przez Telegram Stars.\n"
            "Możliwe przyczyny: płatności Stars nie są włączone dla bota lub twoja aplikacja/region ich nie obsługuje.\n"
            "Spróbuj ponownie później lub skontaktuj się z pomocą."
        ),
        "tr": (
            "❌ Telegram Stars ile fatura kesilemedi.\n"
            "Olası nedenler: Bot için Stars ödemeleri etkin değil veya uygulamanız/bölgeniz desteklemiyor.\n"
            "Daha sonra tekrar deneyin veya destekle iletişime geçin."
        ),
        "zh": (
            "❌ 通过 Telegram Stars 无法开具账单。\n"
            "可能原因：机器人未启用 Stars 支付，或您的应用/地区不支持。\n"
            "稍后再试或联系支持。"
        ),
        "ja": (
            "❌ Telegram Stars を通じて請求を発行できませんでした。\n"
            "考えられる理由：ボットで Stars 決済が有効化されていない、またはご利用のアプリ／地域が非対応です。\n"
            "後でもう一度お試しください。必要であればサポートへご連絡ください。"
        ),
        "ko": (
            "❌ Telegram Stars로 청구서를 발행할 수 없습니다.\n"
            "가능한 이유: 봇에 Stars 결제가 활성화되어 있지 않거나 앱/지역에서 지원하지 않습니다.\n"
            "나중에 다시 시도하거나 지원팀에 문의하세요."
        ),
        "ar": (
            "❌ تعذّر إصدار فاتورة عبر Telegram Stars.\n"
            "الأسباب المحتملة: لم يتم تفعيل مدفوعات Stars للبوت أو أن تطبيقك/منطقتك لا يدعمها.\n"
            "حاول لاحقًا أو تواصل مع الدعم."
        ),
        "hi": (
            "❌ Telegram Stars के माध्यम से चालान जारी नहीं हो सका।\n"
            "संभावित कारण: बॉट पर Stars भुगतान सक्षम नहीं है या आपका ऐप/क्षेत्र समर्थित नहीं है।\n"
            "बाद में पुनः प्रयास करें या सहायता से संपर्क करें."
        ),
    },

    "invoice_error_api": {
        "ru": "❌ Сейчас не получается выставить счёт. Попробуйте ещё раз чуть позже.",
        "en": "❌ We can't issue an invoice right now. Please try again a bit later.",
        "uk": "❌ Зараз не вдається виставити рахунок. Спробуйте трохи пізніше.",
        "de": "❌ Momentan kann keine Rechnung erstellt werden. Bitte später erneut versuchen.",
        "fr": "❌ Impossible d’émettre une facture pour le moment. Réessayez un peu plus tard.",
        "es": "❌ Ahora mismo no se puede emitir la factura. Inténtalo un poco más tarde.",
        "it": "❌ Al momento non è possibile emettere la fattura. Riprova più tardi.",
        "pt": "❌ Não é possível emitir a fatura agora. Tente novamente mais tarde.",
        "pl": "❌ Nie możemy teraz wystawić faktury. Spróbuj ponownie później.",
        "tr": "❌ Şu anda fatura kesilemiyor. Biraz sonra tekrar deneyin.",
        "zh": "❌ 目前无法开具账单。请稍后再试。",
        "ja": "❌ 現在は請求を発行できません。しばらくしてからお試しください。",
        "ko": "❌ 지금은 청구서를 발행할 수 없습니다. 잠시 후 다시 시도하세요.",
        "ar": "❌ لا يمكن إصدار فاتورة الآن. يُرجى المحاولة لاحقًا.",
        "hi": "❌ अभी चालान जारी नहीं किया जा सकता। कृपया कुछ देर बाद प्रयास करें.",
    },

    "invoice_error_unknown": {
        "ru": "❌ Произошла непредвиденная ошибка при выставлении счёта. Попробуйте позже.",
        "en": "❌ An unexpected error occurred while creating the invoice. Please try again later.",
        "uk": "❌ Непередбачена помилка під час створення рахунку. Спробуйте пізніше.",
        "de": "❌ Unerwarteter Fehler beim Erstellen der Rechnung. Bitte später erneut versuchen.",
        "fr": "❌ Erreur inattendue lors de la création de la facture. Réessayez plus tard.",
        "es": "❌ Error inesperado al crear la factura. Inténtalo más tarde.",
        "it": "❌ Errore imprevisto durante la creazione della fattura. Riprova più tardi.",
        "pt": "❌ Ocorreu um erro inesperado ao criar a fatura. Tente novamente mais tarde.",
        "pl": "❌ Wystąpił nieoczekiwany błąd podczas tworzenia faktury. Spróbuj później.",
        "tr": "❌ Fatura oluşturulurken beklenmeyen bir hata oluştu. Lütfen daha sonra deneyin.",
        "zh": "❌ 创建账单时发生意外错误。请稍后重试。",
        "ja": "❌ 請求書の作成中に予期しないエラーが発生しました。後で再試行してください。",
        "ko": "❌ 청구서 생성 중 예기치 않은 오류가 발생했습니다. 나중에 다시 시도하세요.",
        "ar": "❌ حدث خطأ غير متوقع أثناء إنشاء الفاتورة. حاول لاحقًا.",
        "hi": "❌ चालान बनाते समय अप्रत्याशित त्रुटि हुई। कृपया बाद में प्रयास करें.",
    },

    "payment_success": {
        "ru": "✅ Оплата прошла успешно! Подписка активирована. Проверьте /balance.",
        "en": "✅ Payment successful! Your subscription is active. Check /balance.",
        "uk": "✅ Оплату успішно проведено! Підписку активовано. Перевірте /balance.",
        "de": "✅ Zahlung erfolgreich! Dein Abo ist aktiv. Prüfe /balance.",
        "fr": "✅ Paiement réussi ! Votre abonnement est actif. Vérifiez /balance.",
        "es": "✅ ¡Pago exitoso! Tu suscripción está activa. Revisa /balance.",
        "it": "✅ Pagamento riuscito! Il tuo abbonamento è attivo. Controlla /balance.",
        "pt": "✅ Pagamento concluído! Sua assinatura está ativa. Veja /balance.",
        "pl": "✅ Płatność zakończona sukcesem! Subskrypcja jest aktywna. Sprawdź /balance.",
        "tr": "✅ Ödeme başarılı! Aboneliğiniz aktif. /balance komutunu kontrol edin.",
        "zh": "✅ 支付成功！您的订阅已激活。请查看 /balance。",
        "ja": "✅ 支払いが完了しました！サブスクリプションが有効になりました。/balance を確認してください。",
        "ko": "✅ 결제가 완료되었습니다! 구독이 활성화되었습니다. /balance를 확인하세요.",
        "ar": "✅ تم الدفع بنجاح! اشتراكك فعّال الآن. تحقق من /balance.",
        "hi": "✅ भुगतान सफल! आपकी सदस्यता सक्रिय है। /balance देखें.",
    },

    # --- Painting request / Generation ---------------------------------------
    "thinking": {
        "ru": "Думаю над лучшим описанием для вас...",
        "en": "Thinking about the best description for you...",
        "uk": "Думаю над найкращим описом для вас...",
        "de": "Ich überlege mir die beste Beschreibung für dich...",
        "fr": "Je prépare la meilleure description pour vous...",
        "es": "Pensando en la mejor descripción para ti...",
        "it": "Sto pensando alla migliore descrizione per te...",
        "pt": "Pensando na melhor descrição para você...",
        "pl": "Pracuję nad najlepszym opisem dla Ciebie...",
        "tr": "Sizin için en iyi açıklamayı düşünüyorum...",
        "zh": "正在为你准备最合适的讲解…",
        "ja": "あなたに最適な解説を考えています…",
        "ko": "가장 좋은 설명을 준비하고 있어요...",
        "ar": "أُعدّ لك أفضل وصف ممكن...",
        "hi": "आपके लिए सर्वोत्तम विवरण तैयार कर रहा हूँ…",
    },

    "voice_ready": {
        "ru": "Озвучка готова 🎧",
        "en": "Voice-over is ready 🎧",
        "uk": "Озвучення готове 🎧",
        "de": "Sprachspur ist bereit 🎧",
        "fr": "La voix off est prête 🎧",
        "es": "La narración está lista 🎧",
        "it": "La voce fuori campo è pronta 🎧",
        "pt": "A narração está pronta 🎧",
        "pl": "Lektor gotowy 🎧",
        "tr": "Seslendirme hazır 🎧",
        "zh": "语音解说已就绪 🎧",
        "ja": "音声ガイドの準備ができました 🎧",
        "ko": "보이스오버가 준비되었습니다 🎧",
        "ar": "التعليق الصوتي جاهز 🎧",
        "hi": "वॉइस-ओवर तैयार है 🎧",
    },

    "voice_send_error": {
        "ru": "Не удалось отправить голосовое сообщение. Попробуйте позже.",
        "en": "Couldn't send the voice message. Please try again later.",
        "uk": "Не вдалося надіслати голосове повідомлення. Спробуйте пізніше.",
        "de": "Sprachnachricht konnte nicht gesendet werden. Bitte später erneut versuchen.",
        "fr": "Impossible d’envoyer le message vocal. Réessayez plus tard.",
        "es": "No se pudo enviar el mensaje de voz. Inténtalo más tarde.",
        "it": "Impossibile inviare il messaggio vocale. Riprova più tardi.",
        "pt": "Não foi possível enviar a mensagem de voz. Tente novamente mais tarde.",
        "pl": "Nie udało się wysłać wiadomości głosowej. Spróbuj później.",
        "tr": "Sesli mesaj gönderilemedi. Lütfen daha sonra deneyin.",
        "zh": "无法发送语音消息。请稍后再试。",
        "ja": "ボイスメッセージを送信できませんでした。後でお試しください。",
        "ko": "음성 메시지를 보낼 수 없습니다. 나중에 다시 시도하세요.",
        "ar": "تعذّر إرسال الرسالة الصوتية. حاول لاحقًا.",
        "hi": "वॉइस संदेश भेजा नहीं जा सका। कृपया बाद में प्रयास करें.",
    },

    "tts_pending": {
        "ru": (
            "Озвучки на вашем языке пока нет. Запрос на генерацию отправлен — пришлю файл, когда будет готов. {note}"
        ),
        "en": (
            "No voice-over in your language yet. I've queued generation — I'll send the file when it's ready. {note}"
        ),
        "uk": (
            "Озвучення вашою мовою ще немає. Запит поставлено в чергу — надішлю файл, щойно буде готовий. {note}"
        ),
        "de": (
            "Es gibt noch keine Sprachspur in deiner Sprache. Die Erstellung wurde eingereiht — ich sende die Datei, sobald sie fertig ist. {note}"
        ),
        "fr": (
            "Pas encore de voix off dans votre langue. La génération est en file d’attente — je vous enverrai le fichier dès qu’il sera prêt. {note}"
        ),
        "es": (
            "Aún no hay narración en tu idioma. He puesto la generación en cola; te enviaré el archivo cuando esté listo. {note}"
        ),
        "it": (
            "Non c’è ancora una traccia vocale nella tua lingua. Ho messo la generazione in coda — ti invierò il file quando sarà pronto. {note}"
        ),
        "pt": (
            "Ainda não há narração no seu idioma. Já coloquei a geração na fila — enviarei o arquivo quando estiver pronto. {note}"
        ),
        "pl": (
            "Nie ma jeszcze lektora w Twoim języku. Zlecenie dodano do kolejki — wyślę plik, gdy będzie gotowy. {note}"
        ),
        "tr": (
            "Henüz dilinizde seslendirme yok. Oluşturma kuyruğa alındı — hazır olunca dosyayı göndereceğim. {note}"
        ),
        "zh": (
            "当前尚无你的语言配音。已加入生成队列——完成后会发送文件给你。{note}"
        ),
        "ja": (
            "ご利用の言語の音声ガイドはまだありません。生成をキューに入れました—準備でき次第ファイルを送ります。{note}"
        ),
        "ko": (
            "해당 언어의 보이스오버가 아직 없습니다. 생성 작업을 대기열에 등록했으며 준비되면 파일을 보내드릴게요. {note}"
        ),
        "ar": (
            "لا تتوفر تلاوة صوتية بلغتك بعد. تم وضع طلب التوليد في الانتظار — سأرسل الملف عند جاهزيته. {note}"
        ),
        "hi": (
            "आपकी भाषा में वॉइस-ओवर अभी उपलब्ध नहीं है। जनरेशन कतार में जोड़ दिया है — तैयार होते ही फ़ाइल भेज दूँगा। {note}"
        ),
    },

    "tts_pending_note": {
        "ru": "(Сначала сгенерирую описание, затем озвучку.)",
        "en": "(I'll generate the text first, then the voice-over.)",
        "uk": "(Спочатку згенерую текст, потім озвучення.)",
        "de": "(Zuerst erstelle ich den Text, dann die Sprachspur.)",
        "fr": "(Je générerai d’abord le texte, puis la voix off.)",
        "es": "(Primero generaré el texto y luego la narración.)",
        "it": "(Genererò prima il testo, poi la traccia vocale.)",
        "pt": "(Gerarei primeiro o texto e depois a narração.)",
        "pl": "(Najpierw wygeneruję tekst, potem lektora.)",
        "tr": "(Önce metni, sonra seslendirmeyi oluşturacağım.)",
        "zh": "（我会先生成文字说明，然后再生成配音。）",
        "ja": "（まずテキストを生成し、その後ボイスオーバーを生成します。）",
        "ko": "(먼저 텍스트를 생성한 뒤 보이스오버를 생성합니다.)",
        "ar": "(سأُولد النص أولاً ثم التعليق الصوتي.)",
        "hi": "(पहले टेक्स्ट जनरेट करूँगा, फिर वॉइस-ओवर.)",
    },

    "need_title_and_author": {
        "ru": "Нужно указать и название, и автора. Пример: «Девятый вал Айвазовский».",
        "en": "You need to specify both the title and the author. Example: “The Ninth Wave Aivazovsky”.",
        "uk": "Потрібно вказати і назву, і автора. Приклад: «Дев’ятий вал Айвазовський».",
        "de": "Bitte gib sowohl Titel als auch Künstler an. Beispiel: „Die Neunte Woge Aiwassowski“.",
        "fr": "Vous devez indiquer le titre et l’artiste. Exemple : « La Neuvième Vague Aïvazovski ».",
        "es": "Debes indicar tanto el título como el autor. Ejemplo: «La novena ola Aivazovski».",
        "it": "Devi indicare sia il titolo sia l’autore. Esempio: “La nona onda Aivazovsky”.",
        "pt": "Você precisa informar o título e o autor. Ex.: “A Nona Onda Aivazovsky”.",
        "pl": "Podaj zarówno tytuł, jak i autora. Przykład: „Dziewiąta fala Ajwazowski”.",
        "tr": "Hem tablo adını hem de sanatçıyı belirtmelisiniz. Örnek: “Dokuzuncu Dalga Ayvazovski”.",
        "zh": "需要同时提供画作名称和作者。例如：“第九浪——艾瓦佐夫斯基”。",
        "ja": "作品名と作者名の両方を指定してください。例：「第九の波 アイヴァゾフスキー」。",
        "ko": "작품 제목과 작가명을 모두 입력해야 합니다. 예: “제9의 파도 아이바ゾ프ス키”.",
        "ar": "يجب إدخال اسم اللوحة واسم الفنان معًا. مثال: «الموجة التاسعة لأيفازوفسكي».",
        "hi": "कृपया पेंटिंग का शीर्षक और लेखक दोनों बताएं। उदाहरण: “द नाइंथ वेव आइवाज़ोव्स्की”.",
    },

    "new_request_ack": {
        "ru": (
            "Понял запрос как: «{title}» — {author}.\n"
            "Запрос на генерацию отправлен — пришлю описание и озвучку, как будут готовы."
        ),
        "en": (
            "Interpreted your request as: “{title}” — {author}.\n"
            "I've queued generation — I'll send the text and voice when they're ready."
        ),
        "uk": (
            "Зрозумів запит як: “{title}” — {author}.\n"
            "Запит на генерацію поставлено в чергу — надішлю текст і озвучення, коли будуть готові."
        ),
        "de": (
            "Deine Anfrage verstanden als: „{title}“ — {author}.\n"
            "Erstellung wurde in die Warteschlange gestellt — ich sende Text und Sprachspur, sobald sie fertig sind."
        ),
        "fr": (
            "J’ai compris votre demande comme : « {title} » — {author}.\n"
            "Génération mise en file — je vous enverrai le texte et la voix dès que ce sera prêt."
        ),
        "es": (
            "He interpretado tu solicitud como: «{title}» — {author}.\n"
            "La generación está en cola; te enviaré el texto y la narración cuando estén listos."
        ),
        "it": (
            "Ho interpretato la tua richiesta come: “{title}” — {author}.\n"
            "Ho messo la generazione in coda — ti invierò testo e voce quando saranno pronti."
        ),
        "pt": (
            "Interpretei seu pedido como: “{title}” — {author}.\n"
            "A geração foi enfileirada — enviarei o texto e a narração quando estiverem prontos."
        ),
        "pl": (
            "Zinterpretowałem Twoją prośbę jako: „{title}” — {author}.\n"
            "Zlecenie dodano do kolejki — wyślę tekst i lektora, gdy będą gotowe."
        ),
        "tr": (
            "İsteğinizi şu şekilde anladım: “{title}” — {author}.\n"
            "Oluşturma kuyruğa eklendi — hazır olduğunda metni ve seslendirmeyi göndereceğim."
        ),
        "zh": (
            "我将你的请求理解为：“{title}” — {author}。\n"
            "已加入生成队列——文本与配音完成后会发送给你。"
        ),
        "ja": (
            "ご依頼は「{title}」— {author} と解釈しました。\n"
            "生成処理をキューに入れました。準備でき次第、テキストと音声をお送りします。"
        ),
        "ko": (
            "요청을 다음과 같이 이해했습니다: “{title}” — {author}.\n"
            "생성을 대기열에 등록했으며 준비되면 텍스트와 보이스를 보내드릴게요."
        ),
        "ar": (
            "فهمت طلبك على أنه: «{title}» — {author}.\n"
            "تم وضع عملية التوليد في الانتظار — سأرسل النص والصوت عند جاهزيتهما."
        ),
        "hi": (
            "मैंने आपके अनुरोध को इस प्रकार समझा: “{title}” — {author}.\n"
            "जनरेशन कतार में जोड़ दिया है — तैयार होते ही टेक्स्ट और वॉइस भेज दूँगा।"
        ),
    },

    "user_gen_busy": {
        "ru": "У вас уже готовится одна озвучка. Подождите завершения, затем отправьте новый запрос.",
        "en": "You already have one narration in progress. Please wait until it finishes, then try another request.",
        "de": "Es läuft bereits eine Vertonung für dich. Bitte warten, bis sie fertig ist, und versuche es dann erneut.",
        "fr": "Vous avez déjà une narration en cours. Patientez jusqu’à la fin puis réessayez.",
    },

    # --- Access control -------------------------------------------------------
    "access_denied": {
        "ru": "🚫 Доступ к боту ограничен. Свяжитесь с администратором.",
        "en": "🚫 Access to the bot is restricted. Please contact the administrator.",
        "uk": "🚫 Доступ до бота обмежено. Зв’яжіться з адміністратором.",
        "de": "🚫 Der Zugriff auf den Bot ist eingeschränkt. Bitte kontaktiere den Administrator.",
        "fr": "🚫 L’accès au bot est restreint. Veuillez contacter l’administrateur.",
        "es": "🚫 Acceso al bot restringido. Ponte en contacto con el administrador.",
        "it": "🚫 Accesso al bot limitato. Contatta l’amministratore.",
        "pt": "🚫 Acesso ao bot restrito. Entre em contato com o administrador.",
        "pl": "🚫 Dostęp do bota jest ograniczony. Skontaktuj się z administratorem.",
        "tr": "🚫 Bota erişim kısıtlı. Lütfen yöneticiyle iletişime geçin.",
        "zh": "🚫 机器人访问受限。请联系管理员。",
        "ja": "🚫 このボットへのアクセスは制限されています。管理者にお問い合わせください。",
        "ko": "🚫 봇 접근이 제한되어 있습니다. 관리자에게 문의하세요.",
        "ar": "🚫 الوصول إلى البوت مقيّد. يُرجى التواصل مع المسؤول.",
        "hi": "🚫 बॉट तक पहुँच सीमित है। कृपया प्रशासक से संपर्क करें.",
    },

    # --- Generic / Fallback ---------------------------------------------------
    "unknown_error": {
        "ru": "❌ Непредвиденная ошибка. Попробуйте позже.",
        "en": "❌ Unexpected error. Please try again later.",
        "uk": "❌ Непередбачена помилка. Спробуйте пізніше.",
        "de": "❌ Unerwarteter Fehler. Bitte später erneut versuchen.",
        "fr": "❌ Erreur inattendue. Réessayez plus tard.",
        "es": "❌ Error inesperado. Inténtalo más tarde.",
        "it": "❌ Errore imprevisto. Riprova più tardi.",
        "pt": "❌ Erro inesperado. Tente novamente mais tarde.",
        "pl": "❌ Nieoczekiwany błąd. Spróbuj później.",
        "tr": "❌ Beklenmeyen bir hata oluştu. Lütfen daha sonra deneyin.",
        "zh": "❌ 意外错误。请稍后重试。",
        "ja": "❌ 予期せぬエラーが発生しました。後で再試行してください。",
        "ko": "❌ 예기치 않은 오류가 발생했습니다. 나중에 다시 시도하세요.",
        "ar": "❌ خطأ غير متوقع. حاول لاحقًا.",
        "hi": "❌ अप्रत्याशित त्रुटि। कृपया बाद में प्रयास करें.",
    },
}

# -----------------------------------------------------------------------------
# Helpers
# -----------------------------------------------------------------------------
def _fallback_chain(lang: str) -> tuple[str, ...]:
    """
    Build a fallback preference order for languages.
    Primary: requested lang; then DEFAULT_LANG; finally any available translation order.
    """
    chain = [lang]
    if DEFAULT_LANG not in chain:
        chain.append(DEFAULT_LANG)
    # ensure we always have a last resort: the first available language for that key
    return tuple(chain)

def msg(key: str, lang: str | None = None, **kwargs: Any) -> str:
    """
    Retrieve a localized message by key and language, formatting with kwargs.
    Falls back to DEFAULT_LANG, then to any available translation for the key.
    Returns an empty string if the key is unknown.
    """
    lang = (lang or DEFAULT_LANG).lower()
    bundle: Mapping[str, str] | None = MESSAGES.get(key)
    if not bundle:
        return ""

    # Try in fallback order
    for code in _fallback_chain(lang):
        template = bundle.get(code)
        if template:
            break
    else:
        # last resort: any translation available
        template = next(iter(bundle.values()), "")

    if not template:
        return ""

    # Special convenience: allow nested message references for small fragments
    # e.g., msg("tts_pending", lang, note=msg("tts_pending_note", lang))
    try:
        return template.format(**kwargs)
    except Exception:
        # If formatting fails (missing kwarg), return template unformatted as a safe fallback.
        return template

# Short alias, if you prefer:
t = msg
