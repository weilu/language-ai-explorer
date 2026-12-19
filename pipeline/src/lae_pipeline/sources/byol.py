"""BYOL language digital presence (Microsoft, MIT): global speaker estimates and
the English corpus size, which FineWeb2 does not cover."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import requests

from lae_pipeline.config import PipelineConfig
from lae_pipeline.http import download
from lae_pipeline.models import FetchMeta
from lae_pipeline.schema import read_source_csv

SOURCE_ID = "byol"
FILE = "language_digital_presence.csv"
URL = "https://raw.githubusercontent.com/microsoft/byol/{commit}/data/" + FILE
COLUMNS = ("lang_code", "number_of_speakers", "corpus_size", "corpus_metric_used", "cluster_class", "family")


@dataclass(frozen=True)
class ByolRow:
    iso639_3: str
    speakers: int | None
    corpus_words: int
    cluster: int
    family: str


def fetch_byol(session: requests.Session, cfg: PipelineConfig) -> list[FetchMeta]:
    dest = cfg.raw_dir / SOURCE_ID / cfg.byol_commit / FILE
    return [download(session, URL.format(commit=cfg.byol_commit), dest, SOURCE_ID)]


def load_byol(raw_dir: Path, commit: str) -> dict[str, ByolRow]:
    df = read_source_csv(raw_dir / SOURCE_ID / commit / FILE, COLUMNS, SOURCE_ID)
    return {
        row.lang_code: ByolRow(
            iso639_3=row.lang_code,
            speakers=int(float(row.number_of_speakers)) if row.number_of_speakers else None,
            corpus_words=int(float(row.corpus_size)),
            cluster=int(row.cluster_class),
            family=row.family,
        )
        for row in df.itertuples(index=False)
    }
