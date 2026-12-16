from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class UploadJob:
    file_id: str
    file_name: str | None
    mime_type: str | None
    file_size: int | None
    caption: str | None
    requested_by: int
    file_unique_id: str = ""
    media_type: str = "document"
    source_chat_id: int | None = None
    source_message_id: int | None = None
    media_group_id: str | None = None
    is_forwarded: bool = False
    forward_origin_type: str | None = None
    forward_from_chat_id: int | None = None
    forward_from_message_id: int | None = None


@dataclass(frozen=True)
class UploadResult:
    url: str | None = None
    message_id: int | None = None


class UploadTarget(Protocol):
    name: str

    async def upload(self, job: UploadJob) -> UploadResult:
        ...
