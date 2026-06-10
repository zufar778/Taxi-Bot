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

from app.models import (
    User, Trip, Order, PassengerSearch, SearchResult,
    TripStatus, OrderStatus, UserStatus, Rating,
)
from app.bot.states.passenger import PassengerStates
from app.bot.keyboards import (
    get_main_menu,
    get_districts_keyboard,
    get_seats_keyboard,
    get_cars_keyboard,
    get_phone_keyboard,
    get_location_keyboard,
    get_driver_order_decision_keyboard,
    get_gender_count_keyboard,
    get_route_keyboard,
)
from app.bot.handlers.passenger_ad import format_phone
from app.api.ws_manager import manager
from app.redis import redis_service
from app.utils.i18n import tr

router = Router(name="passenger-router")

DEFAULT_PRICE = 25_000


def format_price(amount: int = DEFAULT_PRICE, lang: str = "latin") -> str:
    return f"{amount:,}".replace(",", " ") + " " + tr("so'm", lang)


def no_availability_message(from_d: str, to_d: str, car_type: str, seats_count: int, lang: str = "latin") -> str:
    return tr(
        f"Afsuski, {from_d} → {to_d} yo'nalishida "
        f"{car_type} mashinasida {seats_count} kishilik uchun bo'sh joy topilmadi.",
        lang,
    )


async def broadcast_passenger_event(
    event: str,
    message: str,
    *,
    order: Order | None = None,
    trip: Trip | None = None,
    passenger: User | None = None,
    extra: dict | None = None,
) -> None:
    payload: dict = {"event": event, "message": message}
    if order and trip:
        payload["order"] = {
            "id": order.id,
            "passenger_id": order.passenger_id,
            "passenger_name": passenger.fullname if passenger else None,
            "passenger_phone": order.passenger_phone,
            "trip_id": order.trip_id,
            "from_district": trip.from_district,
            "to_district": trip.to_district,
            "car_type": trip.car_type,
            "seats_count": order.seats_count,
            "latitude": order.latitude,
            "longitude": order.longitude,
            "status": order.status.value,
        }
    if extra:
        payload.update(extra)
    await manager.broadcast(payload)


def build_trip_card_text(trip: Trip, driver: User | None, rating_text: str = "", lang: str = "latin") -> str:
    dep_time = trip.departure_time.strftime("%H:%M")
    dep_naive = trip.departure_time.replace(tzinfo=None) if trip.departure_time.tzinfo else trip.departure_time
    now = datetime.now()
    if dep_naive <= now + timedelta(minutes=15):
        time_str = tr("Hozir", lang)
    else:
        time_str = dep_time

    driver_name = driver.fullname if driver else tr("Haydovchi", lang)
    price = getattr(trip, 'price', DEFAULT_PRICE) or DEFAULT_PRICE

    urgent_label = ""
    if dep_naive <= now + timedelta(minutes=30):
        urgent_label = tr("🔥 **TEZ KETYAPTI!**\n\n", lang)

    rating_line = f"{rating_text}\n" if rating_text else ""
    car_number = driver.car_number if driver and driver.car_number else tr("Kiritilmagan", lang)

    return tr(
        f"{urgent_label}"
        f"👤 {driver_name}\n"
        f"{rating_line}"
        f"📍 {trip.from_district} ➔ {trip.to_district}\n"
        f"👥 {trip.seats_available} joy\n"
        f"🚗 Mashina: {trip.car_type}\n"
        f"🔢 Raqami: {car_number}\n"
        f"💰 Narxi: {format_price(price, lang)}\n"
        f"🕒 {time_str}",
        lang,
    )


def build_trip_card_keyboard(trip_id: int, lang: str = "latin"):
    # pyrefly: ignore [missing-import]
    from aiogram.utils.keyboard import InlineKeyboardBuilder

    builder = InlineKeyboardBuilder()
    builder.button(text=tr("📞 Bog'lanish", lang), callback_data=f"show_phone:{trip_id}")
    builder.button(text=tr("✅ Joy olish", lang), callback_data=f"book_trip:{trip_id}")
    builder.button(text=tr("📍 Location yuborish", lang), callback_data=f"send_loc_trigger:{trip_id}")
    builder.adjust(2, 1)
    return builder.as_markup()


