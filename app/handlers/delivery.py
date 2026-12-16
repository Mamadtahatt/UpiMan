import html
import time

from aiogram import Bot, F, Router
from aiogram.filters import CommandObject, CommandStart
from aiogram.types import CallbackQuery, Message, ReplyKeyboardRemove

from app.config import Config
from app.database.db import Database
from app.keyboards.delivery import join_keyboard, receive_file_keyboard
from app.handlers.start import EMPTY_START_TEXT
from app.services.delivery import send_stored_file
from app.services.membership import missing_join_targets
from app.utils.links import file_deep_link, parse_file_payload

router = Router(name="delivery")


async def _present_file(bot: Bot, database: Database, user_id: int, file_pk: int, reply, edit=None) -> None:
    stored = database.get_file(file_pk)
    if stored is None:
        text = "❌ این فایل پیدا نشد؛ شاید حذف شده باشه."
        await (edit(text) if edit else reply(text))
        return
    missing = await missing_join_targets(bot, database, user_id)
    if missing:
        text = (
            "🧑‍💼 دوست قشنگم!\n"
            "برای اینکه از ربات استفاده کنی باید تو کانال‌های ما عضو بشی 🍓\n\n"
            "برای عضو شدن از دکمه‌های زیر استفاده کن و بعدش دکمه تایید عضویت رو بزن 🌵"
        )
        markup = join_keyboard(missing, file_pk, show_report=database.join_check_attempts(user_id, file_pk) >= 2)
    else:
        name = html.escape(stored.file_name or "فایل")
        seconds = database.get_delete_timer()
        timer = f"\n⏱ {seconds} ثانیه بعد از ارسال از پیویت حذف می‌شه." if seconds else ""
        text = f"📄 <b>{name}</b> آماده ارساله.{timer}\nبرای گرفتنش دکمه زیر رو بزن:"
        markup = receive_file_keyboard(file_pk)
    if edit:
        await edit(text, reply_markup=markup)
    else:
        await reply(text, reply_markup=markup)


@router.message(CommandStart(deep_link=True))
async def cmd_start_deep_link(message: Message, command: CommandObject, database: Database, bot: Bot) -> None:
    if message.from_user:
        database.upsert_user(message.from_user.id, message.from_user.username, message.from_user.first_name)
    file_pk = parse_file_payload(command.args)
    if file_pk is None or not message.from_user:
        text = database.get_start_text() or EMPTY_START_TEXT
        try:
            await message.answer(text, reply_markup=ReplyKeyboardRemove())
        except Exception:
            await message.answer(text, reply_markup=ReplyKeyboardRemove(), parse_mode=None)
        return
    await _present_file(bot, database, message.from_user.id, file_pk, message.answer)


@router.callback_query(F.data.startswith("check_join:"))
async def cb_check_join(callback: CallbackQuery, database: Database, bot: Bot) -> None:
    file_pk = int(callback.data.rsplit(":", 1)[1])
    missing = await missing_join_targets(bot, database, callback.from_user.id)
    if missing:
        database.record_failed_join_check(callback.from_user.id, file_pk)
        # Top-of-screen notification, not a popup alert.
        await callback.answer("شما هنوز تو تمامی کانال های ما عضو نشدی")
        await _present_file(bot, database, callback.from_user.id, file_pk, callback.message.answer, callback.message.edit_text)
        return
    database.reset_join_check_attempts(callback.from_user.id, file_pk)
    await _present_file(bot, database, callback.from_user.id, file_pk, callback.message.answer, callback.message.edit_text)
    await callback.answer()


@router.callback_query(F.data.startswith("report_link:"))
async def cb_report_link(callback: CallbackQuery, database: Database, bot: Bot, config: Config) -> None:
    file_pk = int(callback.data.rsplit(":", 1)[1])
    now = time.time()
    if not database.can_report_broken_link(callback.from_user.id, file_pk, now):
        await callback.answer("گزارشت قبلاً ارسال شده؛ ادمین رسیدگی می‌کنه.")
        return
    stored = database.get_file(file_pk)
    missing = await missing_join_targets(bot, database, callback.from_user.id)
    attempts = database.join_check_attempts(callback.from_user.id, file_pk)
    user = callback.from_user
    username = f"@{user.username}" if user.username else "-"
    channels = "\n".join(
        f"• {html.escape(t.get('title') or '-')} ({'@' + t['username'] if t.get('username') else t['chat_id']})"
        for t in missing
    ) or "-"
    me = await bot.get_me()
    report = (
        "🚨 <b>گزارش خرابی لینک</b>\n"
        f"کاربر: {html.escape(user.full_name)} ({username})\n"
        f"آیدی عددی: <code>{user.id}</code>\n"
        f"فایل: {file_pk} — {html.escape(stored.file_name or stored.media_type) if stored else 'حذف شده'}\n"
        f"لینک فایل: {file_deep_link(me.username, file_pk)}\n"
        f"دفعات تایید ناموفق: {attempts}\n"
        f"کانال/گروه‌هایی که عضو نیست:\n{channels}"
    )
    sent = 0
    for admin_id in config.admin_ids:
        try:
            await bot.send_message(admin_id, report)
            sent += 1
        except Exception:
            pass
    if sent:
        database.mark_broken_link_reported(user.id, file_pk, now)
        await callback.answer("✅ گزارش برای ادمین ارسال شد.")
    else:
        await callback.answer("ارسال گزارش نشد؛ دوباره تلاش کن.")


@router.callback_query(F.data == "join:private")
async def cb_private_join(callback: CallbackQuery) -> None:
    await callback.answer("این گروه خصوصیه؛ از ادمین لینک دعوتش رو بگیر.", show_alert=True)


@router.callback_query(F.data.startswith("deliver:"))
async def cb_deliver(callback: CallbackQuery, database: Database, bot: Bot) -> None:
    file_pk = int(callback.data.rsplit(":", 1)[1])
    stored = database.get_file(file_pk)
    if stored is None:
        await callback.answer("این فایل پیدا نشد.", show_alert=True)
        return
    missing = await missing_join_targets(bot, database, callback.from_user.id)
    if missing:
        await _present_file(bot, database, callback.from_user.id, file_pk, callback.message.answer, callback.message.edit_text)
        await callback.answer("شما هنوز تو تمامی کانال های ما عضو نشدی")
        return
    await callback.answer("در حال ارسال...")
    try:
        await send_stored_file(bot, callback.from_user.id, stored, database)
    except Exception:
        await callback.message.answer("❌ ارسال فایل نشد؛ دوباره تلاش کن.")
        return
    seconds = database.get_delete_timer()
    note = f"✓ فایل ارسال شده پس از {seconds} ثانیه حذف می‌شود، لطفاً آن را در پیام های ذخیره شده، ذخیره کنید." if seconds else "✓ فایل ارسال شده"
    await callback.message.edit_text(note)
