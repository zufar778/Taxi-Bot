# pyrefly: ignore [missing-import]
from aiogram import Router, F
# pyrefly: ignore [missing-import]
from aiogram.filters import CommandStart, CommandObject
# pyrefly: ignore [missing-import]
from aiogram.types import Message, CallbackQuery, ReplyKeyboardRemove
# pyrefly: ignore [missing-import]
from aiogram.fsm.context import FSMContext
# pyrefly: ignore [missing-import]
from sqlalchemy.ext.asyncio import AsyncSession
# pyrefly: ignore [missing-import]
from sqlalchemy import select

from app.models import User, UserRole, UserStatus, BotSetting
from app.bot.keyboards import (
    get_main_menu, get_role_selection_keyboard, get_phone_keyboard,
    get_cancel_keyboard, get_cars_keyboard, get_language_selection_keyboard, MAIN_MENU_BUTTONS,
)
from app.bot.states.registration import RegistrationStates
from app.api.ws_manager import manager
from app.utils.i18n import tr

router = Router(name="common-router")

# ─── /start ───────────────────────────────────────────────────────────
@router.message(CommandStart())
async def cmd_start(message: Message, command: CommandObject, state: FSMContext, db: AsyncSession):
    await state.clear()

    telegram_id = message.from_user.id
    
    # Check for referral link
    referrer_id = None
    if command.args and command.args.isdigit():
        referrer_id = int(command.args)
        # Prevent self-referral
        if referrer_id == telegram_id:
            referrer_id = None

    # Foydalanuvchini bazadan tekshirish
    result = await db.execute(select(User).where(User.telegram_id == telegram_id))
    user = result.scalar_one_or_none()

    if user and user.status == UserStatus.BANNED:
        lang = user.language if user else "latin"
        await message.answer(tr("Siz tizimdan bloklangansiz. Iltimos admin bilan bog'laning.", lang))
        return

    if user and user.phone:
        # User is already registered
        await message.answer(
            tr("Assalomu alaykum! 👋\n\n"
            "Xorazm viloyati tezkor taksi botiga xush kelibsiz.", user.language),
            reply_markup=get_main_menu(user.role, is_online=user.is_online, lang=user.language)
        )
        return

    if referrer_id:
        await state.update_data(referred_by=referrer_id)

    await state.set_state(RegistrationStates.choosing_language)
    await message.answer(
        "Assalomu alaykum! 👋\n\n"
        "Xorazm viloyati tezkor taksi botiga xush kelibsiz.\n\n"
        "Botdan foydalanish uchun ro'yxatdan o'tishingiz kerak.\n"
        "Iltimos, tilni tanlang / Илтимос, тилни танланг:",
        reply_markup=get_language_selection_keyboard()
    )

@router.message(RegistrationStates.choosing_language, F.text.in_({"🇺🇿 O'zbek (Lotin)", "🇺🇿 Ўзбек (Кирилл)", "🇺🇿 O'zbek (Kirill)"}))
async def reg_language_chosen(message: Message, state: FSMContext, db: AsyncSession):
    lang = "latin" if message.text == "🇺🇿 O'zbek (Lotin)" else "cyrillic"
    await state.update_data(language=lang)
    
    await state.set_state(RegistrationStates.choosing_role)
    await message.answer(
        tr("Siz haydovchimisiz yoki yo'lovchi?", lang),
        reply_markup=get_role_selection_keyboard(lang)
    )

@router.message(RegistrationStates.choosing_language)
async def reg_language_invalid(message: Message):
    await message.answer(
        "Iltimos, quyidagi tugmalardan birini tanlang:\n"
        "Илтимос, қуйидаги тугмалардан бирини танланг:",
        reply_markup=get_language_selection_keyboard()
    )

# ─── Rol tanlash ──────────────────────────────────────────────────────
@router.message(RegistrationStates.choosing_role, F.text.in_({"👨‍✈️ Haydovchi"}))
async def reg_role_driver(message: Message, state: FSMContext, db: AsyncSession):
    user = await db.get(User, message.from_user.id)
    data = await state.get_data()
    lang = user.language if user else data.get("language", "latin")
    await state.update_data(role="driver")
    await state.set_state(RegistrationStates.entering_name)
    await message.answer(
        tr("Haydovchi sifatida ro'yxatdan o'tish.\n\n"
        "1-qadam: **Ism va familiyangizni** yozing:\n"
        "Masalan: **Eshmatov Toshmat**", lang),
        reply_markup=get_cancel_keyboard(lang=lang),
        parse_mode="Markdown",
    )

