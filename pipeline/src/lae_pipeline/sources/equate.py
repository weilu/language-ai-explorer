"""EQUATE (Occhini et al. 2026, CC BY-SA 4.0): only the AI Resources sub-index and
its underlying measures. The overall readiness score and the socioeconomic and
infrastructure sub-indices are deliberately never loaded (design spec section 2)."""
from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from lae_pipeline.schema import read_source_csv

SOURCE_ID = "equate"
KEY = "glottocode"
SUBINDEX = "AI_resource_readiness"
EQUATE_MEASURES = (
    "dictionary_exists",
    "bible_exists",
    "cc_gb",
    "archival_gb",
    "datasets_n",
    "wiki_articles_n",
    "opus_gb",
    "xeus_gb",
    "wikitongues_gb",
    "models_n",
    "models_mean_downloads",
    "models_earliest_date",
    "wiki_active_users",
)
COLUMNS = (KEY, SUBINDEX, *EQUATE_MEASURES)

log = logging.getLogger(__name__)


def load_equate(path: Path) -> pd.DataFrame:
    if not path.exists():
        log.warning("EQUATE file %s not found; EQUATE indicators will be unavailable", path)
        return pd.DataFrame(columns=list(COLUMNS))
    # utf-8-sig tolerates a BOM if a re-download is saved by a spreadsheet tool.
    df = read_source_csv(path, COLUMNS, SOURCE_ID, encoding="utf-8-sig")
    return df[list(COLUMNS)]
