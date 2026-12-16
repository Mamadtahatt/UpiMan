import asyncio
import logging
import time

from aiogram import Bot

from app.keyboards.delivery import receive_file_keyboard

log = logging.getLogger(__name__)
_tasks: set[asyncio.Task] = set()


async def _delete_later(bot, database, deletion_id, chat_id, message_id, delete_at, file_pk=None) -> None:
    delay = max(0.0, delete_at - time.time())
    if delay:
        await asyncio.sleep(delay)
    deleted = False
    try:
        await bot.delete_message(chat_id, message_id)
        deleted = True
        log.info("Deleted delivered file message %s in chat %s", message_id, chat_id)
    except Exception as exc:  # already deleted / too old / no permission
        log.warning("Could not delete message %s in chat %s: %s", message_id, chat_id, exc)
    finally:
        if database is not None and deletion_id:
            database.remove_pending_deletion(deletion_id)
    if deleted:
        markup = None
        if file_pk and database is not None and database.get_file(file_pk) is not None:
            markup = receive_file_keyboard(file_pk, "📥 دریافت مجدد فایل")
        try:
            await bot.send_message(chat_id, "🗑 فایل حذف شد.", reply_markup=markup)
        except Exception as exc:
            log.warning("Could not send deletion notice to chat %s: %s", chat_id, exc)


def schedule_message_deletion(bot, database, chat_id, message_id, after_seconds, file_pk=None) -> None:
    """Delete a delivered file message after the global timer, then tell
    the user it was deleted with a button to receive it again.
    Persisted in SQLite so a bot restart does not lose the deletion."""
    delete_at = time.time() + after_seconds
    deletion_id = 0
    if database is not None:
        database.schedule_deletion(chat_id, message_id, delete_at, file_pk)
        rows = [r for r in database.list_pending_deletions() if r["chat_id"] == chat_id and r["message_id"] == message_id]
        deletion_id = rows[0]["id"] if rows else 0
    task = asyncio.create_task(_delete_later(bot, database, deletion_id, chat_id, message_id, delete_at, file_pk))
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)


def restore_pending_deletions(bot, database) -> int:
    """Re-arm timers saved before a restart. Overdue ones delete at once."""
    rows = database.list_pending_deletions()
    for row in rows:
        task = asyncio.create_task(
            _delete_later(bot, database, row["id"], row["chat_id"], row["message_id"], row["delete_at"], row.get("file_pk"))
        )
        _tasks.add(task)
        task.add_done_callback(_tasks.discard)
    return len(rows)
