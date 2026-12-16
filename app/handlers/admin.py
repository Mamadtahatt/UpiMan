import asyncio
import html
import re

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from app.config import Config
from app.database.db import Database
from app.keyboards.admin import (
    admin_panel_keyboard,
    back_keyboard,
    cancel_step_keyboard,
    delete_timer_keyboard,
    file_actions_keyboard,
    files_keyboard,
    start_text_keyboard,
    targets_keyboard,
)
from app.utils.auth import verify_password
from app.utils.links import file_deep_link

router = Router(name="admin")


class AdminStates(StatesGroup):
    password = State()
    broadcast = State()
    block = State()
    unblock = State()
    add_target = State()
    add_file = State()
    caption = State()
    delete_timer = State()
    start_text = State()


async def _is_authenticated(state: FSMContext) -> bool:
    return bool((await state.get_data()).get("admin_authenticated"))


async def _show_panel(message: Message) -> None:
    await message.answer("🛠 <b>پنل ادمین UpiMan</b>", reply_markup=admin_panel_keyboard())


@router.message(F.text.regexp(r"^/[A-Za-z0-9_]+(@\w+)?$"))
async def cmd_admin(message: Message, state: FSMContext, config: Config) -> None:
    command = (message.text or "").split("@", 1)[0].lstrip("/")
    if command != config.admin_command:
        return
    if message.chat.type != "private":
        return
    if not config.admin_password_hash:
        await message.answer("⚠️ رمز پنل هنوز تنظیم نشده؛ ADMIN_PASSWORD_HASH رو در .env بذار.")
        return
    if await _is_authenticated(state):
        await _show_panel(message)
        return
    await state.set_state(AdminStates.password)
    await message.answer("🔐 رمز پنل ادمین رو بفرست:", reply_markup=cancel_step_keyboard("adm:cancel_password", "❌ لغو"))


@router.message(AdminStates.password, F.text)
async def check_password(message: Message, state: FSMContext, config: Config) -> None:
    password = message.text or ""
    try:
        await message.delete()
    except Exception:
        pass
    if verify_password(password, config.admin_password_hash):
        await state.update_data(admin_authenticated=True)
        await state.set_state(None)
        await message.answer("✅ وارد پنل شدی.")
        await _show_panel(message)
    else:
        await message.answer("❌ رمز اشتباهه. دوباره فرمان پنل رو بزن.")
        await state.set_state(None)


