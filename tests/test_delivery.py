import asyncio
from types import SimpleNamespace

from app.services.membership import missing_join_targets
from app.utils.links import file_deep_link, parse_file_payload


def test_file_link():
    assert file_deep_link("UpiManBot", 7) == "https://t.me/UpiManBot?start=file_7"
    assert parse_file_payload("file_7") == 7
    assert parse_file_payload("file_0") is None
    assert parse_file_payload("hello") is None
    assert parse_file_payload(None) is None


class FakeBot:
    async def get_chat_member(self, chat_id, user_id):
        status = "member" if chat_id == -1 else "left"
        return SimpleNamespace(status=status, is_member=False)


class FakeDB:
    def list_join_targets(self):
        return [
            {"chat_id": -1, "chat_type": "channel", "title": "A", "username": "a"},
            {"chat_id": -2, "chat_type": "supergroup", "title": "B", "username": None},
        ]


def test_missing_join_targets():
    missing = asyncio.run(missing_join_targets(FakeBot(), FakeDB(), 10))
    assert [t["chat_id"] for t in missing] == [-2]


def test_report_button_is_red_and_only_when_shown():
    from app.keyboards.delivery import join_keyboard
    missing = [{"chat_id": -1, "chat_type": "channel", "title": "A", "username": "a"}]
    plain = join_keyboard(missing, 3)
    assert all("گزارش" not in b.text for row in plain.inline_keyboard for b in row)
    with_report = join_keyboard(missing, 3, show_report=True)
    report = with_report.inline_keyboard[-1][0]
    assert report.text == "🚨 گزارش خرابی لینک"
    assert report.callback_data == "report_link:3"
    assert report.style == "danger"
