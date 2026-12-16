import asyncio

from aiogram import Bot

_JOINED = {"member", "administrator", "creator"}


async def missing_join_targets(bot: Bot, database, user_id: int) -> list[dict]:
    """Forced-join channels/groups the user has not joined yet."""
    targets = database.list_join_targets()
    if not targets:
        return []
    async def check(target):
        try:
            member = await bot.get_chat_member(target["chat_id"], user_id)
        except Exception:
            return target  # cannot verify -> treat as not joined
        if member.status in _JOINED:
            return None
        if member.status == "restricted" and getattr(member, "is_member", False):
            return None
        return target
    results = await asyncio.gather(*(check(t) for t in targets))
    return [t for t in results if t is not None]
