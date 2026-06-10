# pyrefly: ignore [missing-import]
from fastapi import APIRouter, Depends
# pyrefly: ignore [missing-import]
from sqlalchemy.ext.asyncio import AsyncSession
# pyrefly: ignore [missing-import]
from sqlalchemy import select, func, desc, or_
from typing import List

from app.database import get_db
from app.models import User, Trip, Order, UserRole, TripStatus, OrderStatus
from app.api.schemas import DashboardStats, RouteStat, DriverStat
from app.api.security import get_current_admin

router = APIRouter(prefix="/api/stats", tags=["statistics"])

@router.get("", response_model=DashboardStats)
async def get_dashboard_statistics(
    db: AsyncSession = Depends(get_db),
    admin: str = Depends(get_current_admin)
):
    # Total users
    users_count_q = select(func.count(User.telegram_id))
    total_users = (await db.execute(users_count_q)).scalar_one()

    # Total drivers
    drivers_count_q = select(func.count(User.telegram_id)).where(User.role == UserRole.DRIVER)
    total_drivers = (await db.execute(drivers_count_q)).scalar_one()

    # Total active trips
    active_trips_q = select(func.count(Trip.id)).where(Trip.status == TripStatus.ACTIVE)
    total_active_trips = (await db.execute(active_trips_q)).scalar_one()

    # Total bookings (non-cancelled orders)
    bookings_count_q = select(func.count(Order.id)).where(Order.status != OrderStatus.CANCELLED)
    total_bookings = (await db.execute(bookings_count_q)).scalar_one()

    # Most active routes (combining from_district -> to_district)
    routes_q = (
        select(
            Trip.from_district,
            Trip.to_district,
            func.count(Trip.id).label("count")
        )
        .group_by(Trip.from_district, Trip.to_district)
        .order_by(desc("count"))
        .limit(5)
    )
    routes_result = (await db.execute(routes_q)).all()
    most_active_routes = [
        RouteStat(route=f"{r.from_district} ➔ {r.to_district}", count=r.count)
        for r in routes_result
    ]

    # Top drivers (most trips completed or active)
    top_drivers_q = (
        select(
            User.telegram_id,
            User.fullname,
            User.phone,
            func.count(Trip.id).label("trips_count")
        )
        .join(Trip, Trip.driver_id == User.telegram_id)
        .group_by(User.telegram_id)
        .order_by(desc("trips_count"))
        .limit(5)
    )
    drivers_result = (await db.execute(top_drivers_q)).all()
    top_drivers = [
        DriverStat(
            driver_id=d.telegram_id,
            fullname=d.fullname,
            phone=d.phone,
            trips_count=d.trips_count
        )
        for d in drivers_result
    ]

    return DashboardStats(
        total_users=total_users,
        total_drivers=total_drivers,
        total_active_trips=total_active_trips,
        total_bookings=total_bookings,
        most_active_routes=most_active_routes,
        top_drivers=top_drivers
    )
