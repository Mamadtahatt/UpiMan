from app.services.uploads.base import UploadJob, UploadResult


class CloudTarget:
    name = "cloud"

    async def upload(self, job: UploadJob) -> UploadResult:
        raise NotImplementedError("Connect the cloud destination first.")