@router.message(RegistrationStates.choosing_role, F.text.in_({"👤 Yo'lovchi"}))
async def reg_role_passenger(message: Message, state: FSMContext, db: AsyncSession):
    user = await db.get(User, message.from_user.id)
    data = await state.get_data()
    lang = user.language if user else data.get("language", "latin")
    await state.update_data(role="passenger")
    await state.set_state(RegistrationStates.entering_name)
    await message.answer(
        tr("Yo'lovchi sifatida ro'yxatdan o'tish.\n\n"
        "1-qadam: **Ism va familiyangizni** yozing:\n"
        "Masalan: **Eshmatov Toshmat**", lang),
        reply_markup=get_cancel_keyboard(lang=lang),
        parse_mode="Markdown",
    )

@router.message(RegistrationStates.choosing_role)
async def reg_role_invalid(message: Message, state: FSMContext, db: AsyncSession):
    user = await db.get(User, message.from_user.id)
    data = await state.get_data()
    lang = user.language if user else data.get("language", "latin")
    await message.answer(
        tr("Iltimos, quyidagi tugmalardan birini tanlang:", lang),
        reply_markup=get_role_selection_keyboard(lang)
    )

# ─── Ism kiritish ─────────────────────────────────────────────────────
@router.message(RegistrationStates.entering_name, F.text, lambda msg: msg.text not in MAIN_MENU_BUTTONS)
async def reg_entering_name(message: Message, state: FSMContext, db: AsyncSession):
    user = await db.get(User, message.from_user.id)
    data = await state.get_data()
    lang = user.language if user else data.get("language", "latin")

    name = (message.text or "").strip()
    if len(name) < 2:
        await message.answer(tr("Iltimos, to'liq ism va familiyangizni yozing.", lang))
        return

    # Faqat harflar va bo'shliqlarni tekshirish
    letters_only = name.replace(" ", "").replace("'", "").replace("ʻ", "").replace("ʼ", "").replace("-", "")
    if not letters_only.isalpha():
        await message.answer(
            tr("❌ Ism va familiyada faqat harflar bo'lishi kerak.\n\n"
            "Masalan: **Eshmatov Toshmat**", lang),
            parse_mode="Markdown",
        )
        return

    # Har bir so'zning bosh harfi katta, qolganlari kichik bo'lishi shart
    words = name.split()
    for word in words:
        clean = word.replace("'", "").replace("ʻ", "").replace("ʼ", "").replace("-", "")
        if not clean:
            continue
        if not clean[0].isupper() or (len(clean) > 1 and not clean[1:].islower()):
            await message.answer(
                tr("❌ Ism va familiyaning faqat **bosh harfi katta**, qolganlari kichik bo'lishi kerak!\n\n"
                "✅ To'g'ri: **Eshmatov Toshmat**\n"
                "❌ Noto'g'ri: eshmatov toshmat, ESHMATOV TOSHMAT", lang),
                parse_mode="Markdown",
            )
            return

    await state.update_data(fullname=name)
    data = await state.get_data()

    if data.get("role") == "driver":
        # Haydovchi uchun mashina turini so'rash
        await state.set_state(RegistrationStates.choosing_car)
        await message.answer(
            tr(f"Rahmat, **{name}**!\n\n"
            "2-qadam: **Mashina turini** tanlang:", lang),
            reply_markup=get_cars_keyboard(prefix="reg_car", lang=lang),
            parse_mode="Markdown",
        )
    else:
        # Yo'lovchi uchun to'g'ridan-to'g'ri telefon so'rash
        await state.set_state(RegistrationStates.sharing_phone)
        await message.answer(
            tr(f"Rahmat, **{name}**!\n\n"
            "2-qadam: **Telefon raqamingizni** yuboring (tugmani bosing):", lang),
            reply_markup=get_phone_keyboard(lang),
            parse_mode="Markdown",
        )

