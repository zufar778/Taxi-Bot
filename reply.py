# pyrefly: ignore [missing-import]
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
from app.utils.i18n import tr

MAIN_MENU_BUTTONS = frozenset({
    "🚕 Taxi kerak",
    "👨‍✈️ Yo'lovchi olaman",
    "⭐ Mening buyurtmalarim",
    "💰 Mening hisobim",
    "📞 Aloqa",
    "❌ Bekor qilish",
    "⬅️ Ortga",
    "🚖 POPUTI TOPISH",
    "🚗 E'lon berish",
    "📋 Aktiv e'lonim",
    "🟢 Status: Aktiv",
    "🔴 Status: Noaktiv",
    "🙋‍♂️ Yo'lovchi e'loni",
    "🙋‍♂️ Yo'lovchilar e'lonlari",
    "⚙️ Sozlamalar",
})


def get_language_selection_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text="🇺🇿 O'zbek (Lotin)"),
                KeyboardButton(text="🇺🇿 Ўзбек (Кирилл)"),
            ],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )

def get_role_selection_keyboard(lang: str = "latin") -> ReplyKeyboardMarkup:
    """Foydalanuvchi haydovchi yoki yo'lovchi ekanligini tanlash uchun."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text=tr("👨‍✈️ Haydovchi", lang)),
                KeyboardButton(text=tr("👤 Yo'lovchi", lang)),
            ],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
        input_field_placeholder=tr("Rolni tanlang", lang),
    )

def get_main_menu(role: str | None = None, is_online: bool = True, lang: str = "latin") -> ReplyKeyboardMarkup:
    # Safely convert UserRole enum or string
    role_str = str(role.value) if hasattr(role, "value") else str(role) if role else None

    if role_str == "driver":
        status_text = tr("🟢 Status: Aktiv", lang) if is_online else tr("🔴 Status: Noaktiv", lang)
        keyboard = [
            [KeyboardButton(text=tr("🚗 E'lon berish", lang))],
            [KeyboardButton(text=tr("📋 Aktiv e'lonim", lang)), KeyboardButton(text=status_text)],
            [KeyboardButton(text=tr("🙋‍♂️ Yo'lovchilar e'lonlari", lang))],
            [KeyboardButton(text=tr("⭐ Mening buyurtmalarim", lang)), KeyboardButton(text=tr("💰 Mening hisobim", lang))],
            [KeyboardButton(text=tr("⚙️ Sozlamalar", lang)), KeyboardButton(text=tr("📞 Aloqa", lang))]
        ]
    elif role_str == "passenger":
        keyboard = [
            [KeyboardButton(text=tr("🚖 POPUTI TOPISH", lang))],
            [KeyboardButton(text=tr("🙋‍♂️ Yo'lovchi e'loni", lang))],
            [KeyboardButton(text=tr("⭐ Mening buyurtmalarim", lang)), KeyboardButton(text=tr("💰 Mening hisobim", lang))],
            [KeyboardButton(text=tr("⚙️ Sozlamalar", lang)), KeyboardButton(text=tr("📞 Aloqa", lang))]
        ]
    else:
        keyboard = [
            [KeyboardButton(text=tr("🚖 POPUTI TOPISH", lang))],
            [KeyboardButton(text=tr("🚗 E'lon berish", lang))],
            [KeyboardButton(text=tr("💰 Mening hisobim", lang)), KeyboardButton(text=tr("⚙️ Sozlamalar", lang))],
            [KeyboardButton(text=tr("📞 Aloqa", lang))]
        ]

    return ReplyKeyboardMarkup(
        keyboard=keyboard,
        resize_keyboard=True,
        is_persistent=False,
        input_field_placeholder=tr("Bo'limni tanlang", lang),
    )

def get_phone_keyboard(lang: str = "latin") -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=tr("📱 Telefon raqamni yuborish", lang), request_contact=True)]
        ],
        resize_keyboard=True
    )

def get_location_keyboard(lang: str = "latin") -> ReplyKeyboardMarkup:
    rows = [[KeyboardButton(text=tr("📍 Joylashuv yuborish", lang), request_location=True)]]
    rows.append([KeyboardButton(text=tr("❌ Bekor qilish", lang))])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def get_driver_location_keyboard(lang: str = "latin") -> ReplyKeyboardMarkup:
    """Haydovchi uchun — joylashuv majburiy."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=tr("📍 Joylashuv yuborish", lang), request_location=True)],
            [KeyboardButton(text=tr("❌ Bekor qilish", lang))],
        ],
        resize_keyboard=True,
    )

def get_cancel_keyboard(lang: str = "latin") -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=tr("❌ Bekor qilish", lang))]
        ],
        resize_keyboard=True
    )
