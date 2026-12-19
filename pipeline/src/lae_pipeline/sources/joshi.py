"""Joshi et al. (2020) language taxonomy, classes 0-5: a fixed historical
reference, not comparable to BYOL tiers. The file is keyed by English name only."""
from __future__ import annotations

from pathlib import Path

import requests

from lae_pipeline.config import PipelineConfig
from lae_pipeline.http import download
from lae_pipeline.models import FetchMeta
from lae_pipeline.schema import SourceSchemaError

SOURCE_ID = "joshi2020"
FILE = "lang2tax.txt"
URL = "https://raw.githubusercontent.com/microsoft/Vibhasha/{commit}/scripts/" + FILE


def fetch_joshi(session: requests.Session, cfg: PipelineConfig) -> list[FetchMeta]:
    dest = cfg.raw_dir / "joshi" / cfg.joshi_commit / FILE
    return [download(session, URL.format(commit=cfg.joshi_commit), dest, SOURCE_ID)]


def load_joshi(raw_dir: Path, commit: str) -> list[tuple[str, int]]:
    rows = []
    for line in (raw_dir / "joshi" / commit / FILE).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        name, _, klass = line.rpartition(",")
        if not name or not klass.strip().isdigit():
            raise SourceSchemaError(f"{SOURCE_ID}: expected 'name,class' but got {line!r}")
        rows.append((name, int(klass)))
    return rows
