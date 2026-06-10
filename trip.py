import enum
from datetime import datetime
# pyrefly: ignore [missing-import]
from sqlalchemy import BigInteger, String, Enum, Integer, ForeignKey, DateTime, func
# pyrefly: ignore [missing-import]
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base

class TripStatus(str, enum.Enum):
    ACTIVE = "active"
    DEPARTED = "departed"
    COMPLETED = "completed"
    CANCELLED = "cancelled"

class Trip(Base):
    __tablename__ = "trips"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    driver_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.telegram_id", ondelete="CASCADE"), nullable=False)
    from_district: Mapped[str] = mapped_column(String(100), nullable=False)
    to_district: Mapped[str] = mapped_column(String(100), nullable=False)
    seats_total: Mapped[int] = mapped_column(Integer, default=4, nullable=False)
    seats_available: Mapped[int] = mapped_column(Integer, default=4, nullable=False)
    car_type: Mapped[str] = mapped_column(String(100), nullable=False)
    price: Mapped[int] = mapped_column(Integer, default=25000, nullable=False)
    departure_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[TripStatus] = mapped_column(Enum(TripStatus, native_enum=False), default=TripStatus.ACTIVE, nullable=False)
    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    driver: Mapped["User"] = relationship("User", foreign_keys=[driver_id])
    orders: Mapped[list["Order"]] = relationship("Order", back_populates="trip", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Trip {self.id} from {self.from_district} to {self.to_district}>"
