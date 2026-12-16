from app.database.db import Database
from app.services.uploads.base import UploadJob


def _job(file_id="fid1"):
    return UploadJob(
        file_id=file_id, file_unique_id="unique1", file_name="a.mp4",
        mime_type="video/mp4", file_size=123, caption="cap", requested_by=1,
        media_type="video", is_forwarded=True, forward_origin_type="channel",
    )


def test_save_and_dedupe(tmp_path):
    db = Database(tmp_path / "test.db")
    stored, created = db.save_file(_job())
    assert created and stored.id == 1 and stored.is_forwarded
    again, created_again = db.save_file(_job(file_id="fid2"))
    assert not created_again and again.id == stored.id and again.file_id == "fid2"
    assert db.get_file(stored.id).file_unique_id == "unique1"
    assert len(db.list_files()) == 1
