from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject


class AdminOnlyMiddleware(BaseMiddleware):
    def __init__(self, admin_ids: frozenset[int]) -> None:
        self.admin_ids = admin_ids

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = getattr(event, "from_user", None)
        if user is None or user.id not in self.admin_ids:
            if isinstance(event, Message):
                await event.answer("⛔ این ربات خصوصی است.")
            elif isinstance(event, CallbackQuery):
                await event.answer("⛔ این ربات خصوصی است.", show_alert=True)
            return None
        return await handler(event, data)