async def show_matching_trips(
    message: Message,
    state: FSMContext,
    db: AsyncSession,
    *,
    passenger_id: int,
) -> None:
    passenger = await db.get(User, passenger_id)
    role = passenger.role if passenger else None
    lang = passenger.language if passenger else "latin"

    data = await state.get_data()
    seats_count = data["seats_count"]
    male_count = data.get("male_count", 0)
    female_count = data.get("female_count", 0)
    car_type = data["car_type"]
    from_d = data["from_district"]
    to_d = data["to_district"]

    if car_type == "Farqi yo'q":
        query = (
            select(Trip)
            .join(User, Trip.driver_id == User.telegram_id)
            .where(
                Trip.from_district == from_d,
                Trip.to_district == to_d,
                Trip.status == TripStatus.ACTIVE,
                Trip.seats_available >= seats_count,
                User.is_online == True,
            )
            .order_by(Trip.departure_time)
        )
    else:
        query = (
            select(Trip)
            .join(User, Trip.driver_id == User.telegram_id)
            .where(
                Trip.from_district == from_d,
                Trip.to_district == to_d,
                Trip.car_type.ilike(car_type),
                Trip.status == TripStatus.ACTIVE,
                Trip.seats_available >= seats_count,
                User.is_online == True,
            )
            .order_by(Trip.departure_time)
        )
    result = await db.execute(query)
    trips = result.scalars().all()

    if not trips:
        # Agar yo'lovchi so'ragan aniq mashinada joy bo'lmasa, ushbu yo'nalishdagi boshqa barcha faol mashinalarni izlaymiz
        if car_type != "Farqi yo'q":
            query_any = (
                select(Trip)
                .join(User, Trip.driver_id == User.telegram_id)
                .where(
                    Trip.from_district == from_d,
                    Trip.to_district == to_d,
                    Trip.status == TripStatus.ACTIVE,
                    Trip.seats_available >= seats_count,
                    User.is_online == True,
                )
                .order_by(Trip.departure_time)
            )
            result_any = await db.execute(query_any)
            trips_any = result_any.scalars().all()
            
            if trips_any:
                await state.set_state(PassengerStates.selecting_trip)
                for i, trip in enumerate(trips_any):
                    driver = await db.get(User, trip.driver_id)
                    
                    # Reyting hisoblash
                    # pyrefly: ignore [missing-import]
                    from sqlalchemy import func
                    rating_result = await db.execute(
                        select(func.avg(Rating.score), func.count(Rating.id)).where(Rating.driver_id == trip.driver_id)
                    )
                    avg_score, total_ratings = rating_result.one()
                    if total_ratings and total_ratings > 0:
                        rating_text = tr(f"⭐️ Reyting: {avg_score:.1f} ({total_ratings} ta baho)", lang)
                    else:
                        rating_text = tr("⭐️ Reyting: Hali baholanmagan", lang)

                    text = build_trip_card_text(trip, driver, rating_text)
                    if i == 0:
                        header = tr(
                            f"⚠️ **{car_type}** mashinasida bo'sh joy topilmadi.\n\n"
                            f"Lekin **{from_d} ➔ {to_d}** yo'nalishida boshqa mashinalar topildi ({len(trips_any)} ta):\n\n"
                            f"〰️〰️〰️〰️〰️〰️〰️〰️〰️〰️\n",
                            lang,
                        )
                        text = header + text

                    if driver and driver.car_photo_id:
                        await message.answer_photo(
                            photo=driver.car_photo_id,
                            caption=text,
                            reply_markup=build_trip_card_keyboard(trip.id),
                            parse_mode="Markdown"
                        )
                    else:
                        await message.answer(
                            text,
                            reply_markup=build_trip_card_keyboard(trip.id),
                            parse_mode="Markdown"
                        )
                return
        search = PassengerSearch(
            passenger_id=passenger_id,
            from_district=from_d,
            to_district=to_d,
            seats_count=seats_count,
            male_count=male_count,
            female_count=female_count,
            car_type=car_type,
            result=SearchResult.NO_AVAILABILITY,
        )
        db.add(search)
        await db.flush()

        p_name = passenger.fullname if passenger else (message.from_user.full_name or "Yo'lovchi")
        await broadcast_passenger_event(
            "search_no_availability",
            no_availability_message(from_d, to_d, car_type, seats_count, lang),
            extra={
                "record_type": "search",
                "search_id": search.id,
                "passenger_name": p_name,
                "passenger_id": passenger_id,
                "passenger_phone": passenger.phone if passenger else None,
                "from_district": from_d,
                "to_district": to_d,
                "car_type": car_type,
                "seats_count": seats_count,
                "status": SearchResult.NO_AVAILABILITY.value,
            },
        )

        await message.answer(
            no_availability_message(from_d, to_d, car_type, seats_count, lang),
            reply_markup=get_main_menu(role, lang=lang),
        )
        await state.clear()
        return

    await state.set_state(PassengerStates.selecting_trip)
    for i, trip in enumerate(trips):
        driver = await db.get(User, trip.driver_id)
        
        # Reyting hisoblash
        # pyrefly: ignore [missing-import]
        from sqlalchemy import func
        rating_result = await db.execute(
            select(func.avg(Rating.score), func.count(Rating.id)).where(Rating.driver_id == trip.driver_id)
        )
        avg_score, total_ratings = rating_result.one()
        if total_ratings and total_ratings > 0:
            rating_text = tr(f"⭐️ Reyting: {avg_score:.1f} ({total_ratings} ta baho)", lang)
        else:
            rating_text = tr("⭐️ Reyting: Hali baholanmagan", lang)

        text = build_trip_card_text(trip, driver, rating_text)

        if i == 0:
            header = tr(
                f"✅ **{car_type}** — {from_d} ➔ {to_d}\n"
                f"Topilgan taksilar ({len(trips)} ta):\n\n"
                f"〰️〰️〰️〰️〰️〰️〰️〰️〰️〰️\n",
                lang,
            )
            text = header + text

        if driver and driver.car_photo_id:
            await message.answer_photo(
                photo=driver.car_photo_id,
                caption=text,
                reply_markup=build_trip_card_keyboard(trip.id),
                parse_mode="Markdown",
            )
        else:
            await message.answer(
                text,
                reply_markup=build_trip_card_keyboard(trip.id),
                parse_mode="Markdown",
            )


