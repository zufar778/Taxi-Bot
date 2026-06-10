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
from datetime import datetime

from app.models import User, UserRole, UserStatus, PassengerAd, PassengerAdStatus
from app.bot.states.passenger_ad import PassengerAdStates
from app.bot.keyboards import (
    get_main_menu,
    get_phone_keyboard,
)
from app.bot.keyboards.inline import (
    get_route_keyboard,
    get_people_count_keyboard,
    get_passenger_ad_confirm_keyboard,
    get_passenger_ad_mgmt_keyboard,
    get_driver_accept_ad_keyboard,
)
from app.api.ws_manager import manager
from app.bot.keyboards import MAIN_MENU_BUTTONS
from app.utils.i18n import tr

router = Router(name="passenger-ad-router")


def format_phone(phone: str | None, lang: str = "latin") -> str:
    if not phone or phone == "Kiritilmagan":
        return tr("Kiritilmagan", lang)
    phone = phone.strip()
    if not phone.startswith("+"):
        phone = f"+{phone}"
    return phone


def build_ad_text(ad: PassengerAd, passenger: User | None = None, lang: str = "latin") -> str:
    name = passenger.fullname if passenger else tr("Yo'lovchi", lang)
    phone = format_phone(passenger.phone if passenger else None, lang)
    return tr(
        f"🙋‍♂️ **Yo'lovchi e'loni**\n\n"
        f"👤 Ism: {name}\n"
        f"📞 Tel: {phone}\n"
        f"📍 Yo'nalish: {ad.from_district} → {ad.to_district}\n"
        f"👥 Odamlar soni: {ad.seats_count} ta\n"
        f"🕒 Ketish vaqti: {ad.departure_time}\n",
        lang,
    )


@router.message(F.text.in_({"🙋‍♂️ Yo'lovchi e'loni"}))
async def passenger_ad_start(message: Message, state: FSMContext, db: AsyncSession):
    result = await db.execute(select(User).where(User.telegram_id == message.from_user.id))
    user = result.scalar_one_or_none()
    lang = user.language if user else "latin"

    if user and user.status == UserStatus.BANNED:
        await message.answer(tr("Siz bloklangansiz.", lang))
        return

    existing = await db.execute(
        select(PassengerAd)
        .where(
            PassengerAd.passenger_id == message.from_user.id,
            PassengerAd.status == PassengerAdStatus.ACTIVE,
        )
    )
    active_ad = existing.scalar_one_or_none()
    if active_ad:
        passenger = await db.get(User, active_ad.passenger_id)
        await message.answer(
            build_ad_text(active_ad, passenger, lang)
            + tr("\n⚠️ Sizda allaqachon faol e'lon bor!", lang),
            reply_markup=get_passenger_ad_mgmt_keyboard(active_ad.id, lang=lang),
            parse_mode="Markdown",
        )
        return

    await state.clear()
    await state.set_state(PassengerAdStates.choosing_route)
    await message.answer(
        tr("📍 Qayerdan qayerga ketasiz? Yo'nalishni tanlang:", lang),
        reply_markup=get_route_keyboard(lang=lang),
    )


@router.callback_query(PassengerAdStates.choosing_route, F.data.startswith("pad_route:"))
async def process_route(callback: CallbackQuery, state: FSMContext, db: AsyncSession):
    user = await db.get(User, callback.from_user.id)
    lang = user.language if user else "latin"
    route = callback.data.split(":", 1)[1]
    from_d, to_d = route.split("-", 1)
    await state.update_data(from_district=from_d, to_district=to_d)

    if user and user.fullname and user.phone:
        await state.update_data(fullname=user.fullname, phone=user.phone)
        await state.set_state(PassengerAdStates.choosing_people_count)
        await callback.message.edit_text(
            tr(f"📍 Yo'nalish: **{from_d} → {to_d}**\n\n"
            f"👥 Nechta odam ketasiz? Tanlang:", lang),
            reply_markup=get_people_count_keyboard(lang=lang),
            parse_mode="Markdown",
        )
    else:
        await state.set_state(PassengerAdStates.entering_name)
        await callback.message.edit_text(
            tr(f"📍 Yo'nalish: **{from_d} → {to_d}**\n\n"
            f"👤 Ism va familiyangizni yozing:", lang),
            parse_mode="Markdown",
        )
    await callback.answer()


