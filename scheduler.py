"""
APScheduler — vaqti yetgan safarlarni nazorat qilish.

Har 5 daqiqada ishlaydigan job:
  1. departure_time < now VA status = ACTIVE bo'lgan safarlarni topadi.
  2. Haydovchiga "Yo'lga chiqdingizmi?" xabarini yuboradi.
"""
import logging
from datetime import datetime

# pyrefly: ignore [missing-import]
from apscheduler.schedulers.asyncio import AsyncIOScheduler
# pyrefly: ignore [missing-import]
from apscheduler.triggers.interval import IntervalTrigger
# pyrefly: ignore [missing-import]
from sqlalchemy import select
# pyrefly: ignore [missing-import]
from aiogram import Bot

from app.config import settings
from app.database import SessionLocal
from app.models import Trip, TripStatus, User
from app.bot.keyboards import get_scheduler_departure_keyboard
from app.utils.i18n import tr

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()

# Qayta xabar yuborilmasligi uchun eslab qolinadigan trip id'lar
_notified_trips: set[int] = set()


async def check_departures() -> None:
    """Jo'nash vaqti yetib kelgan ACTIVE safarlarni topib, haydovchiga savol yuborish."""
    now = datetime.now()
    bot = Bot(token=settings.BOT_TOKEN)

    try:
        async with SessionLocal() as db:
            query = select(Trip).where(
                Trip.status == TripStatus.ACTIVE,
                Trip.departure_time <= now,
            )
            result = await db.execute(query)
            trips = result.scalars().all()

            for trip in trips:
                if trip.id in _notified_trips:
                    continue

                _notified_trips.add(trip.id)

                try:
                    driver = await db.get(User, trip.driver_id)
                    lang = driver.language if driver else "latin"
                    await bot.send_message(
                        chat_id=trip.driver_id,
                        text=tr(
                            f"⏰ **Vaqt bo'ldi!**\n\n"
                            f"Safar #{trip.id} ({trip.from_district} ➔ {trip.to_district}) uchun "
                            f"jo'nash vaqti yetib keldi.\n\n"
                            f"Yo'lga chiqdingizmi?",
                            lang,
                        ),
                        reply_markup=get_scheduler_departure_keyboard(trip.id),
                        parse_mode="Markdown",
                    )
                    logger.info("Departure reminder sent to driver %s for trip %s", trip.driver_id, trip.id)
                except Exception as e:
                    logger.warning("Failed to send departure reminder for trip %s: %s", trip.id, e)
    except Exception as e:
        logger.error("check_departures job error: %s", e)
    finally:
        await bot.session.close()


def start_scheduler() -> None:
    """Schedulerni boshlash. Bot main() da chaqiriladi."""
    scheduler.add_job(
        check_departures,
        trigger=IntervalTrigger(minutes=5),
        id="check_departures",
        replace_existing=True,
    )
    scheduler.start()
    logger.info("APScheduler started — departure check every 5 minutes.")


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("APScheduler stopped.")