@router.message(F.text.in_({"🚕 Taxi kerak", "🚖 POPUTI TOPISH", "🚕 Такси керак", "🚖 ПОПУТИ ТОПИШ", "🚖 POPUTI TOPISh"}))
async def taxi_req_start(message: Message, state: FSMContext, db: AsyncSession):
    result = await db.execute(select(User).where(User.telegram_id == message.from_user.id))
    user = result.scalar_one_or_none()
    lang = user.language if user else "latin"
    if user and user.status == UserStatus.BANNED:
        await message.answer(tr("Siz bloklangansiz.", lang))
        return

    if user:
        user.fullname = message.from_user.full_name or user.fullname
    else:
        user = User(
            telegram_id=message.from_user.id,
            fullname=message.from_user.full_name or "Yo'lovchi",
        )
        db.add(user)

    await state.clear()
    is_poputi = message.text in {"🚖 POPUTI TOPISH", "🚖 ПОПУТИ ТОПИШ", "🚖 POPUTI TOPISh"}
    await state.update_data(is_poputi=is_poputi)
    await state.set_state(PassengerStates.choosing_route)
    await message.answer(
        tr("Qayerdan qayerga ketasiz? Yo'nalishni tanlang:", lang),
        reply_markup=get_route_keyboard(prefix="search_route", lang=lang),
    )