@router.callback_query(F.data == "adm:cancel_password")
async def cb_cancel_password(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(None)
    await callback.message.edit_text("لغو شد.")
    await callback.answer()


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    await state.clear()
    if data.get("admin_authenticated"):
        await state.update_data(admin_authenticated=True)
    await message.answer("لغو شد.")


@router.callback_query(F.data == "adm:panel")
async def cb_panel(callback: CallbackQuery, state: FSMContext) -> None:
    if not await _is_authenticated(state):
        await callback.answer("اول وارد پنل شو.", show_alert=True)
        return
    await state.set_state(None)
    await callback.message.edit_text("🛠 <b>پنل ادمین UpiMan</b>", reply_markup=admin_panel_keyboard())
    await callback.answer()


@router.callback_query(F.data == "adm:logout")
async def cb_logout(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text("🚪 از پنل خارج شدی.")
    await callback.answer()


async def _guard(callback: CallbackQuery, state: FSMContext) -> bool:
    if await _is_authenticated(state):
        return True
    await callback.answer("اول وارد پنل شو.", show_alert=True)
    return False


@router.callback_query(F.data == "adm:broadcast")
async def cb_broadcast(callback: CallbackQuery, state: FSMContext) -> None:
    if not await _guard(callback, state):
        return
    await state.set_state(AdminStates.broadcast)
    await callback.message.edit_text("📣 پیامی که می‌خوای همگانی ارسال بشه رو بفرست (متن، عکس، ویدیو، فایل و...).", reply_markup=cancel_step_keyboard())
    await callback.answer()


@router.message(AdminStates.broadcast)
async def do_broadcast(message: Message, state: FSMContext, database: Database, bot: Bot) -> None:
    if not await _is_authenticated(state):
        return
    await state.set_state(None)
    user_ids = database.list_user_ids()
    sent = failed = 0
    status = await message.answer(f"📣 در حال ارسال به {len(user_ids)} کاربر...")
    for user_id in user_ids:
        try:
            await message.copy_to(user_id)
            sent += 1
        except Exception:
            failed += 1
        await asyncio.sleep(0.05)
    await status.edit_text(f"✅ پیام همگانی تمام شد.\nارسال موفق: {sent}\nناموفق: {failed}")


@router.callback_query(F.data.in_({"adm:block", "adm:unblock"}))
async def cb_block(callback: CallbackQuery, state: FSMContext) -> None:
    if not await _guard(callback, state):
        return
    blocking = callback.data == "adm:block"
    await state.set_state(AdminStates.block if blocking else AdminStates.unblock)
    await callback.message.edit_text(
        f"{'⛔' if blocking else '✅'} آیدی عددی کاربر رو برای {'بلاک' if blocking else 'آنبلاک'} بفرست:",
        reply_markup=cancel_step_keyboard(),
    )
    await callback.answer()


@router.message(AdminStates.block, F.text)
@router.message(AdminStates.unblock, F.text)
async def do_block(message: Message, state: FSMContext, database: Database) -> None:
    if not await _is_authenticated(state):
        return
    current = await state.get_state()
    blocking = current == AdminStates.block.state
    await state.set_state(None)
    text = (message.text or "").strip()
    if not text.lstrip("-").isdigit():
        await message.answer("❌ آیدی عددی بفرست.")
        return
    user_id = int(text)
    ok = database.set_blocked(user_id, blocking)
    await message.answer(
        f"{'⛔ کاربر بلاک شد' if blocking else '✅ کاربر آنبلاک شد'}: <code>{user_id}</code>"
        if ok else "❌ همچین کاربری پیدا نشد."
    )


def _parse_chat_ref(text: str) -> str | int | None:
    text = text.strip()
    m = re.search(r"(?:t\.me/|@)([A-Za-z0-9_]{4,})", text)
    if m:
        return f"@{m.group(1)}"
    if text.lstrip("-").isdigit():
        return int(text)
    return None


@router.callback_query(F.data == "adm:targets")
async def cb_targets(callback: CallbackQuery, state: FSMContext, database: Database) -> None:
    if not await _guard(callback, state):
        return
    targets = database.list_join_targets()
    if not targets:
        await callback.message.edit_text("📢 هنوز کانال یا گروهی اضافه نشده.", reply_markup=back_keyboard())
    else:
        lines = ["📢 <b>کانال‌ها و گروه‌های جوین اجباری:</b>"]
        for i, t in enumerate(targets, 1):
            kind = "کانال" if t["chat_type"] == "channel" else "گروه"
            name = t.get("title") or t.get("username") or t["chat_id"]
            lines.append(f"{i}. {kind}: {html.escape(str(name))} (<code>{t['chat_id']}</code>)")
        await callback.message.edit_text("\n".join(lines), reply_markup=targets_keyboard(targets))
    await callback.answer()


@router.callback_query(F.data == "adm:add_target")
async def cb_add_target(callback: CallbackQuery, state: FSMContext) -> None:
    if not await _guard(callback, state):
        return
    await state.set_state(AdminStates.add_target)
    await callback.message.edit_text(
        "➕ یوزرنیم یا لینک کانال/گروه رو بفرست (مثلاً @channel یا t.me/channel)، "
        "یا آیدی عددی گروه خصوصی رو بفرست.\nربات باید داخلش ادمین باشه.", reply_markup=cancel_step_keyboard()
    )
    await callback.answer()


@router.message(AdminStates.add_target, F.text)
async def do_add_target(message: Message, state: FSMContext, database: Database, bot: Bot) -> None:
    if not await _is_authenticated(state):
        return
    await state.set_state(None)
    ref = _parse_chat_ref(message.text or "")
    if ref is None:
        await message.answer("❌ یوزرنیم، لینک یا آیدی عددی معتبر بفرست.")
        return
    try:
        chat = await bot.get_chat(ref)
    except Exception:
        await message.answer("❌ کانال/گروه پیدا نشد؛ مطمئن شو ربات داخلشه و یوزرنیم درسته.")
        return
    if chat.type not in {"channel", "group", "supergroup"}:
        await message.answer("❌ این چت کانال یا گروه نیست.")
        return
    database.add_join_target(chat.id, chat.type, chat.title, chat.username)
    kind = "کانال" if chat.type == "channel" else "گروه"
    await message.answer(f"✅ {kind} اضافه شد: <b>{html.escape(chat.title or str(chat.id))}</b>")
    try:
        me = await bot.get_me()
        member = await bot.get_chat_member(chat.id, me.id)
        if member.status in {"administrator", "creator"}:
            await message.answer("✅ ربات داخلش ادمینه؛ جوین اجباری کار می‌کنه.")
        else:
            await message.answer("⚠️ ربات داخلش ادمین نیست! ادمینش کن تا جوین اجباری کار کنه.")
    except Exception:
        await message.answer("⚠️ وضعیت ادمین بودن ربات رو نتونستم چک کنم.")


@router.callback_query(F.data == "adm:del_target")
async def cb_del_target_list(callback: CallbackQuery, state: FSMContext, database: Database) -> None:
    if not await _guard(callback, state):
        return
    targets = database.list_join_targets()
    if not targets:
        await callback.message.edit_text("چیزی برای حذف نیست.", reply_markup=back_keyboard())
    else:
        await callback.message.edit_text("🗑 کدوم رو حذف کنم؟", reply_markup=targets_keyboard(targets, delete_mode=True))
    await callback.answer()


@router.callback_query(F.data.startswith("adm:del_target:"))
async def cb_del_target(callback: CallbackQuery, state: FSMContext, database: Database) -> None:
    if not await _guard(callback, state):
        return
    target_id = int(callback.data.rsplit(":", 1)[1])
    ok = database.delete_join_target(target_id)
    await callback.message.edit_text("🗑 حذف شد." if ok else "❌ پیدا نشد.", reply_markup=back_keyboard())
    await callback.answer()


@router.callback_query(F.data == "adm:stats")
async def cb_stats(callback: CallbackQuery, state: FSMContext, database: Database) -> None:
    if not await _guard(callback, state):
        return
    s = database.stats()
    size_mb = s["files_size"] / (1024 * 1024)
    await callback.message.edit_text(
        "📊 <b>آمار ربات UpiMan</b>\n\n"
        f"👥 کاربران: {s['users']} (امروز: {s['users_today']})\n"
        f"⛔ بلاک‌شده‌ها: {s['blocked']}\n"
        f"📁 فایل‌های ذخیره‌شده: {s['files']} ({size_mb:.1f} MB روی تلگرام)\n"
        f"📢 کانال‌ها: {s['channels']} | 👥 گروه‌ها: {s['groups']}\n"
        f"📤 ارسال فایل به کاربرها: {s['deliveries']} (امروز: {s['deliveries_today']})",
        reply_markup=back_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data == "adm:files")
async def cb_files(callback: CallbackQuery, state: FSMContext, database: Database) -> None:
    if not await _guard(callback, state):
        return
    files = database.list_files(limit=30)
    if not files:
        await callback.message.edit_text("📁 هنوز فایلی ذخیره نشده.", reply_markup=back_keyboard())
    else:
        await callback.message.edit_text("📁 <b>لیست فایل‌ها</b> — برای مدیریت، روی فایل بزن:", reply_markup=files_keyboard(files))
    await callback.answer()


@router.callback_query(F.data == "adm:add_file")
async def cb_add_file(callback: CallbackQuery, state: FSMContext) -> None:
    if not await _guard(callback, state):
        return
    await state.set_state(AdminStates.add_file)
    await callback.message.edit_text("➕ فایل رو بفرست یا فوروارد کن.", reply_markup=cancel_step_keyboard())
    await callback.answer()


@router.callback_query(F.data.startswith("adm:file:"))
async def cb_file_detail(callback: CallbackQuery, state: FSMContext, database: Database, bot: Bot) -> None:
    if not await _guard(callback, state):
        return
    await state.set_state(None)
    file_pk = int(callback.data.rsplit(":", 1)[1])
    f = database.get_file(file_pk)
    if f is None:
        await callback.answer("فایل پیدا نشد.", show_alert=True)
        return
    size = f"{f.file_size / (1024*1024):.1f} MB" if f.file_size else "نامشخص"
    await callback.message.edit_text(
        f"📄 <b>فایل {f.id}</b>\n"
        f"نام: {html.escape(f.file_name or '-')}\n"
        f"نوع: {f.media_type} | حجم: {size}\n"
        f"کپشن: {html.escape(f.caption or '-')}\n"
        f"ارسال‌شده: {f.sent_count} بار\n"
        f"🔗 لینک دریافت: {file_deep_link((await bot.get_me()).username, f.id)}",
        reply_markup=file_actions_keyboard(f.id),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("adm:del_file:"))
async def cb_del_file(callback: CallbackQuery, state: FSMContext, database: Database) -> None:
    if not await _guard(callback, state):
        return
    file_pk = int(callback.data.rsplit(":", 1)[1])
    ok = database.delete_file(file_pk)
    await callback.message.edit_text("🗑 فایل از لیست حذف شد." if ok else "❌ فایل پیدا نشد.", reply_markup=back_keyboard())
    await callback.answer()


@router.callback_query(F.data.startswith("adm:caption:"))
async def cb_caption(callback: CallbackQuery, state: FSMContext) -> None:
    if not await _guard(callback, state):
        return
    file_pk = int(callback.data.rsplit(":", 1)[1])
    await state.update_data(edit_file_pk=file_pk)
    await state.set_state(AdminStates.caption)
    await callback.message.edit_text("✏️ کپشن جدید رو بفرست. برای حذف کپشن، فقط «-» بفرست.", reply_markup=cancel_step_keyboard(f"adm:file:{file_pk}", "🔙 برگشت به فایل"))
    await callback.answer()


@router.message(AdminStates.caption, F.text)
async def do_caption(message: Message, state: FSMContext, database: Database) -> None:
    if not await _is_authenticated(state):
        return
    data = await state.get_data()
    await state.set_state(None)
    caption = None if (message.text or "").strip() == "-" else message.text
    ok = database.update_file_caption(int(data["edit_file_pk"]), caption)
    await message.answer("✅ کپشن عوض شد." if ok else "❌ فایل پیدا نشد.")


@router.callback_query(F.data == "adm:delete_timer")
async def cb_delete_timer(callback: CallbackQuery, state: FSMContext, database: Database) -> None:
    if not await _guard(callback, state):
        return
    await state.set_state(None)
    seconds = database.get_delete_timer()
    current = f"{seconds} ثانیه بعد از ارسال" if seconds else "خاموشه"
    await callback.message.edit_text(
        f"⏱ <b>زمان حذف از پیوی</b>\nبرای همه فایل‌ها: {current}",
        reply_markup=delete_timer_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data == "adm:set_delete_timer")
async def cb_set_delete_timer(callback: CallbackQuery, state: FSMContext) -> None:
    if not await _guard(callback, state):
        return
    await state.set_state(AdminStates.delete_timer)
    await callback.message.edit_text(
        "⏱ فایل‌ها چند ثانیه بعد از ارسال از پیوی کاربر حذف بشن؟\n۰ یعنی حذف خودکار خاموش.",
        reply_markup=cancel_step_keyboard("adm:delete_timer"),
    )
    await callback.answer()


@router.message(AdminStates.delete_timer, F.text)
async def do_delete_timer(message: Message, state: FSMContext, database: Database) -> None:
    if not await _is_authenticated(state):
        return
    text = (message.text or "").strip()
    if not text.isdigit():
        await message.answer("❌ فقط عدد ثانیه بفرست (۰ یعنی حذف خودکار خاموش).", reply_markup=cancel_step_keyboard("adm:delete_timer"))
        return
    await state.set_state(None)
    n = int(text)
    database.set_delete_timer(n)
    if n == 0:
        await message.answer("✅ حذف خودکار برای همه فایل‌ها خاموش شد.")
    else:
        await message.answer(f"✅ تنظیم شد؛ همه فایل‌ها {n} ثانیه بعد از ارسال از پیوی کاربر حذف می‌شن.")


@router.callback_query(F.data == "adm:start_text")
async def cb_start_text(callback: CallbackQuery, state: FSMContext, database: Database) -> None:
    if not await _guard(callback, state):
        return
    await state.set_state(None)
    current = database.get_start_text()
    if current:
        text = f"📝 <b>متن استارت فعلی:</b>\n\n{current}"
    else:
        text = "📝 هنوز متنی برای استارت تنظیم نشده؛ کاربر با /start خالی پیام «متنی برای استارت تنظیم نشده است» رو می‌بینه."
    try:
        await callback.message.edit_text(text, reply_markup=start_text_keyboard(bool(current)))
    except Exception:
        await callback.message.edit_text(text, reply_markup=start_text_keyboard(bool(current)), parse_mode=None)
    await callback.answer()


@router.callback_query(F.data == "adm:set_start_text")
async def cb_set_start_text(callback: CallbackQuery, state: FSMContext) -> None:
    if not await _guard(callback, state):
        return
    await state.set_state(AdminStates.start_text)
    await callback.message.edit_text(
        "📝 متن استارت جدید رو بفرست:",
        reply_markup=cancel_step_keyboard("adm:start_text", "🔙 برگشت"),
    )
    await callback.answer()


@router.callback_query(F.data == "adm:del_start_text")
async def cb_del_start_text(callback: CallbackQuery, state: FSMContext, database: Database) -> None:
    if not await _guard(callback, state):
        return
    database.set_start_text(None)
    await callback.message.edit_text(
        "🗑 متن استارت حذف شد؛ از این به بعد /start خالی می‌گه متنی برای استارت تنظیم نشده است.",
        reply_markup=start_text_keyboard(False),
    )
    await callback.answer()


@router.message(AdminStates.start_text, F.text)
async def do_start_text(message: Message, state: FSMContext, database: Database) -> None:
    if not await _is_authenticated(state):
        return
    text = (message.html_text or message.text or "").strip()
    if not text:
        await message.answer("❌ متن خالیه؛ یه متن بفرست یا دکمه برگشت رو بزن.", reply_markup=cancel_step_keyboard("adm:start_text", "🔙 برگشت"))
        return
    database.set_start_text(text)
    await state.set_state(None)
    await message.answer("✅ متن استارت تنظیم شد. پیش‌نمایشش وقتی کاربر /start خالی بفرسته:")
    try:
        await message.answer(text)
    except Exception:
        await message.answer(text, parse_mode=None)
