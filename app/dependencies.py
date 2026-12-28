from collections.abc import Generator

from fastapi import Request

from .backups import BackupManager
from .database import connect


def get_db(request: Request) -> Generator:
    connection = connect(request.app.state.db_path)
    try:
        yield connection
    finally:
        connection.close()


def get_backup_manager(request: Request) -> BackupManager:
    return request.app.state.backup_manager