@router.callback_query(PassengerStates.choosing_route, F.data.startswith("search_route:"))
async def process_search_route(callback: CallbackQuery, state: FSMContext, db: AsyncSession):
    user = await db.get(User, callback.from_user.id)
    lang = user.language if user else "latin"
    route = callback.data.split(":", 1)[1]
    from_d, to_d = route.split("-", 1)
    await state.update_data(from_district=from_d, to_district=to_d)

    await state.set_state(PassengerStates.choosing_seats)
    await callback.message.edit_text(
        tr(f"Yo'nalish: **{from_d} → {to_d}**\n\n"
        f"Nechta kishi bor? Tanlang:", lang),
        reply_markup=get_seats_keyboard(prefix="seats", lang=lang),
        parse_mode="Markdown",
    )
    await callback.answer()




@router.callback_query(PassengerStates.choosing_seats, F.data.startswith("seats:"))
async def process_seats(callback: CallbackQuery, state: FSMContext, db: AsyncSession):
    user = await db.get(User, callback.from_user.id)
    lang = user.language if user else "latin"
    seats_count = int(callback.data.split(":")[1])
    await state.update_data(seats_count=seats_count)

    data = await state.get_data()
    from_d = data['from_district']
    to_d = data['to_district']

    # Check available cars
    query = (
        select(Trip.car_type)
        .join(User, Trip.driver_id == User.telegram_id)
        .where(
            Trip.from_district == from_d,
            Trip.to_district == to_d,
            Trip.status == TripStatus.ACTIVE,
            Trip.seats_available >= seats_count,
            User.is_online == True,
        )
        .distinct()
    )
    result = await db.execute(query)
    available_cars = list(result.scalars().all())

    if not available_cars:
        await callback.message.edit_text(
            tr(f"Afsuski, **{from_d} → {to_d}** yo'nalishida {seats_count} kishilik bo'sh joyi bor mashinalar topilmadi.", lang),
            parse_mode="Markdown"
        )
        passenger = await db.get(User, callback.from_user.id)
        role = passenger.role if passenger else None
        await callback.message.answer(
            tr("Iltimos, boshqa yo'nalish yoki kamroq joy tanlab ko'ring.", lang),
            reply_markup=get_main_menu(role, lang=lang)
        )
        await state.clear()
        await callback.answer()
        return

    await state.set_state(PassengerStates.choosing_car)
    await callback.message.edit_text(
        tr(f"Yo'nalish: **{from_d} → {to_d}**\n"
        f"Bo'sh joylar: **{seats_count}** ta\n\n"
        f"Qaysi mashinada ketasiz? Tanlang:", lang),
        reply_markup=get_cars_keyboard(prefix="p_car", available_cars=available_cars, lang=lang),
        parse_mode="Markdown",
    )
    await callback.answer()


@router.callback_query(PassengerStates.choosing_car, F.data.startswith("p_car:"))
async def process_car_selection(callback: CallbackQuery, state: FSMContext, db: AsyncSession):
    _, car_type = callback.data.split(":", 1)
    await state.update_data(car_type=car_type)
    await callback.answer()

    user = await db.get(User, callback.from_user.id)
    lang = user.language if user else "latin"
    try:
        await callback.message.edit_text(tr("🔍 Bo'sh joylar qidirilmoqda...", lang))
    except Exception:
        pass

    await show_matching_trips(
        callback.message, state, db, passenger_id=callback.from_user.id
    )


@router.callback_query(F.data.startswith("show_phone:"))
async def process_show_phone(callback: CallbackQuery, db: AsyncSession):
    user = await db.get(User, callback.from_user.id)
    lang = user.language if user else "latin"
    trip_id = int(callback.data.split(":")[1])
    trip = await db.get(Trip, trip_id)
    if not trip:
        await callback.answer(tr("Safar topilmadi.", lang), show_alert=True)
        return
    driver = await db.get(User, trip.driver_id)
    phone_str = driver.phone if (driver and driver.phone) else tr("Kiritilmagan", lang)

    await callback.answer()
    await callback.message.answer(
        tr(f"📞 **Haydovchi telefon raqami**:\n\n"
        f"`{phone_str}`\n\n"
        f"☝️ _Nusxa olish uchun telefon raqami ustiga bosing._", lang),
        parse_mode="Markdown",
    )