@router.message(PassengerAdStates.entering_name, F.text, lambda msg: msg.text not in MAIN_MENU_BUTTONS)
async def process_name(message: Message, state: FSMContext, db: AsyncSession):
    user = await db.get(User, message.from_user.id)
    lang = user.language if user else "latin"
    name = (message.text or "").strip()
    if len(name) < 2:
        await message.answer(tr("Iltimos, to'liq ism va familiyangizni yozing.", lang))
        return

    await state.update_data(fullname=name)
    await state.set_state(PassengerAdStates.entering_phone)
    await message.answer(
        tr(f"Rahmat, **{name}**!\n\n"
        "📞 Telefon raqamingizni yuboring:", lang),
        reply_markup=get_phone_keyboard(lang=lang),
        parse_mode="Markdown",
    )


@router.message(PassengerAdStates.entering_phone, F.contact)
async def process_phone(message: Message, state: FSMContext, db: AsyncSession):
    user = await db.get(User, message.from_user.id)
    lang = user.language if user else "latin"
    phone = message.contact.phone_number
    await state.update_data(phone=phone)

    if user:
        user.phone = phone
    else:
        user = User(
            telegram_id=message.from_user.id,
            fullname=(await state.get_data()).get("fullname", message.from_user.full_name or tr("Yo'lovchi", lang)),
            phone=phone,
        )
        db.add(user)

    data = await state.get_data()
    await state.set_state(PassengerAdStates.choosing_people_count)
    await message.answer(
        tr(f"📍 Yo'nalish: **{data['from_district']} → {data['to_district']}**\n\n"
        f"👥 Nechta odam ketasiz? Tanlang:", lang),
        reply_markup=get_people_count_keyboard(lang=lang),
        parse_mode="Markdown",
    )


@router.callback_query(PassengerAdStates.choosing_people_count, F.data.startswith("pad_count:"))
async def process_people_count(callback: CallbackQuery, state: FSMContext, db: AsyncSession):
    user = await db.get(User, callback.from_user.id)
    lang = user.language if user else "latin"
    count = int(callback.data.split(":")[1])
    await state.update_data(seats_count=count)
    await state.set_state(PassengerAdStates.entering_departure_time)

    data = await state.get_data()
    await callback.message.edit_text(
        tr(f"📍 Yo'nalish: **{data['from_district']} → {data['to_district']}**\n"
        f"👥 Odamlar: **{count}** ta\n\n"
        f"🕒 Ketish vaqtini yozing (masalan: **14:30** yoki **hozir**):", lang),
        parse_mode="Markdown",
    )
    await callback.answer()


@router.message(PassengerAdStates.entering_departure_time, F.text, lambda msg: msg.text not in MAIN_MENU_BUTTONS)
async def process_departure_time(message: Message, state: FSMContext, db: AsyncSession):
    user = await db.get(User, message.from_user.id)
    lang = user.language if user else "latin"
    raw_time = (message.text or "").strip()

    if raw_time.lower() in ("hozir", "now", tr("hozir", "uz-Cyrl").lower()):
        dep_str = tr("Hozir", lang)
    else:
        try:
            parsed = datetime.strptime(raw_time, "%H:%M")
            dep_str = parsed.strftime("%H:%M")
        except ValueError:
            await message.answer(
                tr("❌ Vaqt noto'g'ri formatda!\n\n"
                "Masalan: **14:30** yoki **hozir**", lang),
                parse_mode="Markdown",
            )
            return

    await state.update_data(departure_time=dep_str)
    data = await state.get_data()

    await state.set_state(PassengerAdStates.confirming)
    await message.answer(
        tr(f"📋 **E'loningizni tasdiqlang:**\n\n"
        f"👤 Ism: {data['fullname']}\n"
        f"📞 Tel: {format_phone(data.get('phone'), lang)}\n"
        f"📍 Yo'nalish: {data['from_district']} → {data['to_district']}\n"
        f"👥 Odamlar: {data['seats_count']} ta\n"
        f"🕒 Ketish vaqti: {dep_str}\n\n"
        f"Hammasi to'g'rimi?", lang),
        reply_markup=get_passenger_ad_confirm_keyboard(lang=lang),
        parse_mode="Markdown",
    )


