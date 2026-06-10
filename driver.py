# pyrefly: ignore [missing-import]
from aiogram import Router, F
# pyrefly: ignore [missing-import]
from aiogram.types import Message, CallbackQuery
# pyrefly: ignore [missing-import]
from aiogram.fsm.context import FSMContext
# pyrefly: ignore [missing-import]
from sqlalchemy.ext.asyncio import AsyncSession
# pyrefly: ignore [missing-import]
from sqlalchemy import select
from datetime import datetime, timedelta

from app.models import User, Trip, TripStatus, UserRole, UserStatus
from app.bot.states.driver import DriverStates
from app.bot.keyboards import (
    get_main_menu,
    get_route_keyboard,
    get_seats_keyboard,
    get_cars_keyboard,
    get_departure_keyboard,
    get_phone_keyboard,
    get_driver_location_keyboard,
    get_driver_trip_mgmt_keyboard,
    get_cancel_keyboard,
)
from app.redis import redis_service
from app.api.ws_manager import manager
from app.utils.i18n import tr
from app.bot.keyboards import MAIN_MENU_BUTTONS

router = Router(name="driver-router")


async def _get_or_create_user(db: AsyncSession, telegram_id: int, fullname: str) -> User:
    user = await db.get(User, telegram_id)
    if not user:
        user = User(telegram_id=telegram_id, fullname=fullname)
        db.add(user)
        await db.flush()
    return user


@router.message(F.text.in_({"👨‍✈️ Yo'lovchi olaman", "🚗 E'lon berish"}))
async def driver_flow_start(message: Message, state: FSMContext, db: AsyncSession):
    result = await db.execute(select(User).where(User.telegram_id == message.from_user.id))
    user = result.scalar_one_or_none()
    lang = user.language if user else "latin"

    if user and user.status == UserStatus.BANNED:
        await message.answer(tr("Siz bloklangansiz.", lang))
        return

    await state.clear()

    trip = None
    active_trip_id = await redis_service.get_active_trip(message.from_user.id)
    if active_trip_id:
        trip = await db.get(Trip, active_trip_id)
        
    if not trip or trip.status not in [TripStatus.ACTIVE, TripStatus.DEPARTED]:
        # Fallback to DB query if not in redis (e.g. after restart with MemoryStorage)
        result = await db.execute(
            select(Trip)
            .where(Trip.driver_id == message.from_user.id)
            .where(Trip.status.in_([TripStatus.ACTIVE, TripStatus.DEPARTED]))
            .order_by(Trip.id.desc())
            .limit(1)
        )
        trip = result.scalar_one_or_none()
        if trip:
            await redis_service.set_active_trip(message.from_user.id, trip.id)
            
    if trip and trip.status in [TripStatus.ACTIVE, TripStatus.DEPARTED]:
        await message.answer(
            tr(f"Sizda allaqachon faol e'lon bor (Safar #{trip.id}: "
            f"{trip.from_district} ➔ {trip.to_district}).\n"
            f"Yangi e'lon berishdan oldin ushbu safarni boshqaring:", lang),
            reply_markup=get_driver_trip_mgmt_keyboard(trip.id, is_departed=(trip.status == TripStatus.DEPARTED), lang=lang),
        )
        return
        
    await redis_service.clear_active_trip(message.from_user.id)

    # Agar foydalanuvchi allaqachon ro'yxatdan o'tgan bo'lsa (telefon bor)
    if user and user.phone:
        await state.update_data(fullname=user.fullname, phone=user.phone)
        await state.set_state(DriverStates.choosing_route)
        await message.answer(
            tr("Qayerdan qayerga ketasiz? Yo'nalishni tanlang:", lang),
            reply_markup=get_route_keyboard(prefix="route", lang=lang),
            parse_mode="Markdown",
        )
    else:
        await state.set_state(DriverStates.entering_name)
        await message.answer(
            tr("Haydovchi sifatida ro'yxatdan o'tish.\n\n"
            "1-qadam: **Ism va familiyangizni** yozing:", lang),
            reply_markup=get_cancel_keyboard(lang=lang),
            parse_mode="Markdown",
        )


