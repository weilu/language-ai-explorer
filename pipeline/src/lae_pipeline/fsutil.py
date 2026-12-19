"""Filesystem replacement that never leaves the last good output missing or
half-written when a step fails."""
from __future__ import annotations

import shutil
from pathlib import Path

import pandas as pd


def replace_dir(staging: Path, final: Path) -> None:
    """Moves staging into final's place, restoring the previous final if the
    move fails."""
    backup = final.with_name(final.name + ".previous")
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