@router.callback_query(PassengerAdStates.confirming, F.data == "pad_confirm")
async def confirm_ad(callback: CallbackQuery, state: FSMContext, db: AsyncSession):
    user = await db.get(User, callback.from_user.id)
    lang = user.language if user else "latin"
    data = await state.get_data()

    ad = PassengerAd(
        passenger_id=callback.from_user.id,
        from_district=data["from_district"],
        to_district=data["to_district"],
        seats_count=data["seats_count"],
        departure_time=data["departure_time"],
        status=PassengerAdStatus.ACTIVE,
    )
    db.add(ad)
    await db.flush()

    if user:
        user.fullname = data.get("fullname", user.fullname)
        if data.get("phone"):
            user.phone = data["phone"]
    else:
        user = User(
            telegram_id=callback.from_user.id,
            fullname=data.get("fullname", callback.from_user.full_name or tr("Yo'lovchi", lang)),
            phone=data.get("phone"),
        )
        db.add(user)

    await db.commit()

    role = user.role if user else None
    await callback.message.edit_text(
        tr("✅ **E'loningiz joylashtirildi!**\n\n", lang)
        + build_ad_text(ad, user, lang)
        + tr("\nBarcha haydovchilar sizning e'loningizni ko'rishi mumkin.", lang),
        parse_mode="Markdown",
    )
    await callback.message.answer(
        tr("E'loningizni boshqarish:", lang),
        reply_markup=get_passenger_ad_mgmt_keyboard(ad.id, lang=lang),
    )
    await callback.message.answer(
        tr("Asosiy menyu:", lang),
        reply_markup=get_main_menu(role, lang=lang),
    )

    drivers_result = await db.execute(
        select(User).where(
            User.role == UserRole.DRIVER,
            User.is_online == True,
        )
    )
    drivers = drivers_result.scalars().all()
    for driver in drivers:
        d_lang = user.language if user else "latin"
        try:
            await callback.bot.send_message(
                chat_id=driver.telegram_id,
                text=(
                    tr("🔔 **Yangi yo'lovchi e'loni!**\n\n", d_lang)
                    + build_ad_text(ad, user, d_lang)
                    + tr("\nQabul qilish uchun pastdagi tugmani bosing:", d_lang)
                ),
                reply_markup=get_driver_accept_ad_keyboard(ad.id, lang=lang),
                parse_mode="Markdown",
            )
        except Exception:
            pass

    await manager.broadcast({
        "event": "passenger_ad_created",
        "message": f"{user.fullname if user else 'Yolovchi'} — {data['from_district']} → {data['to_district']}, {data['seats_count']} kishi, {data['departure_time']}",
        "ad_id": ad.id,
    })

    await state.clear()
    await callback.answer()


@router.callback_query(PassengerAdStates.confirming, F.data == "pad_edit_time")
async def edit_time_before_confirm(callback: CallbackQuery, state: FSMContext, db: AsyncSession):
    user = await db.get(User, callback.from_user.id)
    lang = user.language if user else "latin"
    await state.set_state(PassengerAdStates.entering_departure_time)
    await callback.message.edit_text(
        tr("🕒 Yangi ketish vaqtini yozing (masalan: **14:30** yoki **hozir**):", lang),
        parse_mode="Markdown",
    )
    await callback.answer()


