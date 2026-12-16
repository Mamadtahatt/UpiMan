from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from app.config import Config

from app.database.db import Database
from app.services.uploads.base import UploadJob
from app.utils.files import extract_file
from app.utils.links import file_deep_link

router = Router(name="upload")


@router.message(F.chat.type == "private", F.document | F.photo | F.video | F.audio | F.voice | F.animation)
async def receive_file(message: Message, database: Database, config: Config, state: FSMContext, bot: Bot) -> None:
    data = await state.get_data()
    is_admin = bool(message.from_user and message.from_user.id in config.admin_ids) or data.get("admin_authenticated")
    if not is_admin:
        await message.answer("⛔ فقط ادمین می‌تونه فایل اضافه کنه.")
        return
    incoming = extract_file(message)
    if incoming is None:
        await message.answer("این نوع فایل رو هنوز نمی‌شناسم.")
        return
    job = UploadJob(
        file_id=incoming.file_id,
        file_unique_id=incoming.file_unique_id,
        file_name=incoming.file_name,
        mime_type=incoming.mime_type,
        file_size=incoming.file_size,
        caption=message.caption,
        requested_by=message.from_user.id if message.from_user else 0,
        media_type=incoming.media_type,
        source_chat_id=message.chat.id,
        source_message_id=message.message_id,
        media_group_id=message.media_group_id,
        is_forwarded=message.forward_origin is not None,
        forward_origin_type=getattr(message.forward_origin, "type", None),
        forward_from_chat_id=getattr(getattr(message.forward_origin, "chat", None), "id", None),
        forward_from_message_id=getattr(message.forward_origin, "message_id", None),
    )
    # No download: only Telegram file metadata is stored for later delivery.
    stored, created = database.save_file(job)
    await state.set_state(None)
    verb = "ذخیره شد" if created else "قبلاً ذخیره شده بود؛ اطلاعاتش به‌روز شد"
    me = await bot.get_me()
    link = file_deep_link(me.username, stored.id)
    await message.answer(
        f"✅ فایل {verb}.\nکد فایل: <code>{stored.id}</code>\n"
        f"🔗 لینک دریافت:\n{link}"
    )
