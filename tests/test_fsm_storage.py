import asyncio, pathlib, tempfile

from aiogram.fsm.storage.base import StorageKey

from app.services.fsm_storage import SQLiteFSMStorage


def test_admin_login_survives_restart():
    async def run():
        with tempfile.TemporaryDirectory() as d:
            path = pathlib.Path(d) / "upiman.db"
            key = StorageKey(bot_id=1, chat_id=10, user_id=10)
            first = SQLiteFSMStorage(path)
            await first.set_data(key, {"admin_authenticated": True})
            await first.set_state(key, "AdminStates:broadcast")
            # Simulate a bot restart: a brand-new storage instance.
            second = SQLiteFSMStorage(path)
            assert (await second.get_data(key))["admin_authenticated"] is True
            assert await second.get_state(key) == "AdminStates:broadcast"
            await second.set_state(key, None)
            assert await second.get_state(key) is None
            assert (await second.get_data(key))["admin_authenticated"] is True
    asyncio.run(run())
