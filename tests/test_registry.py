from app.services.uploads.registry import available_upload_targets, get_upload_target


def test_builtin_targets_are_registered():
    assert available_upload_targets() == ["cloud", "direct_link", "telegram_channel"]
    assert get_upload_target("telegram_channel").name == "telegram_channel"
