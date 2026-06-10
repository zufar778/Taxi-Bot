# pyrefly: ignore [missing-import]
from sqlalchemy import String, Text
# pyrefly: ignore [missing-import]
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base

class BotSetting(Base):
    """Bot global sozlamalari (masalan, aloqa bo'limi ma'lumotlari)."""
    __tablename__ = "bot_settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)

    def __repr__(self) -> str:
        return f"<BotSetting {self.key}: {self.value}>"
