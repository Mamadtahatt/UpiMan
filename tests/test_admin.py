from app.database.db import Database
from app.services.uploads.base import UploadJob
from app.utils.auth import hash_password, verify_password


def test_password_hash():
    assert verify_password("secret", hash_password("secret"))
    assert not verify_password("wrong", hash_password("secret"))
    assert not verify_password("secret", "")


def test_admin_data(tmp_path):
    db = Database(tmp_path / "t.db")
    db.upsert_user(10, "ali", "Ali")
    db.upsert_user(11, None, "Sara")
    assert db.set_blocked(11, True) and db.is_blocked(11)
    assert db.list_user_ids() == [10]
    assert db.set_blocked(11, False) and not db.is_blocked(11)
    db.add_join_target(-1001, "channel", "Chan", "chan")
    db.add_join_target(-1002, "supergroup", "Group", None)
    targets = db.list_join_targets()
    assert [t["chat_type"] for t in targets] == ["channel", "supergroup"]
    assert db.delete_join_target(targets[0]["id"])
    job = UploadJob("fid", "a.bin", None, 2048, "old", 1, file_unique_id="u1", media_type="document")
    stored, _ = db.save_file(job)
    assert db.update_file_caption(stored.id, "new")
    assert db.get_file(stored.id).caption == "new"
    assert db.get_delete_timer() is None
    db.set_delete_timer(30)
    assert db.get_delete_timer() == 30
    db.set_delete_timer(0)
    assert db.get_delete_timer() is None
    db.set_delete_timer(30)
    db.record_delivery(stored.id, 10)
    db.record_delivery(stored.id, 10)
    assert db.get_file(stored.id) is not None  # timer deletes the message, not the record
    db.schedule_deletion(10, 555, 1234567890.0)
    pending = db.list_pending_deletions()
    assert len(pending) == 1 and pending[0]["message_id"] == 555
    db.remove_pending_deletion(pending[0]["id"])
    assert db.list_pending_deletions() == []
    assert db.get_start_text() is None
    db.set_start_text("سلام <b>خوش اومدی</b>")
    assert db.get_start_text() == "سلام <b>خوش اومدی</b>"
    db.set_start_text(None)
    assert db.get_start_text() is None
    assert db.record_failed_join_check(10, stored.id) == 1
    assert db.record_failed_join_check(10, stored.id) == 2
    assert db.can_report_broken_link(10, stored.id, 1000.0)
    db.mark_broken_link_reported(10, stored.id, 1000.0)
    assert not db.can_report_broken_link(10, stored.id, 2000.0)
    db.reset_join_check_attempts(10, stored.id)
    assert db.join_check_attempts(10, stored.id) == 0
    stats = db.stats()
    assert stats["users"] == 2 and stats["groups"] == 1 and stats["deliveries"] == 2 and stats["files"] == 1
