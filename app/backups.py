import hashlib
import json
import os
import shutil
import sqlite3
import tempfile
import threading
import uuid
import zipfile
from datetime import UTC, datetime, time
from pathlib import Path

from .database import connect


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class BackupManager:
    def __init__(self, data_dir: Path):
        self.data_dir = data_dir
        self.db_path = data_dir / "nutrition-sport.sqlite3"
        self.backups_dir = data_dir / "backups"
        self.files_dir = data_dir / "files"
        self.lock = threading.RLock()
        self.backups_dir.mkdir(parents=True, exist_ok=True)

    def list(self) -> list[dict]:
        connection = connect(self.db_path)
        try:
            rows = connection.execute("SELECT * FROM backups ORDER BY created_at DESC, id DESC").fetchall()
            return [dict(row) for row in rows]
        finally:
            connection.close()

    def create(self, retention: int = 14) -> dict:
        with self.lock:
            timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
            filename = f"backup-{timestamp}.zip"
            final_path = self.backups_dir / filename
            staging = Path(tempfile.mkdtemp(prefix=".staging-", dir=self.backups_dir))
            temporary_zip = self.backups_dir / f".tmp-{uuid.uuid4().hex}.zip"
            try:
                snapshot = staging / "nutrition-sport.sqlite3"
                source = connect(self.db_path)
                try:
                    source.execute("PRAGMA wal_checkpoint(FULL)")
                    destination = sqlite3.connect(snapshot)
                    try:
                        source.backup(destination)
                    finally:
                        destination.close()
                finally:
                    source.close()
                check = sqlite3.connect(snapshot)
                try:
                    if check.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                        raise RuntimeError("Instantané SQLite corrompu")
                finally:
                    check.close()
                manifest = {
                    "created_at": datetime.now(UTC).isoformat(timespec="seconds") + "Z",
                    "database_sha256": sha256_file(snapshot),
                    "files": {},
                }
                if self.files_dir.exists():
                    target_files = staging / "files"
                    shutil.copytree(self.files_dir, target_files)
                    for path in sorted(target_files.rglob("*")):
                        if path.is_file():
                            relative = path.relative_to(target_files).as_posix()
                            manifest["files"][relative] = sha256_file(path)
                (staging / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True))
                with zipfile.ZipFile(temporary_zip, "w", zipfile.ZIP_DEFLATED) as archive:
                    for path in sorted(staging.rglob("*")):
                        if path.is_file():
                            archive.write(path, path.relative_to(staging).as_posix())
                with zipfile.ZipFile(temporary_zip) as archive:
                    if archive.testzip() is not None:
                        raise RuntimeError("Archive de sauvegarde corrompue")
                    archived_manifest = json.loads(archive.read("manifest.json"))
                    if archived_manifest != manifest:
                        raise RuntimeError("Manifeste de sauvegarde invalide")
                os.replace(temporary_zip, final_path)
                connection = connect(self.db_path)
                try:
                    cursor = connection.execute(
                        """
                        INSERT INTO backups (filename, size_bytes, sha256, status, verified_at)
                        VALUES (?, ?, ?, 'verified', CURRENT_TIMESTAMP)
                        """,
                        (filename, final_path.stat().st_size, sha256_file(final_path)),
                    )
                    backup_id = cursor.lastrowid
                    connection.commit()
                    rows = connection.execute(
                        "SELECT id, filename FROM backups WHERE status = 'verified' ORDER BY created_at DESC, id DESC"
                    ).fetchall()
                    for row in rows[retention:]:
                        old_path = self.backups_dir / row["filename"]
                        if old_path.exists():
                            old_path.unlink()
                        connection.execute("DELETE FROM backups WHERE id = ?", (row["id"],))
                    connection.commit()
                finally:
                    connection.close()
                return {
                    "id": backup_id,
                    "filename": filename,
                    "size_bytes": final_path.stat().st_size,
                    "sha256": sha256_file(final_path),
                    "status": "verified",
                }
            finally:
                if temporary_zip.exists():
                    temporary_zip.unlink()
                shutil.rmtree(staging, ignore_errors=True)

    def verify(self, filename: str) -> dict:
        path = self.safe_path(filename)
        with tempfile.TemporaryDirectory(prefix="comida-verify-") as temporary:
            temp = Path(temporary)
            with zipfile.ZipFile(path) as archive:
                if archive.testzip() is not None:
                    raise RuntimeError("Archive corrompue")
                for name in archive.namelist():
                    target = (temp / name).resolve()
                    if temp.resolve() not in target.parents:
                        raise RuntimeError("Chemin unsafe dans l’archive")
                archive.extractall(temp)
            manifest = json.loads((temp / "manifest.json").read_text())
            if sha256_file(temp / "nutrition-sport.sqlite3") != manifest["database_sha256"]:
                raise RuntimeError("Empreinte SQLite invalide")
            for relative, expected in manifest["files"].items():
                if sha256_file(temp / "files" / relative) != expected:
                    raise RuntimeError(f"Empreinte fichier invalide : {relative}")
            connection = sqlite3.connect(temp / "nutrition-sport.sqlite3")
            try:
                if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise RuntimeError("Intégrité SQLite invalide")
            finally:
                connection.close()
            return manifest

    def restore(self, filename: str) -> None:
        with self.lock:
            self.verify(filename)
            restore_dir = Path(tempfile.mkdtemp(prefix=".restore-", dir=self.data_dir))
            previous_dir = self.data_dir / f".previous-{uuid.uuid4().hex}"
            try:
                with zipfile.ZipFile(self.safe_path(filename)) as archive:
                    archive.extractall(restore_dir)
                snapshot = restore_dir / "nutrition-sport.sqlite3"
                connection = sqlite3.connect(snapshot)
                try:
                    if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                        raise RuntimeError("Sauvegarde SQLite invalide")
                finally:
                    connection.close()
                previous_dir.mkdir()
                if self.db_path.exists():
                    os.replace(self.db_path, previous_dir / self.db_path.name)
                for suffix in ("-wal", "-shm"):
                    sidecar = Path(str(self.db_path) + suffix)
                    if sidecar.exists():
                        sidecar.unlink()
                os.replace(snapshot, self.db_path)
                if self.files_dir.exists():
                    os.replace(self.files_dir, previous_dir / "files")
                restored_files = restore_dir / "files"
                if restored_files.exists():
                    os.replace(restored_files, self.files_dir)
                else:
                    self.files_dir.mkdir(parents=True, exist_ok=True)
                connection = connect(self.db_path)
                try:
                    connection.execute(
                        "INSERT OR REPLACE INTO app_meta (key, value) VALUES ('last_restore', ?)",
                        (filename,),
                    )
                    connection.commit()
                finally:
                    connection.close()
                shutil.rmtree(previous_dir, ignore_errors=True)
            except Exception:
                if self.db_path.exists():
                    self.db_path.unlink()
                backup_db = previous_dir / self.db_path.name
                if backup_db.exists():
                    os.replace(backup_db, self.db_path)
                if (previous_dir / "files").exists():
                    if self.files_dir.exists():
                        shutil.rmtree(self.files_dir)
                    os.replace(previous_dir / "files", self.files_dir)
                raise
            finally:
                shutil.rmtree(restore_dir, ignore_errors=True)
                shutil.rmtree(previous_dir, ignore_errors=True)

    def safe_path(self, filename: str) -> Path:
        path = (self.backups_dir / filename).resolve()
        if path.parent != self.backups_dir.resolve() or not path.is_file():
            raise ValueError("Sauvegarde introuvable")
        return path


def start_scheduler(manager: BackupManager) -> threading.Thread:
    stop = threading.Event()

    def run() -> None:
        try:
            if not manager.list():
                manager.create()
        except Exception:
            pass
        while not stop.wait(300):
            try:
                connection = connect(manager.db_path)
                try:
                    row = connection.execute("SELECT value FROM app_meta WHERE key = 'backup_time'").fetchone()
                    retention_row = connection.execute("SELECT value FROM app_meta WHERE key = 'backup_retention'").fetchone()
                    latest = connection.execute("SELECT created_at FROM backups ORDER BY created_at DESC, id DESC LIMIT 1").fetchone()
                finally:
                    connection.close()
                backup_time = time.fromisoformat(row["value"]) if row else time(3, 0)
                now = datetime.now(UTC)
                today_stamp = now.strftime("%Y-%m-%d")
                if now.time() >= backup_time and (not latest or not latest["created_at"].startswith(today_stamp)):
                    manager.create(int(retention_row["value"]) if retention_row else 14)
            except Exception:
                continue

    thread = threading.Thread(target=run, name="comida-backups", daemon=True)
    thread.stop = stop.set
    thread.start()
    return thread