@router.message(DriverStates.entering_name, F.text, lambda msg: msg.text not in MAIN_MENU_BUTTONS)
async def process_driver_name(message: Message, state: FSMContext, db: AsyncSession):
    user = await db.get(User, message.from_user.id)
    lang = user.language if user else "latin"

    name = (message.text or "").strip()
    if len(name) < 2:
        await message.answer(tr("Iltimos, to'liq ism va familiyangizni yozing.", lang))
        return

    letters_only = name.replace(" ", "").replace("'", "").replace("ʻ", "").replace("ʼ", "").replace("-", "")
    if not letters_only.isalpha():
        await message.answer(
            tr("❌ Ism va familiyada faqat harflar bo'lishi kerak.\n\n"
            "Masalan: **Eshmatov Toshmat**", lang),
            parse_mode="Markdown",
        )
        return

    words = name.split()
    for word in words:
        clean = word.replace("'", "").replace("ʻ", "").replace("ʼ", "").replace("-", "")
        if not clean:
            continue
        if not clean[0].isupper() or not clean[1:].islower():
            await message.answer(
                tr("❌ Ism va familiyaning faqat **bosh harfi katta**, qolganlari kichik bo'lishi kerak!\n\n"
                "✅ To'g'ri: **Eshmatov Toshmat**\n"
                "❌ Noto'g'ri: eshmatov toshmat, ESHMATOV TOSHMAT", lang),
                parse_mode="Markdown",
            )
            return

    await state.update_data(fullname=name)
    await state.set_state(DriverStates.sharing_phone)
    await message.answer(
        tr(f"Rahmat, **{name}**!\n\n"
        "2-qadam: **Telefon raqamingizni** yuboring (tugmani bosing):", lang),
        reply_markup=get_phone_keyboard(lang=lang),
        parse_mode="Markdown",
    )


@router.message(DriverStates.sharing_phone, F.contact)
async def process_driver_phone_start(message: Message, state: FSMContext, db: AsyncSession):
    user = await db.get(User, message.from_user.id)
    lang = user.language if user else "latin"
    phone = message.contact.phone_number
    await state.update_data(phone=phone)
    await state.set_state(DriverStates.sharing_location)
    await message.answer(
        tr("3-qadam: **Hozirgi joylashuvingizni** yuboring.\n"
        "Pastdagi 📍 tugmasini bosing (Telegram xaritadan):", lang),
        reply_markup=get_driver_location_keyboard(lang=lang),
        parse_mode="Markdown",
    )


@router.message(DriverStates.sharing_phone, ~F.contact, lambda msg: not msg.text or msg.text not in MAIN_MENU_BUTTONS)
async def process_driver_phone_invalid(message: Message, db: AsyncSession):
    user = await db.get(User, message.from_user.id)
    lang = user.language if user else "latin"
    await message.answer(
        tr("Telefon raqamini yuborish uchun 📱 tugmasini bosing.", lang),
        reply_markup=get_phone_keyboard(lang=lang),
    )


@router.message(DriverStates.sharing_location, F.location)
async def process_driver_location_start(message: Message, state: FSMContext, db: AsyncSession):
    await state.update_data(
        latitude=message.location.latitude,
        longitude=message.location.longitude,
    )

    data = await state.get_data()
    user = await _get_or_create_user(
        db, message.from_user.id, data.get("fullname", message.from_user.full_name or "Haydovchi")
    )
    user.fullname = data["fullname"]
    user.phone = data["phone"]
    user.latitude = data["latitude"]
    user.longitude = data["longitude"]
    user.role = UserRole.DRIVER

    lang = user.language if user else "latin"
    await state.set_state(DriverStates.choosing_route)
    await message.answer(
        tr("✅ Ma'lumotlaringiz qabul qilindi!\n\n"
        "Qayerdan qayerga ketasiz? Yo'nalishni tanlang:", lang),
        reply_markup=get_route_keyboard(prefix="route", lang=lang),
        parse_mode="Markdown",
    )


