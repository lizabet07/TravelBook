from contextlib import contextmanager
from hashlib import sha256
from zipfile import ZipFile

import pytest

import maintain_storage as maintenance
from app.photo_storage import LocalPhotoStorage


def test_reconcile_reports_and_quarantines_only_unreferenced_files(tmp_path, monkeypatch):
    retained, orphan, pending = (character * 32 + ".png" for character in "abc")
    storage = LocalPhotoStorage(tmp_path)
    for key in (retained, orphan, pending):
        storage.save(key, b"photo")
    storage.mark_pending(pending, "upload")
    (tmp_path / "objects" / "unknown.txt").write_text("leave intact")

    @contextmanager
    def locked_photos(*_args):
        yield {retained}

    monkeypatch.setattr(maintenance, "locked_photos", locked_photos)
    preview = maintenance.reconcile(None, "TravelBook_Test", storage)
    assert preview["dry_run"] and preview["unreferenced"] == [orphan]
    assert preview["pending"] == [pending] and preview["unexpected"] == ["unknown.txt"]
    assert storage.object_path(orphan).exists()

    result = maintenance.reconcile(None, "TravelBook_Test", storage, quarantine=True)
    assert result["quarantined"] == [orphan]
    assert (tmp_path / result["quarantine_directory"] / orphan).read_bytes() == b"photo"
    assert storage.object_path(retained).exists() and storage.object_path(pending).exists()

    storage.object_path(retained).unlink()
    storage.save(orphan, b"another orphan")
    result = maintenance.reconcile(None, "TravelBook_Test", storage, quarantine=True)
    assert result["missing"] == [retained] and result["quarantined"] == []
    assert storage.object_path(orphan).exists()


def test_bundle_archive_rejects_bad_hash_and_unexpected_paths(tmp_path):
    key = "a" * 32 + ".webp"
    path = tmp_path / "photos.zip"
    with ZipFile(path, "w") as archive:
        archive.writestr(f"objects/{key}", b"photo")
    with ZipFile(path) as archive:
        assert list(maintenance.checked_archive(archive, {key: sha256(b"photo").hexdigest()})) == [(key, b"photo")]
        with pytest.raises(ValueError, match="checksum"):
            list(maintenance.checked_archive(archive, {key: "0" * 64}))
    with ZipFile(path, "a") as archive:
        archive.writestr("../outside", b"unexpected")
    with ZipFile(path) as archive, pytest.raises(ValueError, match="entries"):
        list(maintenance.checked_archive(archive, {key: sha256(b"photo").hexdigest()}))
