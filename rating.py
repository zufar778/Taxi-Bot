import enum
# pyrefly: ignore [missing-import]
from sqlalchemy import BigInteger, Integer, ForeignKey, DateTime, func, SmallInteger
# pyrefly: ignore [missing-import]
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class Rating(Base):
    __tablename__ = "ratings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    passenger_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.telegram_id", ondelete="CASCADE"), nullable=False)
    driver_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.telegram_id", ondelete="CASCADE"), nullable=False)
    trip_id: Mapped[int] = mapped_column(Integer, ForeignKey("trips.id", ondelete="CASCADE"), nullable=False)
    score: Mapped[int] = mapped_column(SmallInteger, nullable=False)  # 1-5
    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    passenger: Mapped["User"] = relationship("User", foreign_keys=[passenger_id])
    driver: Mapped["User"] = relationship("User", foreign_keys=[driver_id])
    trip: Mapped["Trip"] = relationship("Trip")

    def __repr__(self) -> str:
        return f"<Rating {self.id}: Passenger {self.passenger_id} -> Driver {self.driver_id} = {self.score}>"
