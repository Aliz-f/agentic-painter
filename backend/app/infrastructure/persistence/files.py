"""Atomic local file publication and validated run paths."""

import os
import re
from pathlib import Path
from uuid import uuid4


def valid_run_id(run_id: str) -> str:
    if not isinstance(run_id, str) or not re.fullmatch(r"[0-9a-f]{32}", run_id):
        raise ValueError("Invalid run ID.")
    return run_id


def sync_directory(path: Path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def atomic_write(target: Path, content: bytes, *, immutable: bool = False):
    if target.is_symlink() or (immutable and target.exists()):
        raise RuntimeError("Refusing to overwrite immutable evidence or a symbolic link.")
    temporary = target.parent / f".{target.name}.{uuid4().hex}.tmp"
    try:
        with temporary.open("xb") as file:
            file.write(content)
            file.flush()
            os.fsync(file.fileno())
        temporary.replace(target)
        sync_directory(target.parent)
    finally:
        temporary.unlink(missing_ok=True)
