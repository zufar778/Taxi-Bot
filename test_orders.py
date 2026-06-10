import asyncio
import sys
# pyrefly: ignore [missing-import]
from sqlalchemy import select
from app.database import SessionLocal
from app.models import Order, Trip, OrderStatus

async def main():
    async with SessionLocal() as db:
        trips = (await db.execute(select(Trip))).scalars().all()
        print(f"Total trips: {len(trips)}")
        for t in trips:
            orders = (await db.execute(select(Order).where(Order.trip_id == t.id))).scalars().all()
            print(f"Trip {t.id} status {t.status.value}: {len(orders)} orders")
            for o in orders:
                print(f"  Order {o.id} status {o.status.value} passenger {o.passenger_id}")
        
        # Test the query
        print("Testing IN query...")
        query = select(Order).where(Order.status.in_([OrderStatus.PENDING, OrderStatus.CONFIRMED]))
        orders = (await db.execute(query)).scalars().all()
        print(f"Found {len(orders)} orders with IN query")

if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())
