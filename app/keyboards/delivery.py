from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def receive_file_keyboard(file_pk: int, label: str = "📥 دریافت فایل") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=label, callback_data=f"deliver:{file_pk}")
    ]])


def join_keyboard(missing: list[dict], file_pk: int, show_report: bool = False) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for t in missing:
        label = t.get("title") or (f"@{t['username']}" if t.get("username") else str(t["chat_id"]))
        icon = "📢" if t["chat_type"] == "channel" else "👥"
        if t.get("username"):
            b.row(InlineKeyboardButton(text=f"{icon} عضویت در {label}", url=f"https://t.me/{t['username']}"))
        else:
            b.row(InlineKeyboardButton(text=f"{icon} {label}", callback_data="join:private"))
    b.row(InlineKeyboardButton(text="✅ تایید عضویت | دانلود", callback_data=f"check_join:{file_pk}"))
    if show_report:
        b.row(InlineKeyboardButton(text="🚨 گزارش خرابی لینک", callback_data=f"report_link:{file_pk}", style="danger"))
    return b.as_markup()