@router.message(DriverStates.sharing_location, ~F.location)
async def process_driver_location_invalid(message: Message, db: AsyncSession):
    user = await db.get(User, message.from_user.id)
    lang = user.language if user else "latin"
    await message.answer(
        tr("Joylashuvni yuborish uchun 📍 Joylashuv yuborish tugmasini bosing.", lang),
        reply_markup=get_driver_location_keyboard(lang=lang),
    )


@router.callback_query(DriverStates.registering_car, F.data.startswith("car:"))
async def process_car_registration(callback: CallbackQuery, state: FSMContext, db: AsyncSession):
    car_type = callback.data.split(":")[1]
    await state.update_data(car_type=car_type)

    user = await db.get(User, callback.from_user.id)
    if user:
        user.car_type = car_type
        user.role = UserRole.DRIVER

    lang = user.language if user else "latin"
    await state.set_state(DriverStates.choosing_route)
    await callback.message.edit_text(
        tr(f"Avtomobil: **{car_type}** ro'yxatdan o'tdi.\n\n"
        f"Qayerdan qayerga ketasiz? Yo'nalishni tanlang:", lang),
        reply_markup=get_route_keyboard(prefix="route", lang=lang),
        parse_mode="Markdown",
    )
    await callback.answer()


@router.callback_query(DriverStates.choosing_route, F.data.startswith("route:"))
async def process_route(callback: CallbackQuery, state: FSMContext, db: AsyncSession):
    user = await db.get(User, callback.from_user.id)
    lang = user.language if user else "latin"
    route = callback.data.split(":")[1]
    from_district, to_district = route.split("-")
    
    await state.update_data(from_district=from_district, to_district=to_district)
    await state.set_state(DriverStates.choosing_seats)

    await callback.message.edit_text(
        tr(f"Yo'nalish: **{from_district} ➔ {to_district}**\n\n"
        f"Nechta bo'sh joyingiz bor? Tanlang:", lang),
        reply_markup=get_seats_keyboard(prefix="seats", lang=lang),
        parse_mode="Markdown",
    )
    await callback.answer()


@router.callback_query(DriverStates.choosing_seats, F.data.startswith("seats:"))
async def process_seats(callback: CallbackQuery, state: FSMContext, db: AsyncSession):
    user = await db.get(User, callback.from_user.id)
    lang = user.language if user else "latin"
    seats = int(callback.data.split(":")[1])
    await state.update_data(seats=seats)
    await state.set_state(DriverStates.choosing_car)

    data = await state.get_data()
    await callback.message.edit_text(
        tr(f"Yo'nalish: **{data['from_district']} ➔ {data['to_district']}**\n"
        f"Bo'sh joylar: **{seats}** ta\n\n"
        f"Qaysi mashinada yo'lga chiqasiz? Tanlang:", lang),
        reply_markup=get_cars_keyboard(lang=lang),
        parse_mode="Markdown",
    )
    await callback.answer()


@router.callback_query(DriverStates.choosing_car, F.data.startswith("car:"))
async def process_driver_car(callback: CallbackQuery, state: FSMContext, db: AsyncSession):
    user = await db.get(User, callback.from_user.id)
    lang = user.language if user else "latin"
    car_type = callback.data.split(":")[1]
    await state.update_data(car_type=car_type)
    await state.set_state(DriverStates.choosing_departure)

    data = await state.get_data()
    seats = data["seats"]
    await callback.message.edit_text(
        tr(f"Yo'nalish: **{data['from_district']} ➔ {data['to_district']}**\n"
        f"Bo'sh joylar: **{seats}** ta\n"
        f"Mashina: **{car_type}**\n\n"
        f"Qachon yo'lga chiqasiz? Tanlang:", lang),
        reply_markup=get_departure_keyboard(lang=lang),
        parse_mode="Markdown",
    )
    await callback.answer()


