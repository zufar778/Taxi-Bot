# pyrefly: ignore [missing-import]
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
# pyrefly: ignore [missing-import]
from aiogram.utils.keyboard import InlineKeyboardBuilder
from app.utils.i18n import tr

DISTRICTS = [
    "Urganch", "Hazorasp", 
]

CARS = ["Cobalt", "Nexia", "Lacetti", "Gentra", "Damas"]

def get_districts_keyboard(prefix: str, exclude: str | None = None, lang: str = "latin") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for d in DISTRICTS:
        if d == exclude:
            continue
        builder.button(text=d, callback_data=f"{prefix}:{d}")
    builder.adjust(2)
    # Add cancel button
    builder.row(InlineKeyboardButton(text=tr("❌ Bekor qilish", lang), callback_data="cancel_fsm"))
    return builder.as_markup()

def get_seats_keyboard(prefix: str, lang: str = "latin") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for i in range(1, 5):
        builder.button(text=str(i), callback_data=f"{prefix}:{i}")
    builder.adjust(4)
    builder.row(InlineKeyboardButton(text=tr("❌ Bekor qilish", lang), callback_data="cancel_fsm"))
    return builder.as_markup()

def get_gender_count_keyboard(prefix: str, lang: str = "latin") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for i in range(5):
        builder.button(text=str(i), callback_data=f"{prefix}:{i}")
    builder.adjust(5)
    builder.row(InlineKeyboardButton(text=tr("❌ Bekor qilish", lang), callback_data="cancel_fsm"))
    return builder.as_markup()

def get_cars_keyboard(prefix: str = "car", available_cars: list[str] | None = None, lang: str = "latin") -> InlineKeyboardMarkup:
    """prefix: 'car' — haydovchi, 'p_car' — yo'lovchi (callback aralashmasin)."""
    builder = InlineKeyboardBuilder()
    cars_to_show = available_cars if available_cars is not None else CARS
    for car in cars_to_show:
        builder.button(text=car, callback_data=f"{prefix}:{car}")
    
    if available_cars is not None and len(available_cars) > 1:
        builder.button(text=tr("Farqi yo'q", lang), callback_data=f"{prefix}:Farqi yo'q")
        
    builder.adjust(2)
    builder.row(InlineKeyboardButton(text=tr("❌ Bekor qilish", lang), callback_data="cancel_fsm"))
    return builder.as_markup()

def get_departure_keyboard(lang: str = "latin") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=tr("🔥 Hozir ketaman", lang), callback_data="dep:now")
    builder.button(text=tr("⏱️ +15 daqiqa", lang), callback_data="dep:15")
    builder.button(text=tr("⏱️ +30 daqiqa", lang), callback_data="dep:30")
    builder.button(text=tr("⏱️ +1 soat", lang), callback_data="dep:60")
    builder.adjust(2)
    builder.row(InlineKeyboardButton(text=tr("❌ Bekor qilish", lang), callback_data="cancel_fsm"))
    return builder.as_markup()

def get_trips_list_keyboard(trips_list, lang: str = "latin") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for t in trips_list:
        # Format text
        text = f"🚗 {t.car_type} | 🎫 {t.seats_available} bo'sh joy"
        builder.button(text=text, callback_data=f"select_trip:{t.id}")
    builder.adjust(1)
    builder.row(InlineKeyboardButton(text=tr("❌ Bekor qilish", lang), callback_data="cancel_fsm"))
    return builder.as_markup()

def get_book_confirm_keyboard(trip_id: int, lang: str = "latin") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=tr("🎫 Band qilish", lang), callback_data=f"book_trip:{trip_id}")
    builder.button(text=tr("❌ Bekor qilish", lang), callback_data="cancel_fsm")
    builder.adjust(1)
    return builder.as_markup()

def get_driver_trip_mgmt_keyboard(trip_id: int, is_departed: bool = False, lang: str = "latin") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if not is_departed:
        builder.button(text=tr("🚗 Yo'lga chiqdim", lang), callback_data=f"driver_action:departed:{trip_id}")
    builder.button(text=tr("✅ Safar tugadi", lang), callback_data=f"driver_action:completed:{trip_id}")
    builder.button(text=tr("❌ Safarni bekor qilish", lang), callback_data=f"driver_action:cancelled:{trip_id}")
    builder.adjust(1)
    return builder.as_markup()

def get_passenger_order_mgmt_keyboard(order_id: int, lang: str = "latin") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=tr("📍 Lokatsiyani yangilash", lang), callback_data=f"passenger_action:update_loc:{order_id}")
    builder.button(text=tr("❌ Bandlikni bekor qilish", lang), callback_data=f"passenger_action:cancelled:{order_id}")
    builder.adjust(1)
    return builder.as_markup()

def get_driver_order_decision_keyboard(order_id: int, lang: str = "latin") -> InlineKeyboardMarkup:
    """Haydovchi uchun buyurtmani qabul/rad etish tugmalari."""
    builder = InlineKeyboardBuilder()
    builder.button(text=tr("✅ Qabul qilish", lang), callback_data=f"driver_decision:accept:{order_id}")
    builder.button(text=tr("❌ Rad etish", lang), callback_data=f"driver_decision:reject:{order_id}")
    builder.adjust(2)
    return builder.as_markup()

