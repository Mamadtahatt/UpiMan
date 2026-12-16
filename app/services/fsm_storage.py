import json
import sqlite3
from pathlib import Path
from typing import Any

from aiogram.fsm.state import State
from aiogram.fsm.storage.base import BaseStorage, StorageKey


class SQLiteFSMStorage(BaseStorage):
    """Persistent FSM storage in SQLite.

    The default aiogram storage keeps state (including the admin-panel
    login flag) in RAM, so every bot restart forced the admin to log in
    again. This storage survives restarts: once the admin enters the
    panel password, the session stays until they log out of the panel.
    """

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS fsm_states (
                    key TEXT PRIMARY KEY,
                    state TEXT,
                    data TEXT NOT NULL DEFAULT '{}'
                )
                """
            )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path)

    @staticmethod
    def _key(key: StorageKey) -> str:
        return ":".join(str(x) for x in (key.bot_id, key.chat_id, key.user_id, key.thread_id, key.business_connection_id, key.destiny))

    async def set_state(self, key: StorageKey, state: State | str | None = None) -> None:
        value = state.state if isinstance(state, State) else state
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO fsm_states(key, state) VALUES(?,?) "
                "ON CONFLICT(key) DO UPDATE SET state=excluded.state",
                (self._key(key), value),
            )

    async def get_state(self, key: StorageKey) -> str | None:
        with self._connect() as conn:
            row = conn.execute("SELECT state FROM fsm_states WHERE key=?", (self._key(key),)).fetchone()
            return row[0] if row else None

    async def set_data(self, key: StorageKey, data: dict[str, Any]) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO fsm_states(key, data) VALUES(?,?) "
                "ON CONFLICT(key) DO UPDATE SET data=excluded.data",
                (self._key(key), json.dumps(data, ensure_ascii=False)),
            )

    async def get_data(self, key: StorageKey) -> dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute("SELECT data FROM fsm_states WHERE key=?", (self._key(key),)).fetchone()
            return json.loads(row[0]) if row and row[0] else {}

    async def close(self) -> None:
        pass