@router.callback_query(PassengerAdStates.confirming, F.data == "pad_cancel")
async def cancel_ad_creation(callback: CallbackQuery, state: FSMContext, db: AsyncSession):
    user = await db.get(User, callback.from_user.id)
    lang = user.language if user else "latin"
    role = user.role if user else None
    await state.clear()
    await callback.message.edit_text(tr("❌ E'lon bekor qilindi.", lang))
    await callback.message.answer(
        tr("Asosiy menyu:", lang),
        reply_markup=get_main_menu(role, lang=lang),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("pad_change_time:"))
async def change_ad_time_start(callback: CallbackQuery, state: FSMContext, db: AsyncSession):
    user = await db.get(User, callback.from_user.id)
    lang = user.language if user else "latin"
    ad_id = int(callback.data.split(":")[1])
    ad = await db.get(PassengerAd, ad_id)
    if not ad or ad.passenger_id != callback.from_user.id or ad.status != PassengerAdStatus.ACTIVE:
        await callback.answer(tr("E'lon topilmadi yoki faol emas.", lang), show_alert=True)
        return

    await state.update_data(editing_ad_id=ad_id)
    await state.set_state(PassengerAdStates.editing_time)
    await callback.message.edit_text(
        tr(f"Hozirgi ketish vaqti: **{ad.departure_time}**\n\n"
        "🕒 Yangi ketish vaqtini yozing (masalan: **14:30** yoki **hozir**):", lang),
        parse_mode="Markdown",
    )
    await callback.answer()


@router.message(PassengerAdStates.editing_time, F.text, lambda msg: msg.text not in MAIN_MENU_BUTTONS)
async def process_edit_time(message: Message, state: FSMContext, db: AsyncSession):
    user = await db.get(User, message.from_user.id)
    lang = user.language if user else "latin"
    raw_time = (message.text or "").strip()
    if raw_time.lower() in ("hozir", "now", tr("hozir", "uz-Cyrl").lower()):
        dep_str = tr("Hozir", lang)
    else:
        try:
            parsed = datetime.strptime(raw_time, "%H:%M")
            dep_str = parsed.strftime("%H:%M")
        except ValueError:
            await message.answer(
                tr("❌ Vaqt noto'g'ri formatda!\n\n"
                "Masalan: **14:30** yoki **hozir**", lang),
                parse_mode="Markdown",
            )
            return

    data = await state.get_data()
    ad_id = data.get("editing_ad_id")
    if not ad_id:
        await state.clear()
        return

    ad = await db.get(PassengerAd, ad_id)
    if not ad:
        await message.answer(tr("E'lon topilmadi.", lang))
        await state.clear()
        return

    ad.departure_time = dep_str
    await db.commit()

    passenger = await db.get(User, ad.passenger_id)
    role = passenger.role if passenger else None

    await message.answer(
        tr(f"✅ Ketish vaqti yangilandi: **{dep_str}**\n\n", lang)
        + build_ad_text(ad, passenger, lang),
        reply_markup=get_passenger_ad_mgmt_keyboard(ad.id, lang=lang),
        parse_mode="Markdown",
    )
    await state.clear()


@router.callback_query(F.data.startswith("pad_cancel_ad:"))
async def cancel_active_ad(callback: CallbackQuery, db: AsyncSession):
    user = await db.get(User, callback.from_user.id)
    lang = user.language if user else "latin"
    ad_id = int(callback.data.split(":")[1])
    ad = await db.get(PassengerAd, ad_id)
    if not ad or ad.passenger_id != callback.from_user.id:
        await callback.answer(tr("E'lon topilmadi.", lang), show_alert=True)
        return
    if ad.status != PassengerAdStatus.ACTIVE:
        await callback.answer(tr("E'lon allaqachon faol emas.", lang), show_alert=True)
        return

    ad.status = PassengerAdStatus.CANCELLED
    await db.commit()

    role = user.role if user else None
    await callback.message.edit_text(tr("❌ E'loningiz bekor qilindi.", lang))
    await callback.message.answer(
        tr("Asosiy menyu:", lang),
        reply_markup=get_main_menu(role, lang=lang),
    )
    await callback.answer()


