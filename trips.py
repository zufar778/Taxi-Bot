# pyrefly: ignore [missing-import]
from fastapi import APIRouter, Depends, HTTPException, Query, status
# pyrefly: ignore [missing-import]
from sqlalchemy.ext.asyncio import AsyncSession
# pyrefly: ignore [missing-import]
from sqlalchemy import select, update, desc, or_, and_, func
# pyrefly: ignore [missing-import]
from sqlalchemy.orm import selectinload
from typing import List, Optional
from datetime import datetime
# pyrefly: ignore [missing-import]
from aiogram import Bot
from app.config import settings

from app.database import get_db
from app.models import (
    User, Trip, Order, PassengerSearch, TripStatus, OrderStatus,
    UserStatus, UserRole, SearchResult,
)
from app.api.schemas import TripResponse, AdminOrderItem, UserResponse, TripPriceUpdate
from app.api.security import get_current_admin
from app.api.ws_manager import manager
from app.redis import redis_service

router = APIRouter(prefix="/api", tags=["dashboard-actions"])

# --- TRIPS ---

@router.get("/trips", response_model=List[TripResponse])
async def list_trips(
    status: Optional[TripStatus] = None,
    from_district: Optional[str] = None,
    to_district: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    admin: str = Depends(get_current_admin)
):
    query = select(Trip).options(selectinload(Trip.orders).selectinload(Order.passenger)).order_by(desc(Trip.created_at))
    
    conditions = []
    if status:
        conditions.append(Trip.status == status)
    if from_district:
        conditions.append(Trip.from_district.ilike(f"%{from_district}%"))
    if to_district:
        conditions.append(Trip.to_district.ilike(f"%{to_district}%"))
    if search:
        # Search by driver name or car type
        driver_search = select(User.telegram_id).where(User.fullname.ilike(f"%{search}%"))
        driver_ids = (await db.execute(driver_search)).scalars().all()
        conditions.append(or_(
            Trip.driver_id.in_(driver_ids),
            Trip.car_type.ilike(f"%{search}%")
        ))
        
    if conditions:
        query = query.where(and_(*conditions))
        
    query = query.limit(limit).offset(offset)
    result = await db.execute(query)
    trips = result.scalars().all()
    return trips

@router.post("/trips/{trip_id}/cancel")
async def cancel_trip(
    trip_id: int,
    db: AsyncSession = Depends(get_db),
    admin: str = Depends(get_current_admin)
):
    # Retrieve trip
    result = await db.execute(select(Trip).where(Trip.id == trip_id))
    trip = result.scalar_one_or_none()
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")
        
    trip.status = TripStatus.CANCELLED
    
    # Also cancel all associated orders
    await db.execute(
        update(Order)
        .where(Order.trip_id == trip_id, Order.status == OrderStatus.PENDING)
        .values(status=OrderStatus.CANCELLED)
    )
    
    # Clear active trip mapping in Redis
    await redis_service.clear_active_trip(trip.driver_id)
    
    await db.commit()
    
    # WebSocket Broadcast
    await manager.broadcast({
        "event": "trip_updated",
        "trip_id": trip_id,
        "status": "cancelled",
        "message": f"Trip #{trip_id} has been cancelled by Admin."
    })
    
    return {"status": "ok", "message": "Trip cancelled successfully"}

# --- ORDERS ---

