"""Glottolog CLDF: the language universe, family tree and country associations."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import requests

from lae_pipeline.config import PipelineConfig
from lae_pipeline.http import download
from lae_pipeline.models import FetchMeta
from lae_pipeline.schema import read_source_csv

SOURCE_ID = "glottolog"
BASE_URL = "https://raw.githubusercontent.com/glottolog/glottolog-cldf/{release}/cldf/{name}"
FILES = ("languages.csv", "values.csv", "names.csv")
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


def release_dir(raw_dir: Path, release: str) -> Path:
    return raw_dir / SOURCE_ID / release


def fetch_glottolog(session: requests.Session, cfg: PipelineConfig) -> list[FetchMeta]:
    dest = release_dir(cfg.raw_dir, cfg.glottolog_release)
    return [
        download(session, BASE_URL.format(release=cfg.glottolog_release, name=name), dest / name, SOURCE_ID)
        for name in FILES
    ]


def load_glottolog(raw_dir: Path, release: str) -> GlottologTables:
    src = release_dir(raw_dir, release)
    languages = read_source_csv(src / "languages.csv", LANGUAGE_COLUMNS, SOURCE_ID)
    values = read_source_csv(src / "values.csv", VALUE_COLUMNS, SOURCE_ID)
    names = read_source_csv(src / "names.csv", NAME_COLUMNS, SOURCE_ID)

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