def get_scheduler_departure_keyboard(trip_id: int, lang: str = "latin") -> InlineKeyboardMarkup:
    """Scheduler: Haydovchiga 'Yo'lga chiqdingizmi?' so'rash uchun keyboard."""
    builder = InlineKeyboardBuilder()
    builder.button(text=tr("🚗 Ha, yo'lga chiqdim", lang), callback_data=f"driver_action:departed:{trip_id}")
    builder.button(text=tr("❌ Safarni bekor qilish", lang), callback_data=f"driver_action:cancelled:{trip_id}")
    builder.adjust(1)
    return builder.as_markup()

def get_rating_keyboard(trip_id: int, driver_id: int, lang: str = "latin") -> InlineKeyboardMarkup:
    """Yo'lovchiga haydovchini baholash uchun keyboard."""
    builder = InlineKeyboardBuilder()
    builder.button(text=tr("⭐", lang), callback_data=f"rate:{trip_id}:{driver_id}:1")
    builder.button(text=tr("⭐⭐", lang), callback_data=f"rate:{trip_id}:{driver_id}:2")
    builder.button(text=tr("⭐⭐⭐", lang), callback_data=f"rate:{trip_id}:{driver_id}:3")
    builder.button(text=tr("⭐⭐⭐⭐", lang), callback_data=f"rate:{trip_id}:{driver_id}:4")
    builder.button(text=tr("⭐⭐⭐⭐⭐", lang), callback_data=f"rate:{trip_id}:{driver_id}:5")
    builder.adjust(1)
    return builder.as_markup()


# ─── YO'LOVCHI E'LONI UCHUN KEYBOARD'LAR ──────────────────────────

def get_route_keyboard(prefix: str = "pad_route", lang: str = "latin") -> InlineKeyboardMarkup:
    """Yo'lovchi e'loni va qidiruv uchun yo'nalish tanlash — faqat 2 ta inline tugma."""
    builder = InlineKeyboardBuilder()
    builder.button(text=tr("🚗 Urganch → Hazorasp", lang), callback_data=f"{prefix}:Urganch-Hazorasp")
    builder.button(text=tr("🚗 Hazorasp → Urganch", lang), callback_data=f"{prefix}:Hazorasp-Urganch")
    builder.adjust(1)
    builder.row(InlineKeyboardButton(text=tr("❌ Bekor qilish", lang), callback_data="cancel_fsm"))
    return builder.as_markup()

def get_people_count_keyboard(lang: str = "latin") -> InlineKeyboardMarkup:
    """Nechta odam ketishini tanlash."""
    builder = InlineKeyboardBuilder()
    for i in range(1, 5):
        builder.button(text=str(i), callback_data=f"pad_count:{i}")
    builder.adjust(4)
    builder.row(InlineKeyboardButton(text=tr("❌ Bekor qilish", lang), callback_data="cancel_fsm"))
    return builder.as_markup()

def get_passenger_ad_confirm_keyboard(lang: str = "latin") -> InlineKeyboardMarkup:
    """E'lonni tasdiqlash, vaqtni o'zgartirish yoki bekor qilish."""
    builder = InlineKeyboardBuilder()
    builder.button(text=tr("✅ Tasdiqlash", lang), callback_data="pad_confirm")
    builder.button(text=tr("🕒 Vaqtni o'zgartirish", lang), callback_data="pad_edit_time")
    builder.button(text=tr("❌ Bekor qilish", lang), callback_data="pad_cancel")
    builder.adjust(1)
    return builder.as_markup()

def get_passenger_ad_edit_time_keyboard(lang: str = "latin") -> InlineKeyboardMarkup:
    """Vaqtni tanlash uchun tezkor tugmalar."""
    builder = InlineKeyboardBuilder()
    builder.button(text=tr("🔥 Hozir", lang), callback_data="pad_time:hozir")
    builder.button(text=tr("⏱️ +15 daq", lang), callback_data="pad_time:15")
    builder.button(text=tr("⏱️ +30 daq", lang), callback_data="pad_time:30")
    builder.button(text=tr("⏱️ +1 soat", lang), callback_data="pad_time:60")
    builder.adjust(2)
    return builder.as_markup()

def get_passenger_ad_mgmt_keyboard(ad_id: int, lang: str = "latin") -> InlineKeyboardMarkup:
    """Yo'lovchi e'lonini boshqarish — vaqt o'zgartirish va bekor qilish."""
    builder = InlineKeyboardBuilder()
    builder.button(text=tr("🕒 Ketish vaqtini o'zgartirish", lang), callback_data=f"pad_change_time:{ad_id}")
    builder.button(text=tr("❌ E'lonni bekor qilish", lang), callback_data=f"pad_cancel_ad:{ad_id}")
    builder.adjust(1)
    return builder.as_markup()

def get_driver_accept_ad_keyboard(ad_id: int, lang: str = "latin") -> InlineKeyboardMarkup:
    """Haydovchi uchun yo'lovchi e'lonini qabul qilish tugmasi."""
    builder = InlineKeyboardBuilder()
    builder.button(text=tr("✅ Qabul qilish", lang), callback_data=f"driver_accept_ad:{ad_id}")
    builder.adjust(1)
    return builder.as_markup()
