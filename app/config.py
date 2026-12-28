import os
from pathlib import Path


def data_dir_from_env() -> Path:
    return Path(os.environ.get("COMIDA_DATA_DIR", str(Path.cwd() / "data"))).expanduser().resolve()


def host_from_env() -> str:
    return os.environ.get("COMIDA_HOST", "127.0.0.1")


def port_from_env() -> int:
    return int(os.environ.get("COMIDA_PORT", "8000"))
