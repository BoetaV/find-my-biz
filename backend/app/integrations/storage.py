import uuid
from pathlib import Path
from typing import Protocol

from app.core.config import get_settings


class PhotoStorage(Protocol):
    def save(self, photo_id: uuid.UUID, data: bytes) -> None: ...
    def delete(self, photo_id: uuid.UUID) -> None: ...
    def path(self, photo_id: uuid.UUID) -> Path | None: ...


class LocalPhotoStorage:
    """Files on a disk volume. File names come from our own ids, never from the uploader."""

    def __init__(self, root: Path) -> None:
        self._root = root

    def _file(self, photo_id: uuid.UUID) -> Path:
        return self._root / f"{photo_id}.webp"

    def save(self, photo_id: uuid.UUID, data: bytes) -> None:
        self._root.mkdir(parents=True, exist_ok=True)
        self._file(photo_id).write_bytes(data)

    def delete(self, photo_id: uuid.UUID) -> None:
        self._file(photo_id).unlink(missing_ok=True)

    def path(self, photo_id: uuid.UUID) -> Path | None:
        file = self._file(photo_id)
        return file if file.is_file() else None


def get_storage() -> PhotoStorage:
    return LocalPhotoStorage(get_settings().media_dir)
