"""FineWeb2 word counts per language (HuggingFace, ODC-By). BYOL's corpus sizes
are exactly these sums, which is why tiers are computed from this source."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import requests

from lae_pipeline.config import PipelineConfig
from lae_pipeline.http import download
from lae_pipeline.models import FetchMeta
from lae_pipeline.schema import read_source_csv

SOURCE_ID = "fineweb2"
FILE = "fineweb2-language-distribution.csv"
URL = "https://raw.githubusercontent.com/huggingface/fineweb-2/{commit}/" + FILE
COLUMNS = ("subset", "split", "code", "script", "words")


@dataclass(frozen=True)
class FineWeb2Language:
    iso639_3: str
    words: int
    by_script: dict[str, int]


def fetch_fineweb2(session: requests.Session, cfg: PipelineConfig) -> list[FetchMeta]:
    dest = cfg.raw_dir / SOURCE_ID / cfg.fineweb2_commit / FILE
    return [download(session, URL.format(commit=cfg.fineweb2_commit), dest, SOURCE_ID)]


def load_fineweb2(raw_dir: Path, commit: str) -> dict[str, FineWeb2Language]:
    df = read_source_csv(raw_dir / SOURCE_ID / commit / FILE, COLUMNS, SOURCE_ID)
    # `_removed` subsets hold documents FineWeb2 filtered out; "-" means the
    # count was not reported, which is missing rather than zero.
    df = df[~df["subset"].str.endswith("_removed") & df["words"].str.isdigit()]
    by_script: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for row in df.itertuples(index=False):
        by_script[row.code][row.script] += int(row.words)
    return {
        code: FineWeb2Language(code, sum(scripts.values()), dict(scripts))
        for code, scripts in by_script.items()
    }