@router.callback_query(DriverStates.choosing_departure, F.data.startswith("dep:"))
async def process_departure(callback: CallbackQuery, state: FSMContext, db: AsyncSession):
    dep_choice = callback.data.split(":")[1]

    now = datetime.now()
    if dep_choice == "now":
        dep_time = now
    elif dep_choice == "15":
        dep_time = now + timedelta(minutes=15)
    elif dep_choice == "30":
        dep_time = now + timedelta(minutes=30)
    elif dep_choice == "60":
        dep_time = now + timedelta(hours=1)
    else:
        dep_time = now

    await state.update_data(departure_time=dep_time.isoformat())

    user = await db.get(User, callback.from_user.id)
    lang = user.language if user else "latin"
    data = await state.get_data()
    phone = data.get("phone")
    if not phone:
        await callback.answer(tr("Telefon topilmadi. Qaytadan boshlang.", lang), show_alert=True)
        return

    try:
        await callback.message.delete()
    except Exception:
        pass

    await publish_trip(callback.message, state, db, phone, driver_id=callback.from_user.id)
    await callback.answer()


async def publish_trip(
    message: Message, state: FSMContext, db: AsyncSession, phone: str, driver_id: int
):
    data = await state.get_data()
    from_district = data["from_district"]
    to_district = data["to_district"]
    seats = data["seats"]
    dep_time = datetime.fromisoformat(data["departure_time"])
    fullname = data.get("fullname", "Haydovchi")
    lat = data.get("latitude")
    lon = data.get("longitude")

    user = await _get_or_create_user(db, driver_id, fullname)
    user.fullname = fullname
    user.phone = phone
    user.role = UserRole.DRIVER
    user.is_online = True
    if lat is not None:
        user.latitude = lat
        user.longitude = lon
    if data.get("car_type"):
        user.car_type = data["car_type"]

    car_type = data.get("car_type") or (user.car_type or "Cobalt")

    trip = Trip(
        driver_id=driver_id,
        from_district=from_district,
        to_district=to_district,
        seats_total=seats,
        seats_available=seats,
        car_type=car_type,
        departure_time=dep_time,
        status=TripStatus.ACTIVE,
    )
    db.add(trip)
    await db.flush()

    await redis_service.set_active_trip(user.telegram_id, trip.id)
    await db.commit()

    time_str = dep_time.strftime("%H:%M")
    loc_note = ""
    if lat and lon:
        loc_note = f"\n📍 {tr('Joylashuv', lang)}: https://www.google.com/maps?q={lat},{lon}"

    lang = user.language if user else "latin"
    await message.answer(
        tr(f"🎉 **Safaringiz e'lon qilindi!**\n\n"
        f"👨‍✈️ {user.fullname}\n"
        f"📞 {phone}\n"
        f"📍 Yo'nalish: {from_district} ➔ {to_district}\n"
        f"🚗 {car_type}\n"
        f"💺 {seats} bo'sh joy\n"
        f"🕒 {time_str}"
        f"{loc_note}\n\n"
        f"Yo'lovchilar sizni shu ko'rinishda ko'radi. Buyurtmalar bot orqali keladi.", lang),
        reply_markup=get_main_menu(user.role, is_online=user.is_online, lang=lang),
        parse_mode="Markdown",
    )
    await message.answer(
        tr("Safaringizni boshqarish:", lang),
        reply_markup=get_driver_trip_mgmt_keyboard(trip.id, lang=lang),
    )

    loc_admin = ""
    if lat and lon:
        loc_admin = f", joylashuv: {lat},{lon}"

    await manager.broadcast({
        "event": "trip_created",
        "trip_id": trip.id,
        "message": (
            f"Haydovchi {user.fullname} ({phone}) — "
            f"{from_district} ➔ {to_district}, {car_type}, {seats} joy{loc_admin}"
        ),
        "driver": {
            "fullname": user.fullname,
            "phone": phone,
            "car_type": car_type,
            "latitude": lat,
            "longitude": lon,
            "from_district": from_district,
            "to_district": to_district,
            "seats": seats,
            "departure_time": time_str,
        },
    })

    await state.clear()

