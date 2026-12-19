"""Filesystem replacement that never leaves the last good output missing or
half-written when a step fails."""
from __future__ import annotations

import shutil
from pathlib import Path

import pandas as pd


def _backup(final: Path) -> Path:
    return final.with_name(final.name + ".previous")


def recover_dir(final: Path) -> None:
    """Undoes a promotion interrupted after final was moved aside: the backup
    is then the only good copy and must be restored, not deleted."""
    backup = _backup(final)
    if backup.exists() and not final.exists():
        backup.rename(final)


def replace_dir(staging: Path, final: Path) -> None:
    """Moves staging into final's place, restoring the previous final if the
    move fails."""
    recover_dir(final)
    backup = _backup(final)
    if backup.exists():
        shutil.rmtree(backup)
    if final.exists():
        final.rename(backup)
    try:
        staging.rename(final)
    except OSError:
        if backup.exists():
            backup.rename(final)
        raise
    shutil.rmtree(backup, ignore_errors=True)


def write_parquet_atomic(df: pd.DataFrame, path: Path) -> None:
    tmp = path.with_name(path.name + ".part")
    df.to_parquet(tmp, index=False)
    tmp.replace(path)
