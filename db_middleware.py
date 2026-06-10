from typing import Callable, Dict, Any, Awaitable
# pyrefly: ignore [missing-import]
from aiogram import BaseMiddleware
# pyrefly: ignore [missing-import]
from aiogram.types import TelegramObject
from app.database import SessionLocal

class DbSessionMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any]
    ) -> Any:
        async with SessionLocal() as session:
            data["db"] = session
            try:
                result = await handler(event, data)
                await session.commit()
                return result
            except Exception:
                await session.rollback()
                raise
            finally:
                await session.close()
