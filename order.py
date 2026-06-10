import enum
# pyrefly: ignore [missing-import]
from sqlalchemy import BigInteger, String, Enum, Integer, ForeignKey, Float, DateTime, func
# pyrefly: ignore [missing-import]
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base

class OrderStatus(str, enum.Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"

class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    passenger_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.telegram_id", ondelete="CASCADE"), nullable=False)
    trip_id: Mapped[int] = mapped_column(Integer, ForeignKey("trips.id", ondelete="CASCADE"), nullable=False)
    seats_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    male_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    female_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    passenger_phone: Mapped[str] = mapped_column(String(50), nullable=False)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[OrderStatus] = mapped_column(Enum(OrderStatus, native_enum=False), default=OrderStatus.PENDING, nullable=False)
    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    passenger: Mapped["User"] = relationship("User", foreign_keys=[passenger_id])
    trip: Mapped["Trip"] = relationship("Trip", back_populates="orders")

    def __repr__(self) -> str:
        return f"<Order {self.id} for Trip {self.trip_id} by {self.passenger_id}>"