@router.callback_query(F.data.startswith("book_trip:"))
async def process_booking_confirm(callback: CallbackQuery, state: FSMContext, db: AsyncSession):
    passenger = await db.get(User, callback.from_user.id)
    lang = passenger.language if passenger else "latin"
    trip_id = int(callback.data.split(":")[1])
    trip = await db.get(Trip, trip_id)
    if not trip or trip.status != TripStatus.ACTIVE:
        await callback.answer(tr("Safar topilmadi yoki bekor qilingan.", lang), show_alert=True)
        return

    driver = await db.get(User, trip.driver_id)
    if not driver or not driver.is_online:
        await callback.answer(tr("Xatolik: Haydovchi hozirda noaktiv holatda.", lang), show_alert=True)
        return

    data = await state.get_data()
    await state.update_data(trip_id=trip_id, location_only=False)
    if "seats_count" not in data:
        await state.update_data(seats_count=1)

    if passenger and passenger.phone:
        await state.update_data(phone=passenger.phone)
        await state.set_state(PassengerStates.sharing_location)
        try:
            await callback.message.delete()
        except Exception:
            pass
        await callback.message.answer(
            tr("Joy olish uchun lokatsiyangizni yuboring:", lang),
            reply_markup=get_location_keyboard(lang=lang),
        )
    else:
        await state.set_state(PassengerStates.sharing_phone)
        try:
            await callback.message.delete()
        except Exception:
            pass
        await callback.message.answer(
            tr("Buyurtma berish uchun telefon raqamingizni yuboring:", lang),
            reply_markup=get_phone_keyboard(lang=lang),
        )
    await callback.answer()


@router.callback_query(F.data.startswith("send_loc_trigger:"))
async def process_send_loc_trigger(callback: CallbackQuery, state: FSMContext, db: AsyncSession):
    passenger = await db.get(User, callback.from_user.id)
    lang = passenger.language if passenger else "latin"
    trip_id = int(callback.data.split(":")[1])
    trip = await db.get(Trip, trip_id)
    if not trip or trip.status != TripStatus.ACTIVE:
        await callback.answer(tr("Safar topilmadi yoki bekor qilingan.", lang), show_alert=True)
        return

    driver = await db.get(User, trip.driver_id)
    if not driver or not driver.is_online:
        await callback.answer(tr("Xatolik: Haydovchi hozirda noaktiv holatda.", lang), show_alert=True)
        return

    data = await state.get_data()
    await state.update_data(trip_id=trip_id, location_only=True)
    if "seats_count" not in data:
        await state.update_data(seats_count=1)

    if passenger and passenger.phone:
        await state.update_data(phone=passenger.phone)
        await state.set_state(PassengerStates.sharing_location)
        try:
            await callback.message.delete()
        except Exception:
            pass
        await callback.message.answer(
            tr("Haydovchiga joylashuvingizni yuboring.\n"
            "Pastdagi **📍 Joylashuv yuborish** tugmasini bosing (Telegram xarita):", lang),
            reply_markup=get_location_keyboard(lang=lang),
            parse_mode="Markdown",
        )
    else:
        await state.set_state(PassengerStates.sharing_phone)
        try:
            await callback.message.delete()
        except Exception:
            pass
        await callback.message.answer(
            tr("Joylashuv yuborish uchun avval telefon raqamingizni yuboring:", lang),
            reply_markup=get_phone_keyboard(lang=lang),
        )
    await callback.answer()


@router.message(PassengerStates.sharing_phone, F.contact)
async def process_passenger_phone(message: Message, state: FSMContext, db: AsyncSession):
    phone = message.contact.phone_number
    await state.update_data(phone=phone)

    passenger = await db.get(User, message.from_user.id)
    lang = passenger.language if passenger else "latin"
    if passenger:
        passenger.phone = phone

    await state.set_state(PassengerStates.sharing_location)
    data = await state.get_data()
    if data.get("location_only"):
        await message.answer(
            tr("Rahmat! Endi **📍 Joylashuv yuborish** tugmasini bosing:", lang),
            reply_markup=get_location_keyboard(lang=lang),
            parse_mode="Markdown",
        )
    else:
        await message.answer(
            tr("Joy olish uchun lokatsiyangizni yuboring:", lang),
            reply_markup=get_location_keyboard(lang=lang),
        )


