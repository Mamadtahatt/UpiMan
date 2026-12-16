from app.services.uploads.base import UploadJob, UploadResult


class DirectLinkTarget:
    name = "direct_link"

    async def upload(self, job: UploadJob) -> UploadResult:
        raise NotImplementedError("Connect the direct-link destination first.")
