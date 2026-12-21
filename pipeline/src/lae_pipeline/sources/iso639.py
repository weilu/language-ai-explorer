"""SIL ISO 639-3 code table: ISO 639-1 to 639-3 mapping (OPUS uses 639-1) and
macrolanguage flags, so macrolanguage codes are reported rather than merged.
The macrolanguage table says which individual languages each one groups."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import requests

from lae_pipeline.config import PipelineConfig
from lae_pipeline.models import FetchMeta
from lae_pipeline.schema import read_source_csv
from lae_pipeline.sources.pinned import PinnedFile

SOURCE_ID = "iso639_3"
FILE = PinnedFile(SOURCE_ID, "iso639", "iso-639-3.tab",
                  "https://iso639-3.sil.org/sites/iso639-3/files/downloads/iso-639-3.tab")
MACRO_FILE = PinnedFile(SOURCE_ID, "iso639", "iso-639-3-macrolanguages.tab",
                        "https://iso639-3.sil.org/sites/iso639-3/files/downloads/iso-639-3-macrolanguages.tab")
COLUMNS = ("Id", "Part1", "Scope", "Ref_Name")
MACRO_COLUMNS = ("M_Id", "I_Id")
MACROLANGUAGE = "M"


@dataclass(frozen=True)
class Iso639Table:
    part1_to_part3: dict[str, str]
    macrolanguages: frozenset[str]
    names: dict[str, str]
    macrolanguage_of: dict[str, str]


def fetch_iso639(session: requests.Session, cfg: PipelineConfig) -> list[FetchMeta]:
    return [f.fetch(session, cfg.raw_dir, cfg.snapshot_date) for f in (FILE, MACRO_FILE)]


def load_iso639(raw_dir: Path, release: str) -> Iso639Table:
    df = read_source_csv(FILE.path(raw_dir, release), COLUMNS, SOURCE_ID, sep="\t")
    macro = read_source_csv(MACRO_FILE.path(raw_dir, release), MACRO_COLUMNS, SOURCE_ID, sep="\t")
    return Iso639Table(
        part1_to_part3={r.Part1: r.Id for r in df.itertuples(index=False) if r.Part1},
        macrolanguages=frozenset(df.loc[df["Scope"] == MACROLANGUAGE, "Id"]),
        names=dict(zip(df["Id"], df["Ref_Name"])),
        macrolanguage_of=dict(zip(macro["I_Id"], macro["M_Id"])),
    )