# ─── Mashina tanlash (faqat haydovchi) ─────────────────────────────────
@router.callback_query(RegistrationStates.choosing_car, F.data.startswith("reg_car:"))
async def reg_choosing_car(callback: CallbackQuery, state: FSMContext, db: AsyncSession):
    user = await db.get(User, callback.from_user.id)
    lang = user.language if user else "latin"
    car_type = callback.data.split(":", 1)[1]
    await state.update_data(car_type=car_type)
    await state.set_state(RegistrationStates.entering_car_number)
    await callback.message.edit_text(
        tr(f"🚗 Mashina: **{car_type}** ✅", lang),
        parse_mode="Markdown",
    )
    await callback.message.answer(
        tr("3-qadam: **Mashina davlat raqamini** kiriting:\n\n"
        "Masalan: **90A123BC** yoki **01 777 AAA**", lang),
        reply_markup=ReplyKeyboardRemove(),
        parse_mode="Markdown",
    )
    await callback.answer()

@router.message(RegistrationStates.entering_car_number, F.text, lambda msg: msg.text not in MAIN_MENU_BUTTONS)
async def reg_entering_car_number(message: Message, state: FSMContext, db: AsyncSession):
    user = await db.get(User, message.from_user.id)
    lang = user.language if user else "latin"

    car_number = (message.text or "").strip().upper()
    if len(car_number) < 5 or len(car_number) > 15:
        await message.answer(tr("❌ Mashina davlat raqami noto'g'ri. Qaytadan kiriting (Masalan: 90A123BC):", lang))
        return
        
    await state.update_data(car_number=car_number)
    await state.set_state(RegistrationStates.uploading_car_photo)
    await message.answer(
        tr(f"Mashina raqami: **{car_number}** ✅\n\n"
        "4-qadam: Yo'lovchilarga ko'rinishi uchun **mashinangiz rasmini** yuboring:", lang),
        parse_mode="Markdown",
    )

@router.message(RegistrationStates.uploading_car_photo, F.photo)
async def reg_uploading_car_photo(message: Message, state: FSMContext, db: AsyncSession):
    user = await db.get(User, message.from_user.id)
    lang = user.language if user else "latin"

    photo_id = message.photo[-1].file_id
    await state.update_data(car_photo_id=photo_id)
    await state.set_state(RegistrationStates.sharing_phone)
    await message.answer(
        tr("Mashina rasmi qabul qilindi! ✅\n\n"
        "5-qadam: **Telefon raqamingizni** yuboring (tugmani bosing):", lang),
        reply_markup=get_phone_keyboard(lang),
        parse_mode="Markdown",
    )

@router.message(RegistrationStates.uploading_car_photo, lambda msg: not msg.photo and msg.text not in MAIN_MENU_BUTTONS)
async def reg_uploading_car_photo_invalid(message: Message, db: AsyncSession):
    user = await db.get(User, message.from_user.id)
    lang = user.language if user else "latin"
    await message.answer(tr("❌ Iltimos, mashina rasmini yuboring (Rasm ko'rinishida).", lang))

@router.callback_query(RegistrationStates.choosing_car, F.data == "cancel_fsm")
async def reg_car_cancel(callback: CallbackQuery, state: FSMContext, db: AsyncSession):
    user = await db.get(User, callback.from_user.id)
    lang = user.language if user else "latin"

    await state.clear()
    await callback.message.edit_text(tr("❌ Ro'yxatdan o'tish bekor qilindi.", lang))
    await state.set_state(RegistrationStates.choosing_role)
    await callback.message.answer(tr("Rolni tanlang:", lang), reply_markup=get_role_selection_keyboard(lang))
    await callback.answer()

