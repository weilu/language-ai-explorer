"""Pinned source releases and paths. Changing a pin changes the data release,
so pins live here rather than in the source modules."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Literal

REPO_ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class PipelineConfig:
    release_id: str = field(default_factory=lambda: date.today().isoformat())
    # Version for sources pinned by retrieval date (World Bank, ISO 639-3, OPUS).
    snapshot_date: str = field(default_factory=lambda: date.today().isoformat())
    mode: Literal["production", "fixture"] = "production"
    raw_dir: Path = REPO_ROOT / "data" / "raw"
    manual_dir: Path = REPO_ROOT / "data" / "manual"
    reference_dir: Path = REPO_ROOT / "data" / "reference"
    curated_dir: Path = REPO_ROOT / "build" / "curated"
    dist_dir: Path = REPO_ROOT / "dist"

    glottolog_release: str = "v5.4"
    fineweb2_commit: str = "d0defb24f193bb9a5a11b8b14524a03c4858e1b6"
    byol_commit: str = "54c7597b9588a55ed5a586723095c6f522458b36"
    joshi_commit: str = "3de11b764f272a397028b31daf1900af84acac99"
    omt_commit: str = "f7e8295785a6ce1bb7d22910bc0dc2362186a29f"
    urielplus_version: str = "1.3.3"
    undata_snapshot: str = "2026-12-19"
    equate_file: str = "equate_index_data_2026-12-19.csv"

    @property
    def equate_path(self) -> Path:
        return self.manual_dir / "equate" / self.equate_file

    @property
    def nllb_path(self) -> Path:
        return self.reference_dir / "nllb_2022_table1.csv"

    @property
    def crosswalk_path(self) -> Path:
        return self.reference_dir / "census_language_crosswalk.csv"

    @property
    def census_path(self) -> Path:
        return self.raw_dir / "undata_pop_language" / self.undata_snapshot / "population_by_language.csv"
