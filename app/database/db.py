import sqlite3
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class StoredFile:
    id: int
    file_id: str
    file_unique_id: str
    media_type: str
    file_name: str | None
    mime_type: str | None
    file_size: int | None
    caption: str | None
    added_by: int
    source_chat_id: int | None
    source_message_id: int | None
    media_group_id: str | None
    is_forwarded: bool
    forward_origin_type: str | None
    forward_from_chat_id: int | None
    forward_from_message_id: int | None
    created_at: str
    sent_count: int = 0
    delete_after_seconds: int | None = None


class Database:
    """SQLite storage. Files themselves are never downloaded; only Telegram
    file metadata (especially file_id) is stored for later re-sending."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS stored_files (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    file_id TEXT NOT NULL,
                    file_unique_id TEXT NOT NULL UNIQUE,
                    media_type TEXT NOT NULL,
                    file_name TEXT,
                    mime_type TEXT,
                    file_size INTEGER,
                    caption TEXT,
                    added_by INTEGER NOT NULL,
                    source_chat_id INTEGER,
                    source_message_id INTEGER,
                    media_group_id TEXT,
                    is_forwarded INTEGER NOT NULL DEFAULT 0,
                    forward_origin_type TEXT,
                    forward_from_chat_id INTEGER,
                    forward_from_message_id INTEGER,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    sent_count INTEGER NOT NULL DEFAULT 0,
                    delete_after_seconds INTEGER
                )
                """
            )
            # Migrations for databases created by earlier versions.
            cols = {r[1] for r in conn.execute("PRAGMA table_info(stored_files)")}
            if "sent_count" not in cols:
                conn.execute("ALTER TABLE stored_files ADD COLUMN sent_count INTEGER NOT NULL DEFAULT 0")
            if "delete_after_seconds" not in cols:
                conn.execute("ALTER TABLE stored_files ADD COLUMN delete_after_seconds INTEGER")
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    first_name TEXT,
                    is_blocked INTEGER NOT NULL DEFAULT 0,
                    first_seen TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    last_seen TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS join_targets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    chat_id INTEGER NOT NULL UNIQUE,
                    chat_type TEXT NOT NULL CHECK(chat_type IN ('channel','group','supergroup')),
                    title TEXT,
                    username TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS pending_deletions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    chat_id INTEGER NOT NULL,
                    message_id INTEGER NOT NULL,
                    delete_at REAL NOT NULL,
                    file_pk INTEGER,
                    UNIQUE(chat_id, message_id)
                );
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT
                );
                CREATE TABLE IF NOT EXISTS join_check_attempts (
                    user_id INTEGER NOT NULL,
                    file_pk INTEGER NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    last_report_at REAL,
                    PRIMARY KEY(user_id, file_pk)
                );
                CREATE TABLE IF NOT EXISTS deliveries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    file_pk INTEGER,
                    user_id INTEGER NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                """
            )
            pd_cols = {r[1] for r in conn.execute("PRAGMA table_info(pending_deletions)")}
            if "file_pk" not in pd_cols:
                conn.execute("ALTER TABLE pending_deletions ADD COLUMN file_pk INTEGER")
            # Migrate an old per-file timer to the global setting once.
            if conn.execute("SELECT value FROM settings WHERE key='delete_after_seconds'").fetchone() is None:
                old = conn.execute(
                    "SELECT delete_after_seconds FROM stored_files WHERE delete_after_seconds IS NOT NULL ORDER BY id LIMIT 1"
                ).fetchone()
                if old:
                    conn.execute("INSERT INTO settings(key, value) VALUES('delete_after_seconds', ?)", (str(old[0]),))

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def save_file(self, job) -> tuple[StoredFile, bool]:
        """Save file metadata. Returns (stored_file, created).
        Re-sending the same Telegram file updates file_id/caption instead of
        creating a duplicate row."""
        with self.connect() as conn:
            existing = conn.execute(
                "SELECT id FROM stored_files WHERE file_unique_id = ?",
                (job.file_unique_id,),
            ).fetchone()
            conn.execute(
                """
                INSERT INTO stored_files (
                    file_id, file_unique_id, media_type, file_name, mime_type,
                    file_size, caption, added_by, source_chat_id,
                    source_message_id, media_group_id, is_forwarded,
                    forward_origin_type, forward_from_chat_id,
                    forward_from_message_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(file_unique_id) DO UPDATE SET
                    file_id = excluded.file_id,
                    media_type = excluded.media_type,
                    file_name = excluded.file_name,
                    mime_type = excluded.mime_type,
                    file_size = excluded.file_size,
                    caption = excluded.caption
                """,
                (
                    job.file_id, job.file_unique_id, job.media_type,
                    job.file_name, job.mime_type, job.file_size, job.caption,
                    job.requested_by, job.source_chat_id, job.source_message_id,
                    job.media_group_id, int(job.is_forwarded),
                    job.forward_origin_type, job.forward_from_chat_id,
                    job.forward_from_message_id,
                ),
            )
            row = conn.execute(
                "SELECT * FROM stored_files WHERE file_unique_id = ?",
                (job.file_unique_id,),
            ).fetchone()
        return self._to_stored_file(row), existing is None

    def get_file(self, file_pk: int) -> StoredFile | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM stored_files WHERE id = ?", (file_pk,)).fetchone()
        return self._to_stored_file(row) if row else None

    def list_files(self, limit: int = 20) -> list[StoredFile]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM stored_files ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [self._to_stored_file(row) for row in rows]

    @staticmethod
    def _to_stored_file(row: sqlite3.Row) -> StoredFile:
        data = dict(row)
        data.pop("delete_after_sends", None)  # legacy column, replaced by timer
        data["is_forwarded"] = bool(data["is_forwarded"])
        return StoredFile(**data)

    def upsert_user(self, user_id: int, username: str | None, first_name: str | None) -> None:
        with self.connect() as conn:
            conn.execute(
                """INSERT INTO users(user_id, username, first_name) VALUES(?,?,?)
                   ON CONFLICT(user_id) DO UPDATE SET username=excluded.username,
                   first_name=excluded.first_name, last_seen=CURRENT_TIMESTAMP""",
                (user_id, username, first_name),
            )

    def is_blocked(self, user_id: int) -> bool:
        with self.connect() as conn:
            row = conn.execute("SELECT is_blocked FROM users WHERE user_id=?", (user_id,)).fetchone()
        return bool(row and row[0])

    def set_blocked(self, user_id: int, blocked: bool) -> bool:
        with self.connect() as conn:
            cur = conn.execute("UPDATE users SET is_blocked=? WHERE user_id=?", (int(blocked), user_id))
            if cur.rowcount == 0 and blocked:
                conn.execute("INSERT INTO users(user_id, is_blocked) VALUES(?,1)", (user_id,))
                return True
            return cur.rowcount > 0

    def list_user_ids(self, include_blocked: bool = False) -> list[int]:
        query = "SELECT user_id FROM users" + ("" if include_blocked else " WHERE is_blocked=0")
        with self.connect() as conn:
            return [r[0] for r in conn.execute(query)]

    def add_join_target(self, chat_id: int, chat_type: str, title: str | None, username: str | None) -> None:
        with self.connect() as conn:
            conn.execute(
                """INSERT INTO join_targets(chat_id, chat_type, title, username) VALUES(?,?,?,?)
                   ON CONFLICT(chat_id) DO UPDATE SET chat_type=excluded.chat_type,
                   title=excluded.title, username=excluded.username""",
                (chat_id, chat_type, title, username),
            )

    def list_join_targets(self) -> list[dict]:
        with self.connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM join_targets ORDER BY id")]

    def delete_join_target(self, target_id: int) -> bool:
        with self.connect() as conn:
            return conn.execute("DELETE FROM join_targets WHERE id=?", (target_id,)).rowcount > 0

    def delete_file(self, file_pk: int) -> bool:
        with self.connect() as conn:
            return conn.execute("DELETE FROM stored_files WHERE id=?", (file_pk,)).rowcount > 0

    def update_file_caption(self, file_pk: int, caption: str | None) -> bool:
        with self.connect() as conn:
            return conn.execute("UPDATE stored_files SET caption=? WHERE id=?", (caption, file_pk)).rowcount > 0

    def get_delete_timer(self) -> int | None:
        """Global timer for ALL files: seconds after delivery when the
        delivered message is deleted from the user's private chat.
        None means never auto-delete. Stored file records stay."""
        value = self.get_setting("delete_after_seconds")
        return int(value) if value and value.isdigit() and int(value) > 0 else None

    def set_delete_timer(self, seconds: int | None) -> None:
        self.set_setting("delete_after_seconds", str(seconds) if seconds and seconds > 0 else None)

    def record_delivery(self, file_pk: int, user_id: int) -> None:
        with self.connect() as conn:
            conn.execute("INSERT INTO deliveries(file_pk, user_id) VALUES(?,?)", (file_pk, user_id))
            conn.execute("UPDATE stored_files SET sent_count=sent_count+1 WHERE id=?", (file_pk,))

    def schedule_deletion(self, chat_id: int, message_id: int, delete_at: float, file_pk: int | None = None) -> None:
        with self.connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO pending_deletions(chat_id, message_id, delete_at, file_pk) VALUES(?,?,?,?)",
                (chat_id, message_id, delete_at, file_pk),
            )

    def list_pending_deletions(self) -> list[dict]:
        with self.connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM pending_deletions ORDER BY delete_at")]

    def remove_pending_deletion(self, deletion_id: int) -> None:
        with self.connect() as conn:
            conn.execute("DELETE FROM pending_deletions WHERE id=?", (deletion_id,))

    def get_setting(self, key: str) -> str | None:
        with self.connect() as conn:
            row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
            return row[0] if row else None

    def set_setting(self, key: str, value: str | None) -> None:
        with self.connect() as conn:
            if value:
                conn.execute("INSERT OR REPLACE INTO settings(key, value) VALUES(?,?)", (key, value))
            else:
                conn.execute("DELETE FROM settings WHERE key=?", (key,))

    def get_start_text(self) -> str | None:
        return self.get_setting("start_text")

    def set_start_text(self, text: str | None) -> None:
        self.set_setting("start_text", text)

    def record_failed_join_check(self, user_id: int, file_pk: int) -> int:
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO join_check_attempts(user_id, file_pk, attempts) VALUES(?,?,1) "
                "ON CONFLICT(user_id, file_pk) DO UPDATE SET attempts=attempts+1",
                (user_id, file_pk),
            )
            row = conn.execute(
                "SELECT attempts FROM join_check_attempts WHERE user_id=? AND file_pk=?", (user_id, file_pk)
            ).fetchone()
            return int(row[0])

    def join_check_attempts(self, user_id: int, file_pk: int) -> int:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT attempts FROM join_check_attempts WHERE user_id=? AND file_pk=?", (user_id, file_pk)
            ).fetchone()
            return int(row[0]) if row else 0

    def reset_join_check_attempts(self, user_id: int, file_pk: int) -> None:
        with self.connect() as conn:
            conn.execute("DELETE FROM join_check_attempts WHERE user_id=? AND file_pk=?", (user_id, file_pk))

    def can_report_broken_link(self, user_id: int, file_pk: int, now: float, cooldown: float = 3600) -> bool:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT last_report_at FROM join_check_attempts WHERE user_id=? AND file_pk=?", (user_id, file_pk)
            ).fetchone()
            return not row or not row[0] or now - float(row[0]) >= cooldown

    def mark_broken_link_reported(self, user_id: int, file_pk: int, now: float) -> None:
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO join_check_attempts(user_id, file_pk, attempts, last_report_at) VALUES(?,?,0,?) "
                "ON CONFLICT(user_id, file_pk) DO UPDATE SET last_report_at=excluded.last_report_at",
                (user_id, file_pk, now),
            )

    def stats(self) -> dict:
        with self.connect() as conn:
            one = lambda q: conn.execute(q).fetchone()[0]
            return {
                "users": one("SELECT COUNT(*) FROM users"),
                "users_today": one("SELECT COUNT(*) FROM users WHERE date(first_seen)=date('now')"),
                "blocked": one("SELECT COUNT(*) FROM users WHERE is_blocked=1"),
                "files": one("SELECT COUNT(*) FROM stored_files"),
                "files_size": one("SELECT COALESCE(SUM(file_size),0) FROM stored_files"),
                "channels": one("SELECT COUNT(*) FROM join_targets WHERE chat_type='channel'"),
                "groups": one("SELECT COUNT(*) FROM join_targets WHERE chat_type IN ('group','supergroup')"),
                "deliveries": one("SELECT COUNT(*) FROM deliveries"),
                "deliveries_today": one("SELECT COUNT(*) FROM deliveries WHERE date(created_at)=date('now')"),
            }