@router.message(F.text.in_({"📋 Aktiv e'lonim"}))
async def driver_active_trip(message: Message, db: AsyncSession):
    result = await db.execute(select(User).where(User.telegram_id == message.from_user.id))
    user = result.scalar_one_or_none()
    lang = user.language if user else "latin"
    if user and user.status == UserStatus.BANNED:
        await message.answer(tr("Siz bloklangansiz.", lang))
        return

    trip = None
    active_trip_id = await redis_service.get_active_trip(message.from_user.id)
    if active_trip_id:
        trip = await db.get(Trip, active_trip_id)
        
    if not trip or trip.status not in [TripStatus.ACTIVE, TripStatus.DEPARTED]:
        result = await db.execute(
            select(Trip)
            .where(Trip.driver_id == message.from_user.id)
            .where(Trip.status.in_([TripStatus.ACTIVE, TripStatus.DEPARTED]))
            .order_by(Trip.id.desc())
            .limit(1)
        )
        trip = result.scalar_one_or_none()
        if trip:
            await redis_service.set_active_trip(message.from_user.id, trip.id)

    if trip and trip.status in [TripStatus.ACTIVE, TripStatus.DEPARTED]:
        dep_time = trip.departure_time.strftime("%H:%M")
        price = getattr(trip, 'price', 25000) or 25000
        status_text = tr("Faol", lang) + " 🟢" if trip.status == TripStatus.ACTIVE else tr("Yo'lda", lang) + " 🚗"
        await message.answer(
            tr(f"📋 **Sizning e'loningiz**:\n\n"
            f"🛣️ Yo'nalish: **{trip.from_district} ➔ {trip.to_district}**\n"
            f"🚗 Mashina: **{trip.car_type}**\n"
            f"💺 Joylar: **{trip.seats_available} / {trip.seats_total}** bo'sh joy\n"
            f"🕒 Ketish vaqti: **{dep_time}**\n"
            f"💰 Narxi: **{price:,} so'm**\n", lang)
            + f"⚙️ Status: **{status_text}**\n\n"
            + tr("Safarni boshqarish uchun pastdagi tugmalardan foydalaning:", lang),
            reply_markup=get_driver_trip_mgmt_keyboard(trip.id, is_departed=(trip.status == TripStatus.DEPARTED), lang=lang),
            parse_mode="Markdown",
        )
        return

    await message.answer(
        tr("Sizda hozirda faol e'lon mavjud emas. Yangi e'lon berish uchun **🚗 E'lon berish** tugmasini bosing.", lang),
        parse_mode="Markdown",
    )

@router.message(F.text.regexp(r"^(🟢|🔴) Status"))
async def toggle_driver_status(message: Message, db: AsyncSession):
    user = await db.get(User, message.from_user.id)
    lang = user.language if user else "latin"
    if not user:
        await message.answer(tr("Tizimda xatolik yuz berdi. Ro'yxatdan qayta o'ting.", lang))
        return
    if user.status == UserStatus.BANNED:
        await message.answer(tr("Siz bloklangansiz.", lang))
        return
    if user.role != UserRole.DRIVER:
        await message.answer(tr("Siz haydovchi rolida emassiz. Haydovchi bo'limiga o'ting.", lang))
        return

    user.is_online = not user.is_online
    await db.commit()

    status_str = tr("Aktiv", lang) if user.is_online else tr("Noaktiv", lang)
    emoji = "🟢" if user.is_online else "🔴"
    await message.answer(
        tr(f"{emoji} Statusingiz muvaffaqiyatli o'zgartirildi: **{status_str}**\n\n"
        f"Aktiv holatda yo'lovchilar buyurtma yuborishlari mumkin.", lang),
        reply_markup=get_main_menu(user.role, is_online=user.is_online, lang=lang),
        parse_mode="Markdown"
    )
