import asyncio, pathlib, tempfile, time

from app.database.db import Database
from app.services.deletion import schedule_message_deletion
from app.services.uploads.base import UploadJob


class FakeBot:
    def __init__(self):
        self.deleted = []
        self.sent = []
    async def delete_message(self, chat_id, message_id):
        self.deleted.append((chat_id, message_id))
    async def send_message(self, chat_id, text, reply_markup=None):
        self.sent.append((chat_id, text, reply_markup))


def test_deletion_notice_with_rereceive_button(tmp_path=None):
    async def run():
        with tempfile.TemporaryDirectory() as d:
            db = Database(pathlib.Path(d) / "t.db")
            stored, _ = db.save_file(UploadJob(file_id="f", file_unique_id="u", file_name=None, mime_type=None, file_size=None, caption=None, requested_by=1, media_type="photo"))
            bot = FakeBot()
            schedule_message_deletion(bot, db, 10, 99, 1, stored.id)
            assert db.list_pending_deletions()[0]["file_pk"] == stored.id
            await asyncio.sleep(1.2)
            assert bot.deleted == [(10, 99)]
            assert len(bot.sent) == 1 and "حذف شد" in bot.sent[0][1]
            button = bot.sent[0][2].inline_keyboard[0][0]
            assert button.text == "📥 دریافت مجدد فایل"
            assert button.callback_data == f"deliver:{stored.id}"
            assert db.list_pending_deletions() == []
    asyncio.run(run())
