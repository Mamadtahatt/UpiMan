def file_payload(file_pk: int) -> str:
    return f"file_{file_pk}"


def file_deep_link(bot_username: str, file_pk: int) -> str:
    return f"https://t.me/{bot_username}?start={file_payload(file_pk)}"


def parse_file_payload(payload: str | None) -> int | None:
    if not payload or not payload.startswith("file_"):
        return None
    value = payload[5:]
    return int(value) if value.isdigit() and int(value) > 0 else None