@router.message(F.text.in_({"🙋‍♂️ Yo'lovchilar e'lonlari"}))
async def driver_view_passenger_ads(message: Message, db: AsyncSession):
    user = await db.get(User, message.from_user.id)
    lang = user.language if user else "latin"
    if not user:
        await message.answer(tr("Tizimda xatolik yuz berdi.", lang))
        return
    if user.status == UserStatus.BANNED:
        await message.answer(tr("Siz bloklangansiz.", lang))
        return

    ads_result = await db.execute(
        select(PassengerAd)
        .where(PassengerAd.status == PassengerAdStatus.ACTIVE)
        .order_by(PassengerAd.created_at.desc())
    )
    ads = ads_result.scalars().all()

    if not ads:
        await message.answer(
            tr("Hozircha faol yo'lovchi e'lonlari mavjud emas.", lang),
            reply_markup=get_main_menu(user.role, is_online=user.is_online, lang=lang),
        )
        return

    header = tr(
        f"📋 **Faol yo'lovchi e'lonlari** ({len(ads)} ta):\n\n"
        f"〰️〰️〰️〰️〰️〰️〰️〰️〰️〰️\n\n",
        lang,
    )

    for i, ad in enumerate(ads):
        passenger = await db.get(User, ad.passenger_id)
        text = build_ad_text(ad, passenger, lang)
        if i == 0:
            text = header + text

        await message.answer(
            text,
            reply_markup=get_driver_accept_ad_keyboard(ad.id, lang=lang),
            parse_mode="Markdown",
        )


@router.callback_query(F.data.startswith("driver_accept_ad:"))
async def driver_accept_ad(callback: CallbackQuery, db: AsyncSession):
    driver = await db.get(User, callback.from_user.id)
    d_lang = driver.language if driver else "latin"
    ad_id = int(callback.data.split(":")[1])
    ad = await db.get(PassengerAd, ad_id)
    if not ad:
        await callback.answer(tr("E'lon topilmadi.", d_lang), show_alert=True)
        return
    if ad.status != PassengerAdStatus.ACTIVE:
        await callback.answer(tr("Bu e'lon allaqachon qabul qilingan yoki bekor qilingan.", d_lang), show_alert=True)
        return

    if not driver:
        await callback.answer(tr("Xatolik.", d_lang), show_alert=True)
        return

    ad.status = PassengerAdStatus.ACCEPTED
    ad.accepted_by = callback.from_user.id
    await db.commit()

    passenger = await db.get(User, ad.passenger_id)
    p_lang = passenger.language if passenger else "latin"

    await callback.message.edit_text(
        tr("✅ **Siz qabul qildingiz!**\n\n", d_lang)
        + build_ad_text(ad, passenger, d_lang)
        + tr("\n📞 Yo'lovchi bilan bog'laning!", d_lang),
        parse_mode="Markdown",
    )

    try:
        await callback.bot.send_message(
            chat_id=ad.passenger_id,
            text=tr(
                f"🎉 **Haydovchi topildi!**\n\n"
                f"Sizning e'loningiz qabul qilindi:\n"
                f"📍 {ad.from_district} → {ad.to_district}\n"
                f"🕒 Ketish vaqti: {ad.departure_time}\n\n"
                f"👨‍✈️ Haydovchi: {driver.fullname}\n"
                f"📞 Tel: {format_phone(driver.phone, p_lang)}\n"
                f"🚗 Mashina: {driver.car_type or tr('Kiritilmagan', p_lang)}\n"
                f"🔢 Raqami: {driver.car_number or tr('Kiritilmagan', p_lang)}\n\n"
                f"Haydovchi bilan bog'laning!",
                p_lang,
            ),
            parse_mode="Markdown",
        )
    except Exception:
        pass

    await manager.broadcast({
        "event": "passenger_ad_accepted",
        "message": f"Haydovchi {driver.fullname} — yo'lovchi {passenger.fullname if passenger else 'Nomalum'} e'lonini qabul qildi ({ad.from_district} → {ad.to_district})",
        "ad_id": ad.id,
    })

    await callback.answer(tr("E'lon qabul qilindi!", d_lang))
