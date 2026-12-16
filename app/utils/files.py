from dataclasses import dataclass

from aiogram.types import Message


@dataclass(frozen=True)
class IncomingFile:
    file_id: str
    file_unique_id: str
    file_name: str | None
    mime_type: str | None
    file_size: int | None
    media_type: str


def extract_file(message: Message) -> IncomingFile | None:
    if message.document:
        f = message.document
        return IncomingFile(f.file_id, f.file_unique_id, f.file_name, f.mime_type, f.file_size, "document")
    if message.photo:
        f = message.photo[-1]
        return IncomingFile(f.file_id, f.file_unique_id, None, "image/jpeg", f.file_size, "photo")
    if message.video:
        f = message.video
        return IncomingFile(f.file_id, f.file_unique_id, f.file_name, f.mime_type, f.file_size, "video")
    if message.audio:
        f = message.audio
        return IncomingFile(f.file_id, f.file_unique_id, f.file_name, f.mime_type, f.file_size, "audio")
    if message.voice:
        f = message.voice
        return IncomingFile(f.file_id, f.file_unique_id, None, f.mime_type, f.file_size, "voice")
    if message.animation:
        f = message.animation
        return IncomingFile(f.file_id, f.file_unique_id, f.file_name, f.mime_type, f.file_size, "animation")
    return None
