from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message, ReplyKeyboardRemove

from app.database.db import Database

router = Router(name="start")

EMPTY_START_TEXT = "متنی برای استارت تنظیم نشده است"


@router.message(CommandStart())
async def cmd_start(message: Message, database: Database) -> None:
    if message.from_user:
        database.upsert_user(message.from_user.id, message.from_user.username, message.from_user.first_name)
    # Plain /start (no file id): show the admin-configured start text,
    # or say none is configured. No upload button either way; remove
    # any old reply keyboard too.
    text = database.get_start_text() or EMPTY_START_TEXT
    try:
        await message.answer(text, reply_markup=ReplyKeyboardRemove())
    except Exception:
        await message.answer(text, reply_markup=ReplyKeyboardRemove(), parse_mode=None)