# ─── Telefon raqam ────────────────────────────────────────────────────
@router.message(RegistrationStates.sharing_phone, lambda msg: not msg.text or msg.text not in MAIN_MENU_BUTTONS)
async def reg_sharing_phone(message: Message, state: FSMContext, db: AsyncSession):
    phone = None
    
    if message.contact:
        phone = message.contact.phone_number
    elif message.text:
        text = message.text.strip()
        cleaned = "".join(c for c in text if c.isdigit() or c == "+")
        if cleaned.startswith("+"):
            if 8 <= len(cleaned) <= 15:
                phone = cleaned
        else:
            if len(cleaned) == 9:
                phone = f"+998{cleaned}"
            elif len(cleaned) == 12 and cleaned.startswith("998"):
                phone = f"+{cleaned}"
            elif 7 <= len(cleaned) <= 15:
                phone = f"+{cleaned}"

    telegram_id = message.from_user.id
    result = await db.execute(select(User).where(User.telegram_id == telegram_id))
    user = result.scalar_one_or_none()
    lang = user.language if user else "latin"

    if not phone:
        await message.answer(
            tr("❌ Telefon raqami noto'g'ri kiritildi.\n\n"
            "Iltimos, telefon raqamingizni pastdagi tugmani bosib yuboring "
            "yoki qo'lda yozib yuboring (masalan: **+998991234567**):", lang),
            reply_markup=get_phone_keyboard(lang),
            parse_mode="Markdown"
        )
        return

    data = await state.get_data()
    fullname = data.get("fullname", message.from_user.full_name or "Foydalanuvchi")
    role_str = data.get("role", "passenger")
    car_type = data.get("car_type")
    car_number = data.get("car_number")
    car_photo_id = data.get("car_photo_id")

    role = UserRole.DRIVER if role_str == "driver" else UserRole.PASSENGER

    telegram_id = message.from_user.id
    result = await db.execute(select(User).where(User.telegram_id == telegram_id))
    user = result.scalar_one_or_none()

    is_new_user = False
    if user:
        user.fullname = fullname
        user.phone = phone
        user.role = role
        user.car_type = car_type
        user.car_number = car_number
        user.car_photo_id = car_photo_id
        user.status = UserStatus.ACTIVE
    else:
        is_new_user = True
        user = User(
            telegram_id=telegram_id,
            fullname=fullname,
            phone=phone,
            role=role,
            car_type=car_type,
            car_number=car_number,
            car_photo_id=car_photo_id,
            status=UserStatus.ACTIVE,
            language=data.get("language", "latin"),
        )
        db.add(user)

    referred_by = data.get("referred_by")
    if is_new_user and referred_by:
        user.referred_by = referred_by
        referrer = await db.get(User, referred_by)
        if referrer:
            referrer.balance += 2000.0
            try:
                ref_lang = user.language if user else "latin"
                await message.bot.send_message(
                    chat_id=referrer.telegram_id,
                    text=tr(
                        f"🎉 Tabriklaymiz! Sizning taklifingiz orqali do'stingiz botga qo'shildi "
                        f"va sizga 2000 so'm bonus berildi.\n"
                        f"Joriy balansingiz: {referrer.balance} so'm",
                        ref_lang,
                    ),
                )
            except Exception:
                pass

    await db.flush()

    # Boshqaruv panelini (WebSocket) xabardor qilish
    role_name = "Haydovchi" if role == UserRole.DRIVER else "Yo'lovchi"
    ws_message = f"Yangi ro'yxatdan o'tish: {fullname} ({role_name}, {phone})"
    try:
        await manager.broadcast({
            "event": "new_registration",
            "message": ws_message
        })
    except Exception:
        pass

    await state.clear()

    if role == UserRole.DRIVER:
        await message.answer(
            tr(f"✅ **Ro'yxatdan muvaffaqiyatli o'tdingiz!**\n\n"
            f"👤 Ism: {fullname}\n"
            f"📞 Telefon: {phone}\n"
            f"🚗 Mashina: {car_type or '-'}\n"
            f"🎯 Rol: Haydovchi\n\n"
            f"Endi \"🚗 E'lon berish\" tugmasini bosib, yo'lovchi to'plashingiz mumkin.", lang),
            reply_markup=get_main_menu(role, is_online=user.is_online if user else True, lang=lang),
            parse_mode="Markdown",
        )
    else:
        await message.answer(
            tr(f"✅ **Ro'yxatdan muvaffaqiyatli o'tdingiz!**\n\n"
            f"👤 Ism: {fullname}\n"
            f"📞 Telefon: {phone}\n"
            f"🧑‍🤝‍🧑 Rol: Yo'lovchi\n\n"
            f"Endi \"🚖 POPUTI TOPISH\" tugmasini bosib, taksi qidirishingiz mumkin.", lang),
            reply_markup=get_main_menu(role, lang=lang),
            parse_mode="Markdown",
        )