@router.get("/orders", response_model=List[AdminOrderItem])
async def list_orders(
    status: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    admin: str = Depends(get_current_admin),
):
    """Buyurtmalar + joy topilmagan qidiruvlar (birlashtirilgan ro'yxat)."""
    passenger_ids_filter: list[int] | None = None
    if search:
        passenger_search = select(User.telegram_id).where(or_(
            User.fullname.ilike(f"%{search}%"),
            User.phone.ilike(f"%{search}%"),
        ))
        passenger_ids_filter = list((await db.execute(passenger_search)).scalars().all())

    items: list[AdminOrderItem] = []

    # Agar maxsus "no_availability" so'ralgan bo'lsa, oddiy buyurtmalarni qidirmaymiz.
    if status != SearchResult.NO_AVAILABILITY.value:
        order_conditions = []
        if status:
            try:
                order_conditions.append(Order.status == OrderStatus(status))
            except ValueError:
                pass
        
        if search:
            clauses = [Order.passenger_phone.ilike(f"%{search}%")]
            if passenger_ids_filter:
                clauses.append(Order.passenger_id.in_(passenger_ids_filter))
            order_conditions.append(or_(*clauses))

        order_query = (
            select(Order)
            .options(
                selectinload(Order.passenger),
                selectinload(Order.trip).selectinload(Trip.driver),
            )
            .order_by(desc(Order.created_at))
        )
        if order_conditions:
            order_query = order_query.where(and_(*order_conditions))
        orders = (await db.execute(order_query)).scalars().all()
    else:
        orders = []

    for o in orders:
        trip = o.trip
        driver = trip.driver if trip else None
        items.append(
            AdminOrderItem(
                id=o.id,
                record_type="order",
                passenger_id=o.passenger_id,
                trip_id=o.trip_id,
                seats_count=o.seats_count,
                passenger_phone=o.passenger_phone,
                latitude=o.latitude,
                longitude=o.longitude,
                status=o.status.value,
                created_at=o.created_at,
                passenger_name=o.passenger.fullname if o.passenger else None,
                from_district=trip.from_district if trip else None,
                to_district=trip.to_district if trip else None,
                car_type=trip.car_type if trip else None,
                driver_name=driver.fullname if driver else None,
            )
        )

    include_searches = not status or status == SearchResult.NO_AVAILABILITY.value
    if include_searches:
        search_conditions = []
        if search:
            if passenger_ids_filter:
                search_conditions.append(PassengerSearch.passenger_id.in_(passenger_ids_filter))
            else:
                search_conditions.append(False)

        search_query = (
            select(PassengerSearch)
            .options(selectinload(PassengerSearch.passenger))
            .order_by(desc(PassengerSearch.created_at))
        )
        if search_conditions:
            search_query = search_query.where(and_(*search_conditions))
        searches = (await db.execute(search_query)).scalars().all()

        for s in searches:
            p = s.passenger
            items.append(
                AdminOrderItem(
                    id=s.id,
                    record_type="search",
                    passenger_id=s.passenger_id,
                    trip_id=None,
                    seats_count=s.seats_count,
                    passenger_phone=p.phone if p else None,
                    latitude=None,
                    longitude=None,
                    status=SearchResult.NO_AVAILABILITY.value,
                    created_at=s.created_at,
                    passenger_name=p.fullname if p else None,
                    from_district=s.from_district,
                    to_district=s.to_district,
                    car_type=s.car_type,
                    driver_name=None,
                )
            )

    items.sort(key=lambda x: x.created_at, reverse=True)
    return items[offset : offset + limit]

@router.post("/orders/{order_id}/cancel")
async def cancel_order(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    admin: str = Depends(get_current_admin)
):
    result = await db.execute(select(Order).where(Order.id == order_id).options(selectinload(Order.trip)))
    order = result.scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
        
    order.status = OrderStatus.CANCELLED
    
    # Restore seats in trip
    if order.trip and order.trip.status == TripStatus.ACTIVE:
        order.trip.seats_available = min(order.trip.seats_total, order.trip.seats_available + order.seats_count)
        
    await db.commit()

    # Yo'lovchiga xabar yuborish
    try:
        async with Bot(token=settings.BOT_TOKEN) as bot:
            from_dist = order.trip.from_district if order.trip else "—"
            to_dist = order.trip.to_district if order.trip else "—"
            msg = (
                f"❌ **Buyurtmangiz bekor qilindi**\n\n"
                f"Sizning #{order_id} raqamli buyurtmangiz administrator tomonidan bekor qilindi.\n\n"
                f"🛣️ Yo'nalish: **{from_dist} ➔ {to_dist}**\n"
                f"🎫 Joylar soni: **{order.seats_count} ta**"
            )
            await bot.send_message(chat_id=order.passenger_id, text=msg, parse_mode="Markdown")
    except Exception as e:
        print(f"Xatolik: Yo'lovchiga xabar yuborilmadi ({order.passenger_id}): {e}")
    
    # WebSocket Broadcast
    await manager.broadcast({
        "event": "order_updated",
        "order_id": order_id,
        "status": "cancelled",
        "message": f"Order #{order_id} has been cancelled by Admin."
    })
    
    return {"status": "ok", "message": "Order cancelled successfully"}

# --- USERS ---

@router.get("/users", response_model=List[UserResponse])
async def list_users(
    role: Optional[UserRole] = None,
    status: Optional[UserStatus] = None,
    search: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    admin: str = Depends(get_current_admin)
):
    query = select(User).order_by(desc(User.created_at))
    
    conditions = []
    if role:
        conditions.append(User.role == role)
    if status:
        conditions.append(User.status == status)
    if search:
        conditions.append(or_(
            User.fullname.ilike(f"%{search}%"),
            User.phone.ilike(f"%{search}%"),
            User.car_type.ilike(f"%{search}%")
        ))
        
    if conditions:
        query = query.where(and_(*conditions))
        
    query = query.limit(limit).offset(offset)
    result = await db.execute(query)
    users = result.scalars().all()
    return users