@router.message(PassengerStates.sharing_location, F.location)
async def process_passenger_location(message: Message, state: FSMContext, db: AsyncSession):
    await _finalize_passenger_action(message, state, db, lat=message.location.latitude, lon=message.location.longitude)





async def _finalize_passenger_action(
    message: Message,
    state: FSMContext,
    db: AsyncSession,
    *,
    lat: float | None,
    lon: float | None,
) -> None:
    data = await state.get_data()
    trip_id = data["trip_id"]
    phone = data["phone"]
    location_only = data.get("location_only", False)
    seats_count = data.get("seats_count", 1)

    male_count = data.get("male_count", 0)
    female_count = data.get("female_count", 0)

    passenger = await db.get(User, message.from_user.id)
    role = passenger.role if passenger else None
    lang = passenger.language if passenger else "latin"

    trip = await db.get(Trip, trip_id)
    if not trip or trip.status != TripStatus.ACTIVE:
        await message.answer(
            tr("Xatolik: safar topilmadi yoki bekor qilingan.", lang),
            reply_markup=get_main_menu(role, lang=lang),
        )
        await state.clear()
        return

    driver = await db.get(User, trip.driver_id)
    if not driver or not driver.is_online:
        await message.answer(
            tr("Xatolik: Haydovchi hozirda noaktiv holatda. Boshqa safar tanlang.", lang),
            reply_markup=get_main_menu(role, lang=lang),
        )
        await state.clear()
        return
    if not passenger:
        passenger = User(
            telegram_id=message.from_user.id,
            fullname=message.from_user.full_name or "Yo'lovchi",
            phone=phone,
        )
        db.add(passenger)
    else:
        passenger.fullname = message.from_user.full_name or passenger.fullname
        passenger.phone = phone

    passenger_name = passenger.fullname

    if location_only:
        await _notify_driver_location(message, trip, driver, passenger_name, phone, lat, lon)
        await broadcast_passenger_event(
            "location_shared",
            f"{passenger_name} haydovchiga joylashuv yubordi ({trip.from_district} → {trip.to_district}).",
            extra={
                "passenger_name": passenger_name,
                "passenger_phone": phone,
                "from_district": trip.from_district,
                "to_district": trip.to_district,
                "car_type": trip.car_type,
                "trip_id": trip_id,
                "latitude": lat,
                "longitude": lon,
            },
        )
        await message.answer(
            tr("📍 Joylashuvingiz haydovchiga yuborildi!", lang),
            reply_markup=get_main_menu(role, lang=lang),
        )
        await state.clear()
        return

    if trip.seats_available < seats_count:
        await message.answer(
            tr("Xatolik: joylar allaqachon band qilingan.", lang),
            reply_markup=get_main_menu(role, lang=lang),
        )
        await state.clear()
        return

    trip.seats_available -= seats_count
    order = Order(
        passenger_id=message.from_user.id,
        trip_id=trip_id,
        seats_count=seats_count,
        male_count=male_count,
        female_count=female_count,
        passenger_phone=phone,
        latitude=lat,
        longitude=lon,
        status=OrderStatus.PENDING,
    )
    db.add(order)
    await db.flush()

    await _notify_driver_booking(message, trip, driver, passenger_name, phone, seats_count, lat, lon, order, male_count, female_count)
    await broadcast_passenger_event(
        "order_created",
        f"{passenger_name} — {trip.from_district} → {trip.to_district}, {seats_count} joy band qildi.",
        order=order,
        trip=trip,
        passenger=passenger,
    )

    price = getattr(trip, 'price', DEFAULT_PRICE) or DEFAULT_PRICE
    car_number = driver.car_number if driver and driver.car_number else tr("Kiritilmagan", lang)
    response_text = tr(
        f"🎉 **Buyurtmangiz yuborildi!**\n\n"
        f"Haydovchi tasdiqlashini kuting...\n\n"
        f"👤 Haydovchi: {driver.fullname if driver else '—'}\n"
        f"📞 Tel: {driver.phone if driver else '—'}\n"
        f"🚗 Mashina: {trip.car_type}\n"
        f"🔢 Raqami: {car_number}\n"
        f"⏱️ Ketish: {trip.departure_time.strftime('%H:%M')}\n"
        f"💰 Narx: {format_price(price, lang)}\n\n"
        f"Haydovchi bilan bog'laning.",
        lang,
    )

    if driver and driver.car_photo_id:
        await message.answer_photo(
            photo=driver.car_photo_id,
            caption=response_text,
            reply_markup=get_main_menu(role, lang=lang),
            parse_mode="Markdown",
        )
    else:
        await message.answer(
            response_text,
            reply_markup=get_main_menu(role, lang=lang),
            parse_mode="Markdown",
        )
    await state.clear()