# ─── Aloqa ─────────────────────────────────────────────────────────────
@router.message(F.text.in_({"📞 Aloqa"}))
async def contact_handler(message: Message, db: AsyncSession):
    user = await db.get(User, message.from_user.id)
    lang = user.language if user else "latin"
    try:
        result = await db.execute(select(BotSetting))
        settings_list = result.scalars().all()
        settings_dict = {s.key: s.value for s in settings_list}
    except Exception:
        settings_dict = {}
        
    title = settings_dict.get("contact_title", "📞 Aloqa bo'limi")
    phone = settings_dict.get("contact_phone", "+998 99 123 45 67")
    telegram = settings_dict.get("contact_telegram", "@xorazm_taxi_admin")
    description = settings_dict.get("contact_description", "Tizim faqat Xorazm tumanlari uchun ishlaydi.")
    
    tg_display = telegram
    if telegram and not telegram.startswith("@") and not telegram.startswith("http"):
        tg_display = f"@{telegram}"
        
    response_text = (
        f"**{tr(title, lang)}**\n\n"
        f"{tr('Texnik muammolar yoki takliflar yuzasidan administrator bilan bog\'laning:', lang)}\n"
        f"☎️ {tr('Telefon', lang)}: {phone}\n"
        f"💬 Telegram: {tg_display}\n\n"
        f"{tr(description, lang)}"
    ) 
    
    await message.answer(
        response_text,
        parse_mode="Markdown"
    )

# ─── Bekor qilish ─────────────────────────────────────────────────────
@router.message(F.text.in_({"❌ Bekor qilish"}))
@router.callback_query(F.data == "cancel_fsm")
async def cancel_fsm_handler(event: Message | CallbackQuery, state: FSMContext, db: AsyncSession):
    current_state = await state.get_state()
    await state.clear()
    msg_text = "Amal bekor qilindi."
    
    telegram_id = event.from_user.id
    user = await db.get(User, telegram_id)
    role = user.role if user else None
    lang = user.language if user else "latin"
    
    is_registration = False
    if current_state and current_state.startswith("RegistrationStates"):
        is_registration = True
    elif not user or not user.phone or not user.role:
        is_registration = True
        
    if is_registration:
        await state.set_state(RegistrationStates.choosing_role)
        if isinstance(event, CallbackQuery):
            await event.answer(tr("Bekor qilindi", lang))
            if event.message:
                try:
                    await event.message.delete()
                except Exception:
                    try:
                        await event.message.edit_reply_markup(reply_markup=None)
                    except Exception:
                        pass
            await event.message.answer(
                tr("Rolni tanlang:", lang),
                reply_markup=get_role_selection_keyboard(lang)
            )
        else:
            await event.answer(
                tr("Rolni tanlang:", lang),
                reply_markup=get_role_selection_keyboard(lang)
            )
    else:
        if isinstance(event, CallbackQuery):
            await event.answer(tr("Bekor qilindi", lang))
            if event.message:
                try:
                    await event.message.delete()
                except Exception:
                    try:
                        await event.message.edit_reply_markup(reply_markup=None)
                    except Exception:
                        pass
            await event.message.answer(tr(msg_text, lang), reply_markup=get_main_menu(role, is_online=user.is_online if user else True, lang=lang))
        else:
            await event.answer(tr(msg_text, lang), reply_markup=get_main_menu(role, is_online=user.is_online if user else True, lang=lang))

# ─── Ortga (Bosh menyuga rolni tanlashga qaytish) ──────────────────────
@router.message(F.text.in_({"⬅️ Ortga"}))
async def back_to_role_selection(message: Message, state: FSMContext, db: AsyncSession):
    await state.clear()

    telegram_id = message.from_user.id
    result = await db.execute(select(User).where(User.telegram_id == telegram_id))
    user = result.scalar_one_or_none()
    lang = user.language if user else "latin"

    if user and user.status == UserStatus.BANNED:
        await message.answer(tr("Siz tizimdan bloklangansiz. Iltimos admin bilan bog'laning.", lang))
        return

    await state.set_state(RegistrationStates.choosing_role)
    await message.answer(
        tr("Rolni tanlang:", lang),
        reply_markup=get_role_selection_keyboard(lang)
    )
