"""Back up, restore, or reconcile TravelBook SQL data and local trip photos."""

import argparse
import json
import re
from contextlib import contextmanager
from hashlib import file_digest, sha256
from pathlib import Path
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZipFile

from sqlalchemy import text

from app.db import get_engine
from app.photo_storage import MAX_PHOTO_BYTES, STORAGE_KEY, LocalPhotoStorage, get_photo_storage


DATABASE_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,127}")
BACKUP_ID = re.compile(r"[0-9a-f]{32}")
SHA256 = re.compile(r"[0-9a-f]{64}")


def database_name(value):
    if not DATABASE_NAME.fullmatch(value):
        raise argparse.ArgumentTypeError("Use an ASCII SQL Server database name")
    return value


def sql_literal(value):
    return "N'" + str(value).replace("'", "''") + "'"


def sql_rows(engine, statement):
    # BACKUP/RESTORE can emit multiple informational result sets.
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        cursor = connection.connection.driver_connection.cursor()
        try:
            cursor.execute(statement)
            rows = []
            while True:
                if cursor.description:
                    rows.extend(cursor.fetchall())
                if not cursor.nextset():
                    return rows
        finally:
            cursor.close()


def file_hash(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Expected a regular file: {path.name}")
    with path.open("rb") as file:
        return file_digest(file, "sha256").hexdigest()


@contextmanager
def locked_photos(engine, database):
    with engine.begin() as connection:
        if connection.scalar(text("SELECT DB_NAME()")) != database:
            raise RuntimeError("The configured database does not match --database")
        connection.exec_driver_sql("SET LOCK_TIMEOUT 15000")
        try:
            # Upload inserts its row before writing bytes. Delete removes bytes only
            # after commit. This lock freezes that boundary including cascades.
            keys = set(connection.scalars(text("SELECT storage_key FROM dbo.trip_photos WITH (TABLOCKX, HOLDLOCK)")))
            if not all(STORAGE_KEY.fullmatch(key) for key in keys):
                raise ValueError("Invalid photo keys in the database")
            yield keys
        finally:
            connection.exec_driver_sql("SET LOCK_TIMEOUT -1")


def check_storage(storage):
    if storage.root.is_symlink() or (storage.root / "objects").is_symlink():
        raise ValueError("Photo storage directories cannot be symbolic links")


def backup(engine, database, storage, output):
    database_name(database)
    check_storage(storage)
    backup_id = uuid4().hex
    bundle = output.resolve() / backup_id
    bundle.mkdir(parents=True, exist_ok=False)
    sql = bundle / "database.bak"
    media = bundle / "photos.zip"
    with locked_photos(engine, database) as keys:
        hashes = {}
        with ZipFile(media, "x", compression=ZIP_DEFLATED) as archive:
            for key in sorted(keys):
                data = storage.read(key)
                if not data:
                    raise ValueError(f"Empty photo: {key}")
                hashes[key] = sha256(data).hexdigest()
                archive.writestr(f"objects/{key}", data)
        sql_rows(engine, f"BACKUP DATABASE [{database}] TO DISK={sql_literal(sql)} WITH COPY_ONLY, CHECKSUM")
        sql_rows(engine, f"RESTORE VERIFYONLY FROM DISK={sql_literal(sql)} WITH CHECKSUM")
    # Only a complete and verified pair receives a manifest.
    manifest = {
        "version": 1, "backup_id": backup_id, "database": database,
        "sql_sha256": file_hash(sql), "photos_sha256": file_hash(media), "objects": hashes,
    }
    temporary = bundle / "manifest.tmp"
    temporary.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    temporary.replace(bundle / "manifest.json")
    return {"backup_id": backup_id, "bundle": str(bundle), "photos": len(hashes)}


def checked_archive(archive, objects):
    expected = {f"objects/{key}" for key in objects}
    if len(archive.infolist()) != len(expected) or set(archive.namelist()) != expected:
        raise ValueError("Archive entries do not match the manifest")
    for key, digest in objects.items():
        entry = archive.getinfo(f"objects/{key}")
        if not 0 < entry.file_size <= MAX_PHOTO_BYTES:
            raise ValueError(f"Invalid photo size: {key}")
        data = archive.read(entry)
        if sha256(data).hexdigest() != digest:
            raise ValueError(f"Photo checksum mismatch: {key}")
        yield key, data


def restore(engine, bundle, database, sql_dir, media_root):
    database_name(database)
    bundle = bundle.resolve()
    media_root = media_root.resolve()
    sql_dir = sql_dir.resolve()
    manifest_path = bundle / "manifest.json"
    if manifest_path.is_symlink():
        raise ValueError("The manifest cannot be a symbolic link")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest["version"] != 1 or manifest["backup_id"] != bundle.name or not BACKUP_ID.fullmatch(bundle.name):
        raise ValueError("Invalid backup manifest or bundle identifier")
    if database.casefold() == manifest["database"].casefold():
        raise ValueError("Restore requires a different destination database")
    with engine.connect() as connection:
        if connection.scalar(text("SELECT DB_NAME()")) != "master":
            raise RuntimeError("Restore requires a connection to master")
        if connection.scalar(text("SELECT DB_ID(:name)"), {"name": database}) is not None:
            raise ValueError("Destination database already exists")
    objects = manifest["objects"]
    if not all(STORAGE_KEY.fullmatch(key) and SHA256.fullmatch(digest) for key, digest in objects.items()):
        raise ValueError("Invalid photo metadata in manifest")
    sql, media = bundle / "database.bak", bundle / "photos.zip"
    if file_hash(sql) != manifest["sql_sha256"] or file_hash(media) != manifest["photos_sha256"]:
        raise ValueError("Bundle checksum mismatch")
    disk = sql_literal(sql)
    sql_rows(engine, f"RESTORE VERIFYONLY FROM DISK={disk} WITH CHECKSUM")
    files = sql_rows(engine, f"RESTORE FILELISTONLY FROM DISK={disk}")
    if not files or any(row[2] not in {"D", "L"} for row in files):
        raise ValueError("Only ordinary SQL Server data and log files are supported")
    moves = []
    for number, row in enumerate(files):
        extension = "mdf" if row[2] == "D" else "ldf"
        destination = sql_dir / f"{database}-{number}.{extension}"
        if destination.exists() or destination.is_symlink():
            raise ValueError("Destination SQL file already exists")
        moves.append(f"MOVE {sql_literal(row[0])} TO {sql_literal(destination)}")
    if not sql_dir.is_dir():
        raise ValueError("Create the SQL destination directory before restoring")
    # The destination stays separate. Never overwrite an existing DB or media root.
    with ZipFile(media) as archive:
        for _ in checked_archive(archive, objects):
            pass
        media_root.mkdir(parents=True, exist_ok=False)
        storage = LocalPhotoStorage(media_root)
        for key, data in checked_archive(archive, objects):
            storage.save(key, data)
    sql_rows(engine, f"RESTORE DATABASE [{database}] FROM DISK={disk} WITH CHECKSUM, RECOVERY, " + ", ".join(moves))
    with engine.connect() as connection:
        restored = set(connection.scalars(text(f"SELECT storage_key FROM [{database}].dbo.trip_photos")))
    if restored != set(objects):
        raise RuntimeError("Restored SQL photo references differ from the manifest")
    if any(file_hash(storage.object_path(key)) != digest for key, digest in objects.items()):
        raise RuntimeError("Restored files differ from the manifest")
    return {"backup_id": manifest["backup_id"], "database": database, "photos": len(objects)}


def reconcile(engine, database, storage, quarantine=False):
    check_storage(storage)
    with locked_photos(engine, database) as keys:
        directory = storage.root / "objects"
        files = set()
        unexpected = []
        if directory.exists():
            for path in directory.iterdir():
                if (STORAGE_KEY.fullmatch(path.name) and not path.is_symlink() and path.is_file()
                        and 0 < path.stat().st_size <= MAX_PHOTO_BYTES):
                    files.add(path.name)
                else:
                    unexpected.append(path.name)
        pending = {key for key, _ in storage.pending()}
        missing = sorted(keys - files)
        unreferenced = sorted(files - keys - pending)
        moved = []
        if quarantine and not missing and unreferenced:
            destination = storage.root / f"quarantine-{uuid4().hex}"
            destination.mkdir(exist_ok=False)
            for key in unreferenced:
                storage.object_path(key).rename(destination / key)
                moved.append(key)
        return {
            "dry_run": not quarantine, "missing": missing, "unreferenced": unreferenced,
            "pending": sorted(pending), "unexpected": sorted(unexpected), "quarantined": moved,
            "quarantine_directory": destination.name if moved else None,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("backup", "restore", "reconcile"):
        command = commands.add_parser(name)
        command.add_argument("--database", type=database_name, required=True)
        if name == "backup":
            command.add_argument("--output", type=Path, required=True)
        elif name == "restore":
            command.add_argument("--bundle", type=Path, required=True)
            command.add_argument("--sql-dir", type=Path, required=True)
            command.add_argument("--media-root", type=Path, required=True)
        else:
            command.add_argument("--quarantine", action="store_true")
    args = parser.parse_args()
    engine = get_engine()
    if args.command == "backup":
        result = backup(engine, args.database, get_photo_storage(), args.output)
    elif args.command == "restore":
        result = restore(engine, args.bundle, args.database, args.sql_dir, args.media_root)
    else:
        result = reconcile(engine, args.database, get_photo_storage(), args.quarantine)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
