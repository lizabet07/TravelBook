import os
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Literal, Protocol


MAX_PHOTO_BYTES = 10 * 1024 * 1024
MEDIA_TYPES = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}
PendingAction = Literal["upload", "delete"]
PROJECT_ROOT = Path(__file__).resolve().parents[2]
STORAGE_KEY = re.compile(r"[0-9a-f]{32}\.(jpg|png|webp)")


class PhotoStorage(Protocol):
    def save(self, key: str, data: bytes) -> None: ...
    def read(self, key: str) -> bytes: ...
    def delete(self, key: str) -> None: ...
    def mark_pending(self, key: str, action: PendingAction) -> None: ...
    def clear_pending(self, key: str, action: PendingAction) -> None: ...
    def pending(self) -> Iterator[tuple[str, PendingAction]]: ...


class LocalPhotoStorage:
    def __init__(self, root: Path) -> None:
        self.root = root

    def object_path(self, key: str) -> Path:
        if not STORAGE_KEY.fullmatch(key):
            raise OSError("Invalid photo storage key")
        return self.root / "objects" / key

    def marker_path(self, key: str, action: PendingAction) -> Path:
        if not STORAGE_KEY.fullmatch(key):
            raise OSError("Invalid photo storage key")
        return self.root / "pending" / action / key

    def save(self, key: str, data: bytes) -> None:
        path = self.object_path(key)
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with path.open("xb") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())

    def read(self, key: str) -> bytes:
        path = self.object_path(key)
        if path.is_symlink():
            raise OSError("Invalid photo storage object")
        with path.open("rb") as file:
            data = file.read(MAX_PHOTO_BYTES + 1)
        if len(data) > MAX_PHOTO_BYTES:
            raise OSError("Invalid photo storage object size")
        return data

    def delete(self, key: str) -> None:
        self.object_path(key).unlink(missing_ok=True)

    def mark_pending(self, key: str, action: PendingAction) -> None:
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        marker = self.marker_path(key, action)
        marker.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with marker.open("ab") as file:
            os.fsync(file.fileno())

    def clear_pending(self, key: str, action: PendingAction) -> None:
        self.marker_path(key, action).unlink(missing_ok=True)

    def pending(self) -> Iterator[tuple[str, PendingAction]]:
        actions: tuple[PendingAction, ...] = ("upload", "delete")
        for action in actions:
            directory = self.root / "pending" / action
            try:
                for marker in directory.iterdir():
                    if STORAGE_KEY.fullmatch(marker.name):
                        yield marker.name, action
            except FileNotFoundError:
                continue


def get_photo_storage() -> PhotoStorage:
    path = Path(os.getenv("PHOTO_STORAGE_DIR") or ".travelbook-photos").expanduser()
    return LocalPhotoStorage(PROJECT_ROOT / path)
