"""NLLB 2022 resource levels (Table 1 of arXiv:2207.04672), extracted once into a
committed CSV by scripts/one_time/extract_nllb_table1.py."""
from __future__ import annotations

from pathlib import Path

from lae_pipeline.schema import read_source_csv

SOURCE_ID = "nllb2022"
FILE = "nllb_2022_table1.csv"


def load_nllb_2022(path: Path) -> dict[str, str]:
    df = read_source_csv(path, ("code", "level"), SOURCE_ID)
    return dict(zip(df["code"], df["level"]))