async def _notify_driver_location(
    message: Message,
    trip: Trip,
    driver: User | None,
    passenger_name: str,
    phone: str,
    lat: float | None,
    lon: float | None,
) -> None:
    if not driver:
        return
    lang = driver.language if driver else "latin"
    text = tr(
        f"📍 **Yo'lovchi joylashuvi**\n\n"
        f"👤 Ism: {passenger_name}\n"
        f"📞 Tel: {phone}\n"
        f"🛣️ Yo'nalish: {trip.from_district} → {trip.to_district}\n"
        f"🚗 Mashina: {trip.car_type}",
        lang,
    )
    try:
        await message.bot.send_message(chat_id=trip.driver_id, text=text, parse_mode="Markdown")
        if lat is not None and lon is not None:
            await message.bot.send_location(chat_id=trip.driver_id, latitude=lat, longitude=lon)
    except Exception:
        pass


async def _notify_driver_booking(
    message: Message,
    trip: Trip,
    driver: User | None,
    passenger_name: str,
    phone: str,
    seats_count: int,
    lat: float | None,
    lon: float | None,
    order: Order | None = None,
    male_count: int = 0,
    female_count: int = 0,
) -> None:
    if not driver:
        return
    lang = driver.language if driver else "latin"
    loc_note = tr("Yuborildi (pastda xarita)", lang) if lat else tr("Yuborilmadi", lang)

    gender_info = ""
    if male_count > 0 or female_count > 0:
        gender_info = tr(f"\n👨 Erkaklar: {male_count}\n👩 Ayollar: {female_count}", lang)

    text = tr(
        f"🔔 **Yangi buyurtma!**\n\n"
        f"👤 Ism: {passenger_name}\n"
        f"📞 Tel: {phone}\n"
        f"🎫 Joylar: {seats_count} ta{gender_info}\n"
        f"🛣️ {trip.from_district} → {trip.to_district}\n"
        f"📍 Lokatsiya: {loc_note}",
        lang,
    )
    try:
        await message.bot.send_message(chat_id=trip.driver_id, text=text, parse_mode="Markdown")
        if lat is not None and lon is not None:
            await message.bot.send_location(chat_id=trip.driver_id, latitude=lat, longitude=lon)
        if order:
            await message.bot.send_message(
                chat_id=trip.driver_id,
                text=tr("Buyurtmani qabul qilasizmi?", lang),
                reply_markup=get_driver_order_decision_keyboard(order.id, lang=lang),
            )
    except Exception:
        pass


# ─── YO'LOVCHI LOKATSIYANI YANGILASH ──────────────────────────────────

@router.callback_query(F.data.startswith("passenger_action:update_loc:"))
async def passenger_update_loc_trigger(callback: CallbackQuery, state: FSMContext, db: AsyncSession):
    """Yo'lovchi buyurtma lokatsiyasini yangilamoqchi."""
    user = await db.get(User, callback.from_user.id)
    lang = user.language if user else "latin"
    order_id = int(callback.data.split(":")[2])
    order = await db.get(Order, order_id)
    if not order or order.passenger_id != callback.from_user.id:
        await callback.answer(tr("Buyurtma topilmadi.", lang), show_alert=True)
        return
    if order.status not in [OrderStatus.PENDING, OrderStatus.CONFIRMED]:
        await callback.answer(tr("Buyurtma endi faol emas.", lang), show_alert=True)
        return

    await state.update_data(updating_order_id=order_id)
    await state.set_state(PassengerStates.updating_location)
    await callback.answer()
    await callback.message.answer(
        tr("📍 Yangi joylashuvingizni yuboring:\n"
        "Pastdagi **📍 Joylashuv yuborish** tugmasini bosing.", lang),
        reply_markup=get_location_keyboard(lang=lang),
        parse_mode="Markdown",
    )


