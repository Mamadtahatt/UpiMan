from app.services.uploads.base import UploadTarget
from app.services.uploads.cloud import CloudTarget
from app.services.uploads.direct_link import DirectLinkTarget
from app.services.uploads.telegram_channel import TelegramChannelTarget

_TARGETS: dict[str, UploadTarget] = {
    target.name: target
    for target in (TelegramChannelTarget(), DirectLinkTarget(), CloudTarget())
}


def register_upload_target(target: UploadTarget) -> None:
    _TARGETS[target.name] = target


def get_upload_target(name: str) -> UploadTarget:
    try:
        return _TARGETS[name]
    except KeyError as exc:
        available = ", ".join(sorted(_TARGETS))
        raise ValueError(f"Unknown upload target {name!r}. Available: {available}") from exc


def available_upload_targets() -> list[str]:
    return sorted(_TARGETS)
