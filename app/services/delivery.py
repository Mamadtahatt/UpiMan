from aiogram import Bot
from aiogram.types import Message

from app.database.db import StoredFile
from app.services.deletion import schedule_message_deletion


async def send_stored_file(bot: Bot, chat_id: int, stored: StoredFile, database=None) -> Message:
    """Send a previously stored file to a user's private chat by file_id.
    Telegram reuses the already-uploaded file: nothing is downloaded to the
    server and nothing is uploaded again."""
    caption = stored.caption
    if stored.media_type == "photo":
        sent = await bot.send_photo(chat_id, stored.file_id, caption=caption)
    elif stored.media_type == "video":
        sent = await bot.send_video(chat_id, stored.file_id, caption=caption)
    elif stored.media_type == "audio":
        sent = await bot.send_audio(chat_id, stored.file_id, caption=caption)
    elif stored.media_type == "voice":
        sent = await bot.send_voice(chat_id, stored.file_id, caption=caption)
    elif stored.media_type == "animation":
        sent = await bot.send_animation(chat_id, stored.file_id, caption=caption)
    else:
        sent = await bot.send_document(chat_id, stored.file_id, caption=caption)
    if database is not None:
        database.record_delivery(stored.id, chat_id)
    timer = database.get_delete_timer() if database is not None else None
    if timer:
        # Global timer for all files. The file stays in the library;
        # only this delivered message leaves the user's private chat.
        schedule_message_deletion(bot, database, chat_id, sent.message_id, timer, stored.id)
    return sent
