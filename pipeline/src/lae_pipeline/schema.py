from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

import pandas as pd


class SourceSchemaError(ValueError):
    pass


def require_columns(df: pd.DataFrame, required: Iterable[str], source_id: str) -> None:
    missing = set(required) - set(df.columns)
    if missing:
        raise SourceSchemaError(f"{source_id}: missing columns {sorted(missing)}")


def read_source_csv(path: Path, required: Iterable[str], source_id: str, **kwargs) -> pd.DataFrame:
    """Reads every column as text so codes like ISO 'nan' or leading zeros survive;
    callers convert numeric columns explicitly."""
    df = pd.read_csv(path, dtype=str, keep_default_na=False, **kwargs)
    require_columns(df, required, source_id)
    return df
