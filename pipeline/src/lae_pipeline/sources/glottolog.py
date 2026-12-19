"""Glottolog CLDF: the language universe, family tree and country associations."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import requests

from lae_pipeline.config import PipelineConfig
from lae_pipeline.models import FetchMeta
from lae_pipeline.schema import read_source_csv
from lae_pipeline.sources.pinned import PinnedFile

SOURCE_ID = "glottolog"
FILES = {
    name: PinnedFile(SOURCE_ID, SOURCE_ID, name,
                     "https://raw.githubusercontent.com/glottolog/glottolog-cldf/{version}/cldf/" + name)
    for name in ("languages.csv", "values.csv", "names.csv")
}
LANGUAGE_COLUMNS = ("ID", "Name", "Macroarea", "ISO639P3code", "Level", "Countries", "Family_ID")
VALUE_COLUMNS = ("Language_ID", "Parameter_ID", "Value")
NAME_COLUMNS = ("Language_ID", "Name")


@dataclass(frozen=True)
class GlottologTables:
    languages: pd.DataFrame
    categories: dict[str, str]
    aes: dict[str, str]
    classification: dict[str, list[str]]
    names: pd.DataFrame


def fetch_glottolog(session: requests.Session, cfg: PipelineConfig) -> list[FetchMeta]:
    return [f.fetch(session, cfg.raw_dir, cfg.glottolog_release) for f in FILES.values()]


def load_glottolog(raw_dir: Path, release: str) -> GlottologTables:
    def read(name: str, columns: tuple[str, ...]) -> pd.DataFrame:
        return read_source_csv(FILES[name].path(raw_dir, release), columns, SOURCE_ID)

    languages = read("languages.csv", LANGUAGE_COLUMNS)
    values = read("values.csv", VALUE_COLUMNS)
    names = read("names.csv", NAME_COLUMNS)

    def param(parameter_id: str) -> pd.Series:
        rows = values[values["Parameter_ID"] == parameter_id]
        return rows.set_index("Language_ID")["Value"]

    return GlottologTables(
        languages=languages,
        categories=param("category").to_dict(),
        aes=param("aes").to_dict(),
        classification={k: v.split("/") for k, v in param("classification").items() if v},
        names=names,
    )
