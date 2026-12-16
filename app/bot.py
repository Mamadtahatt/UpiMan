import os
import re

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from app.config import Config
from app.database.db import Database
from app.handlers import admin, delivery, start, upload
from app.middlewares.blocked import BlockedUserMiddleware
from app.services.deletion import restore_pending_deletions
from app.services.fsm_storage import SQLiteFSMStorage


def _relax_token_validation(config: Config) -> None:
    """Allow non-BotFather-format tokens (e.g. a credential surrogate used
    by a hosting environment). Harmless with a real token."""
    if re.fullmatch(r"\d+:[A-Za-z0-9_-]+", config.bot_token):
        return
    import aiogram.client.bot as bot_module
    bot_module.validate_token = lambda token: True
    fallback_id = config.bot_id or 0
    def extract_bot_id(token: str) -> int:
        head = token.split(":", 1)[0]
        return int(head) if head.isdigit() else fallback_id
    bot_module.extract_bot_id = extract_bot_id


def create_bot(config: Config) -> Bot:
    _relax_token_validation(config)
    session = None
    proxy = os.getenv("HTTPS_PROXY") or os.getenv("https_proxy") or os.getenv("HTTP_PROXY") or os.getenv("http_proxy")
    if proxy:
        from aiogram.client.session.aiohttp import AiohttpSession
        session = AiohttpSession(proxy=proxy)
    return Bot(
        token=config.bot_token,
        session=session,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )


def create_dispatcher(config: Config) -> Dispatcher:
    # Persistent FSM storage: admin login survives bot restarts.
    dp = Dispatcher(storage=SQLiteFSMStorage(config.database_path))
    dp["config"] = config
    database = Database(config.database_path)
    dp["database"] = database
    dp.message.middleware(BlockedUserMiddleware(database, config.admin_ids))
    dp.callback_query.middleware(BlockedUserMiddleware(database, config.admin_ids))
    dp.include_routers(admin.router, delivery.router, start.router, upload.router)

    @dp.startup()
    async def _restore_deletion_timers(bot: Bot) -> None:
        restore_pending_deletions(bot, database)

    return dp
