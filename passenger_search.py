import enum
from datetime import datetime
from typing import TYPE_CHECKING
# pyrefly: ignore [missing-import]
from sqlalchemy import BigInteger, String, Enum, Integer, ForeignKey, DateTime, func
# pyrefly: ignore [missing-import]
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base

if TYPE_CHECKING:
    from app.models.user import User


class SearchResult(str, enum.Enum):
    NO_AVAILABILITY = "no_availability"


class PassengerSearch(Base):
    """Yo'lovchi taksi qidiruvi (joy topilmaganda admin panelda ko'rinadi)."""

    __tablename__ = "passenger_searches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    passenger_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.telegram_id", ondelete="CASCADE"), nullable=False
    )
    from_district: Mapped[str] = mapped_column(String(100), nullable=False)
    to_district: Mapped[str] = mapped_column(String(100), nullable=False)
    seats_count: Mapped[int] = mapped_column(Integer, nullable=False)
    male_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    female_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    car_type: Mapped[str] = mapped_column(String(100), nullable=False)
    result: Mapped[SearchResult] = mapped_column(
        Enum(SearchResult, native_enum=False),
        default=SearchResult.NO_AVAILABILITY,
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    passenger: Mapped["User"] = relationship("User", foreign_keys=[passenger_id])
