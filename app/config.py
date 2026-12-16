from dataclasses import dataclass
import os
from pathlib import Path


@dataclass(frozen=True)
class Config:
    bot_token: str
    admin_ids: frozenset[int]
    admin_password_hash: str = ""
    admin_command: str = "admin"
    bot_id: int | None = None
    upload_target: str = "telegram_channel"
    database_path: Path = Path("data/upiman.db")


def _load_dotenv(path: Path = Path(".env")) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def load_config() -> Config:
    _load_dotenv()
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token or token == "REPLACE_WITH_YOUR_BOT_TOKEN":
        raise RuntimeError("BOT_TOKEN is missing. Copy .env.example to .env and fill it in.")
    admin_ids = frozenset(int(x) for x in os.getenv("ADMIN_IDS", "").replace(" ", "").split(",") if x)
    return Config(
        bot_token=token,
        admin_ids=admin_ids,
        admin_password_hash=os.getenv("ADMIN_PASSWORD_HASH", "").strip().lower(),
        admin_command=os.getenv("ADMIN_COMMAND", "admin").strip().lstrip("/") or "admin",
        upload_target=os.getenv("UPLOAD_TARGET", "telegram_channel").strip(),
        database_path=Path(os.getenv("DATABASE_PATH", "data/upiman.db")),
        bot_id=int(os.getenv("BOT_ID", "0")) or None,
    )
