from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject


class BlockedUserMiddleware(BaseMiddleware):
    def __init__(self, database, admin_ids) -> None:
        self.database = database
        self.admin_ids = admin_ids

    async def __call__(self, handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]], event: TelegramObject, data: dict[str, Any]) -> Any:
        user = getattr(event, "from_user", None)
        if user and user.id not in self.admin_ids and self.database.is_blocked(user.id):
            if isinstance(event, Message):
                await event.answer("⛔ شما از استفاده از ربات بلاک شده‌اید.")
            elif isinstance(event, CallbackQuery):
                await event.answer("⛔ شما بلاک شده‌اید.", show_alert=True)
            return None
        return await handler(event, data)
