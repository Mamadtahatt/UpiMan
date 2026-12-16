from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def admin_panel_keyboard() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.row(InlineKeyboardButton(text="📣 پیام همگانی", callback_data="adm:broadcast"))
    b.row(
        InlineKeyboardButton(text="⛔ بلاک کاربر", callback_data="adm:block"),
        InlineKeyboardButton(text="✅ آنبلاک کاربر", callback_data="adm:unblock"),
    )
    b.row(
        InlineKeyboardButton(text="📢 مشاهده کانال‌ها و گروه‌ها", callback_data="adm:targets"),
    )
    b.row(
        InlineKeyboardButton(text="➕ افزودن کانال/گروه", callback_data="adm:add_target"),
        InlineKeyboardButton(text="🗑 حذف کانال/گروه", callback_data="adm:del_target"),
    )
    b.row(
        InlineKeyboardButton(text="📊 آمار ربات", callback_data="adm:stats"),
        InlineKeyboardButton(text="📝 متن استارت", callback_data="adm:start_text"),
        InlineKeyboardButton(text="⏱ زمان حذف از پیوی", callback_data="adm:delete_timer"),
    )
    b.row(
        InlineKeyboardButton(text="📁 لیست فایل‌ها", callback_data="adm:files"),
        InlineKeyboardButton(text="➕ افزودن فایل", callback_data="adm:add_file"),
    )
    b.row(InlineKeyboardButton(text="🚪 خروج از پنل", callback_data="adm:logout"))
    return b.as_markup()


def back_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🔙 برگشت به پنل", callback_data="adm:panel")
    ]])


def targets_keyboard(targets: list[dict], delete_mode: bool = False) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for t in targets:
        label = t.get("title") or (f"@{t['username']}" if t.get("username") else str(t["chat_id"]))
        icon = "📢" if t["chat_type"] == "channel" else "👥"
        if delete_mode:
            b.row(InlineKeyboardButton(text=f"🗑 {icon} {label}", callback_data=f"adm:del_target:{t['id']}"))
        else:
            b.row(InlineKeyboardButton(text=f"{icon} {label}", callback_data="adm:targets"))
    b.row(InlineKeyboardButton(text="🔙 برگشت به پنل", callback_data="adm:panel"))
    return b.as_markup()


def files_keyboard(files) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for f in files:
        name = f.file_name or f.media_type
        b.row(InlineKeyboardButton(text=f"📄 {f.id} — {name}"[:60], callback_data=f"adm:file:{f.id}"))
    b.row(InlineKeyboardButton(text="🔙 برگشت به پنل", callback_data="adm:panel"))
    return b.as_markup()


def file_actions_keyboard(file_pk: int) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.row(InlineKeyboardButton(text="✏️ تغییر کپشن", callback_data=f"adm:caption:{file_pk}"))
    b.row(InlineKeyboardButton(text="🗑 حذف فایل", callback_data=f"adm:del_file:{file_pk}"))
    b.row(InlineKeyboardButton(text="🔙 لیست فایل‌ها", callback_data="adm:files"))
    return b.as_markup()


def start_text_keyboard(has_text: bool) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.row(InlineKeyboardButton(text="✏️ تنظیم/تغییر متن استارت", callback_data="adm:set_start_text"))
    if has_text:
        b.row(InlineKeyboardButton(text="🗑 حذف متن استارت", callback_data="adm:del_start_text"))
    b.row(InlineKeyboardButton(text="🔙 برگشت به پنل", callback_data="adm:panel"))
    return b.as_markup()


def cancel_step_keyboard(back_callback: str = "adm:panel", label: str = "🔙 برگشت") -> InlineKeyboardMarkup:
    """Inline back/cancel button for admin input steps (instead of /cancel)."""
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=label, callback_data=back_callback)
    ]])


def delete_timer_keyboard() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.row(InlineKeyboardButton(text="✏️ تنظیم زمان حذف", callback_data="adm:set_delete_timer"))
    b.row(InlineKeyboardButton(text="🔙 برگشت به پنل", callback_data="adm:panel"))
    return b.as_markup()