@router.post("/users/{telegram_id}/status")
async def update_user_status(
    telegram_id: int,
    status: UserStatus,
    db: AsyncSession = Depends(get_db),
    admin: str = Depends(get_current_admin)
):
    result = await db.execute(select(User).where(User.telegram_id == telegram_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
        
    user.status = status
    await db.commit()
    
    return {"status": "ok", "message": f"User status updated to {status}."}

@router.post("/users/{telegram_id}/block")
async def block_user(
    telegram_id: int,
    db: AsyncSession = Depends(get_db),
    admin: str = Depends(get_current_admin)
):
    """Foydalanuvchini bloklash va uning faol safarlarini bekor qilish."""
    result = await db.execute(select(User).where(User.telegram_id == telegram_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    user.status = UserStatus.BANNED
    
    # Agar haydovchi bo'lsa, barcha faol safarlarini bekor qilish
    if user.role == UserRole.DRIVER:
        await db.execute(
            update(Trip)
            .where(Trip.driver_id == telegram_id, Trip.status.in_([TripStatus.ACTIVE, TripStatus.DEPARTED]))
            .values(status=TripStatus.CANCELLED)
        )
        await redis_service.clear_active_trip(telegram_id)
    
    # Agar yo'lovchi bo'lsa, faol buyurtmalarini bekor qilish
    await db.execute(
        update(Order)
        .where(Order.passenger_id == telegram_id, Order.status == OrderStatus.PENDING)
        .values(status=OrderStatus.CANCELLED)
    )
    
    await db.commit()
    
    # Foydalanuvchiga Telegram orqali xabar yuborish
    try:
        async with Bot(token=settings.BOT_TOKEN) as bot:
            await bot.send_message(
                chat_id=telegram_id,
                text="\u26d4 Siz tizimdan bloklangansiz. Iltimos admin bilan bog'laning."
            )
    except Exception:
        pass
    
    await manager.broadcast({
        "event": "user_blocked",
        "user_id": telegram_id,
        "message": f"User {user.fullname} ({telegram_id}) has been blocked by Admin."
    })
    
    return {"status": "ok", "message": f"User {telegram_id} blocked."}

@router.delete("/trips/{trip_id}")
async def delete_trip(
    trip_id: int,
    db: AsyncSession = Depends(get_db),
    admin: str = Depends(get_current_admin)
):
    """E'lonni o'chirish (bazadan to'liq o'chirish, cancel emas)."""
    result = await db.execute(select(Trip).where(Trip.id == trip_id))
    trip = result.scalar_one_or_none()
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")
    
    # Avval tegishli buyurtmalarni bekor qilish
    await db.execute(
        update(Order)
        .where(Order.trip_id == trip_id, Order.status == OrderStatus.PENDING)
        .values(status=OrderStatus.CANCELLED)
    )
    
    # Redis tozalash
    await redis_service.clear_active_trip(trip.driver_id)
    
    # Safarni o'chirish
    await db.delete(trip)
    await db.commit()
    
    # Haydovchiga xabar
    try:
        async with Bot(token=settings.BOT_TOKEN) as bot:
            await bot.send_message(
                chat_id=trip.driver_id,
                text=f"\u274c Sizning #{trip_id} raqamli e'loningiz administrator tomonidan o'chirildi."
            )
    except Exception:
        pass
    
    await manager.broadcast({
        "event": "trip_deleted",
        "trip_id": trip_id,
        "message": f"Trip #{trip_id} has been deleted by Admin."
    })
    
    return {"status": "ok", "message": f"Trip #{trip_id} deleted."}

@router.put("/trips/{trip_id}/price")
async def update_trip_price(
    trip_id: int,
    payload: TripPriceUpdate,
    db: AsyncSession = Depends(get_db),
    admin: str = Depends(get_current_admin)
):
    """Admin safar narxini qo'lda o'zgartiradi."""
    result = await db.execute(select(Trip).where(Trip.id == trip_id))
    trip = result.scalar_one_or_none()
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")
        
    old_price = getattr(trip, 'price', 25000) or 25000
    trip.price = payload.price
    await db.commit()
    
    # Haydovchiga xabar yuborish
    try:
        async with Bot(token=settings.BOT_TOKEN) as bot:
            await bot.send_message(
                chat_id=trip.driver_id,
                text=(
                    f"💰 **Safar narxi o'zgartirildi!**\n\n"
                    f"Administrator sizning #{trip_id} raqamli safaringiz narxini o'zgartirdi:\n"
                    f"Oldingi narx: {old_price:,} so'm\n"
                    f"Yangi narx: {payload.price:,} so'm"
                ),
                parse_mode="Markdown"
            )
    except Exception:
        pass
        
    await manager.broadcast({
        "event": "trip_updated",
        "trip_id": trip_id,
        "price": payload.price,
        "message": f"Trip #{trip_id} price updated to {payload.price} by Admin."
    })
    
    return {"status": "ok", "message": "Trip price updated successfully.", "price": payload.price}
