# pyrefly: ignore [missing-import]
from aiogram import Router, F
# pyrefly: ignore [missing-import]
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
# pyrefly: ignore [missing-import]
from sqlalchemy.ext.asyncio import AsyncSession
# pyrefly: ignore [missing-import]
from sqlalchemy import select, func

from app.models import User, UserRole, Rating
from app.bot.keyboards import get_main_menu
from app.utils.i18n import tr

router = Router(name="account-router")


@router.message(F.text.in_({"💰 Mening hisobim"}))
async def show_my_account(message: Message, db: AsyncSession):
    telegram_id = message.from_user.id
    user = await db.get(User, telegram_id)
    lang = user.language if user else "latin"

    if not user or not user.phone:
        await message.answer(tr("Iltimos, avval ro'yxatdan o'ting (/start).", lang))
        return

    referral_count_result = await db.execute(
        select(func.count()).select_from(User).where(User.referred_by == telegram_id)
    )
    referral_count = referral_count_result.scalar() or 0

    rating_text = ""
    if user.role == UserRole.DRIVER:
        rating_result = await db.execute(
            select(func.avg(Rating.score), func.count(Rating.id)).where(Rating.driver_id == telegram_id)
        )
        avg_score, total_ratings = rating_result.one()
        if total_ratings and total_ratings > 0:
            rating_text = tr(f"⭐️ Reyting: {avg_score:.1f} ({total_ratings} ta baho)\n", lang)
        else:
            rating_text = tr("⭐️ Reyting: Hali baholanmagan\n", lang)

    bot_info = await message.bot.get_me()
    bot_username = bot_info.username
    referral_link = f"https://t.me/{bot_username}?start={telegram_id}"
    balance = user.balance or 0.0

    text = (
        tr("💰 **Mening hisobim**\n\n", lang)
        + tr(f"👤 Ism: {user.fullname}\n", lang)
        + rating_text
        + tr(f"💵 Balans: {balance:,.0f} so'm\n", lang)
        + tr(f"👥 Taklif qilgan do'stlar: {referral_count} ta\n\n", lang)
        + tr("🔗 **Sizning taklif havolangiz:**\n", lang)
        + f"`{referral_link}`\n\n"
        + tr(
            "Har bir do'stingiz ushbu havola orqali botga qo'shilsa, "
            "sizga **2 000 so'm** bonus beriladi!\n\n"
            "Shuningdek, har bir muvaffaqiyatli safar yakunlanganda "
            "haydovchi sizga **1 000 so'm** keshbek o'tkazadi.",
            lang,
        )
    )

    await message.answer(
        text,
        parse_mode="Markdown",
        reply_markup=get_main_menu(user.role, is_online=user.is_online, lang=lang),
    )

@router.message(F.text.in_({"⚙️ Sozlamalar"}))
async def show_settings(message: Message, db: AsyncSession):
    telegram_id = message.from_user.id
    user = await db.get(User, telegram_id)
    lang = user.language if user else "latin"

    if not user or not user.phone:
        await message.answer(tr("Iltimos, avval ro'yxatdan o'ting (/start).", lang))
        return

    text = tr("⚙️ **Sozlamalar**\n\nQuyidagi menyudan kerakli sozlamani tanlang:", lang)
    
    markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=tr("🇺🇿 Tilni o'zgartirish", lang), callback_data="settings_lang")]
    ])

    await message.answer(
        text,
        parse_mode="Markdown",
        reply_markup=markup
    )

@router.callback_query(F.data == "settings_lang")
async def settings_lang_callback(callback: CallbackQuery, db: AsyncSession):
    user = await db.get(User, callback.from_user.id)
    lang = user.language if user else "latin"
    
    markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🇺🇿 O'zbek (Lotin)" + (" ✅" if lang == "latin" else ""), callback_data="set_lang_latin")],
        [InlineKeyboardButton(text="🇺🇿 Ўзбек (Кирилл)" + (" ✅" if lang == "cyrillic" else ""), callback_data="set_lang_cyrillic")],
        [InlineKeyboardButton(text=tr("⬅️ Ortga", lang), callback_data="settings_main")]
    ])
    
    await callback.message.edit_text(tr("Tilni tanlang:", lang), reply_markup=markup)
    await callback.answer()

@router.callback_query(F.data.startswith("set_lang_"))
async def set_lang_callback(callback: CallbackQuery, db: AsyncSession):
    new_lang = callback.data.split("_")[-1]
    user = await db.get(User, callback.from_user.id)
    
    if user:
        user.language = new_lang
        await db.flush()
        
    lang = new_lang
    await callback.answer(tr("Til o'zgartirildi!", lang))
    
    # Send a new message to update the main menu reply keyboard
    await callback.message.delete()
    await callback.message.answer(
        tr("Til o'zgartirildi!", lang),
        reply_markup=get_main_menu(user.role if user else None, is_online=user.is_online if user else True, lang=lang)
    )

@router.callback_query(F.data == "settings_main")
async def settings_main_callback(callback: CallbackQuery, db: AsyncSession):
    user = await db.get(User, callback.from_user.id)
    lang = user.language if user else "latin"
    
    text = tr("⚙️ **Sozlamalar**\n\nQuyidagi menyudan kerakli sozlamani tanlang:", lang)
    
    markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=tr("🇺🇿 Tilni o'zgartirish", lang), callback_data="settings_lang")]
    ])
    
    await callback.message.edit_text(text, parse_mode="Markdown", reply_markup=markup)
    await callback.answer()
