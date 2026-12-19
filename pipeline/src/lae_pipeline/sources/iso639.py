"""SIL ISO 639-3 code table: ISO 639-1 to 639-3 mapping (OPUS uses 639-1) and
macrolanguage flags, so macrolanguage codes are reported rather than merged."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import requests

from lae_pipeline.config import PipelineConfig
from lae_pipeline.http import download
from lae_pipeline.models import FetchMeta
from lae_pipeline.schema import read_source_csv

SOURCE_ID = "iso639_3"
FILE = "iso-639-3.tab"
URL = "https://iso639-3.sil.org/sites/iso639-3/files/downloads/" + FILE
COLUMNS = ("Id", "Part1", "Scope", "Ref_Name")
MACROLANGUAGE = "M"


@dataclass(frozen=True)
class Iso639Table:
    part1_to_part3: dict[str, str]
    macrolanguages: frozenset[str]
    names: dict[str, str]


def fetch_iso639(session: requests.Session, cfg: PipelineConfig) -> list[FetchMeta]:
    return [download(session, URL, cfg.raw_dir / "iso639" / cfg.release_id / FILE, SOURCE_ID)]


def load_iso639(raw_dir: Path, release: str) -> Iso639Table:
    df = read_source_csv(raw_dir / "iso639" / release / FILE, COLUMNS, SOURCE_ID, sep="\t")
    return Iso639Table(
        part1_to_part3={r.Part1: r.Id for r in df.itertuples(index=False) if r.Part1},
        macrolanguages=frozenset(df.loc[df["Scope"] == MACROLANGUAGE, "Id"]),
        names=dict(zip(df["Id"], df["Ref_Name"])),
    )
