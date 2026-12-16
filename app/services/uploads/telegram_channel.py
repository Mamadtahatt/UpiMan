from app.services.uploads.base import UploadJob, UploadResult


class TelegramChannelTarget:
    name = "telegram_channel"

    async def upload(self, job: UploadJob) -> UploadResult:
        raise NotImplementedError("Connect the destination channel first.")