@router.message(PassengerStates.updating_location, F.location)
async def passenger_update_loc_receive(message: Message, state: FSMContext, db: AsyncSession):
    """Yangilangan joylashuvni saqlash va haydovchiga yuborish."""
    data = await state.get_data()
    order_id = data.get("updating_order_id")
    if not order_id:
        await state.clear()
        return

    order = await db.get(Order, order_id)
    passenger = await db.get(User, message.from_user.id)
    lang = passenger.language if passenger else "latin"
    if not order:
        await message.answer(tr("Buyurtma topilmadi.", lang))
        await state.clear()
        return

    order.latitude = message.location.latitude
    order.longitude = message.location.longitude
    await db.commit()

    trip = await db.get(Trip, order.trip_id)
    role = passenger.role if passenger else None
    p_name = passenger.fullname if passenger else message.from_user.full_name or tr("Yo'lovchi", lang)

    if trip:
        driver = await db.get(User, trip.driver_id)
        d_lang = driver.language if driver else "latin"
        try:
            await message.bot.send_message(
                chat_id=trip.driver_id,
                text=tr(
                    f"📍 **Yo'lovchi lokatsiyani yangiladi**\n\n"
                    f"👤 {p_name}\n"
                    f"📞 {order.passenger_phone}\n"
                    f"🛣️ {trip.from_district} → {trip.to_district}",
                    d_lang,
                ),
                parse_mode="Markdown",
            )
            await message.bot.send_location(
                chat_id=trip.driver_id,
                latitude=message.location.latitude,
                longitude=message.location.longitude,
            )
        except Exception:
            pass

    await message.answer(
        tr("✅ Joylashuvingiz yangilandi va haydovchiga yuborildi!", lang),
        reply_markup=get_main_menu(role, lang=lang),
    )
    await state.clear()


@router.callback_query(F.data.startswith("rate:"))
async def process_rating(callback: CallbackQuery, db: AsyncSession):
    passenger = await db.get(User, callback.from_user.id)
    lang = passenger.language if passenger else "latin"
    _, trip_id, driver_id, score = callback.data.split(":")
    trip_id = int(trip_id)
    driver_id = int(driver_id)
    score = int(score)
    passenger_id = callback.from_user.id

    # Check if rating already exists to prevent duplicate ratings
    query = select(Rating).where(
        Rating.trip_id == trip_id,
        Rating.passenger_id == passenger_id,
        Rating.driver_id == driver_id
    )
    result = await db.execute(query)
    existing_rating = result.scalar_one_or_none()

    if existing_rating:
        await callback.answer(tr("Siz bu safar uchun allaqachon baho bergansiz!", lang), show_alert=True)
        try:
            await callback.message.edit_reply_markup(reply_markup=None)
        except Exception:
            pass
        return

    # Create new rating
    rating = Rating(
        passenger_id=passenger_id,
        driver_id=driver_id,
        trip_id=trip_id,
        score=score
    )
    db.add(rating)
    await db.commit()

    # Notify passenger
    try:
        await callback.message.edit_text(
            tr(f"Rahmat! Siz haydovchiga {'⭐'*score} baho berdingiz.", lang)
        )
    except Exception:
        await callback.answer(tr("Baho qabul qilindi!", lang))

    try:
        driver = await db.get(User, driver_id)
        d_lang = driver.language if driver else "latin"
        passenger_name = callback.from_user.full_name
        await callback.message.bot.send_message(
            chat_id=driver_id,
            text=tr(
                f"⭐️ **Yangi baho!**\n\n"
                f"Safar #{trip_id} bo'yicha yo'lovchi {passenger_name} sizga {'⭐'*score} baho berdi.",
                d_lang,
            ),
        )
    except Exception:
        pass
