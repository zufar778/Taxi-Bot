# pyrefly: ignore [missing-import]
from aiogram import BaseMiddleware
# pyrefly: ignore [missing-import]
from aiogram.types import Message, CallbackQuery
from typing import Callable, Dict, Any, Awaitable

from app.utils.i18n import cyrillic_to_latin

class I18nMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[Message, Dict[str, Any]], Awaitable[Any]],
        event: Message | CallbackQuery,
        data: Dict[str, Any]
    ) -> Any:
        
        # We process Message events
        if isinstance(event, Message) and event.text:
            # Normalize Cyrillic input to Latin before passing to router
            # This allows our hardcoded Latin filters (e.g. F.text.in_({"🚕 Taxi kerak"})) to work with Cyrillic text
            event = event.model_copy(update={"text": cyrillic_to_latin(event.text)})
            
        # We don't process callback_query.data because callback data should always be the underlying code (e.g. "cancel_fsm"),
        # which isn't localized on the client side.

        return await handler(event, data)
