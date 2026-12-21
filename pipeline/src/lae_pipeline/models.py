"""Row types shared across the pipeline. Field names mirror the curated tables
in the design spec (section 4.8) so Parquet and UC schemas stay aligned."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class FetchMeta:
    source_id: str
    url: str
    retrieved_at: str
    sha256: str
    file_path: Path
    http_status: int


@dataclass(frozen=True)
class SourceRegistryEntry:
    source_id: str
    name: str
    url: str
    license: str
    redistributable: bool
    release_version: str
    retrieved_at: str
    sha256: str
    citation: str = ""


@dataclass(frozen=True)
class QAIssue:
    release_id: str
    source_id: str
    identifier: str
    issue_type: str
    detail: str


@dataclass(frozen=True)
class LanguageRecord:
    language_key: str
    glottocode: str
    iso639_3: str | None
    name: str
    family_key: str | None
    family_name: str
    macroarea: str | None
    classification_path: tuple[str, ...]
    classification_names: tuple[str, ...]
    aes_status: str | None
    in_scope: bool
    scope_exclusion_reason: str | None
    macrolanguage: str | None = None  # ISO 639-3 macrolanguage grouping this language, if any


@dataclass(frozen=True)
class CountryRecord:
    country_key: str
    iso2: str
    name: str
    wb_region_code: str
    wb_region_name: str
    region_version: str


@dataclass(frozen=True)
class CountryLanguageRecord:
    country_key: str
    language_key: str
    association_type: str
    source_id: str


@dataclass(frozen=True)
class IndicatorObservation:
    language_key: str
    indicator_id: str
    value: float | str | None
    unit: str
    observed_at: str | None
    source_id: str
    release_id: str
    missing_reason: str | None
    method_version: str


@dataclass(frozen=True)
class OpusCorpusRow:
    language_key: str
    corpus: str
    version: str
    alignment_pairs: int | None
    source_tokens: int | None
    target_tokens: int | None


@dataclass(frozen=True)
class ScriptWordsRow:
    language_key: str
    script: str
    words: int


@dataclass(frozen=True)
class ClassificationRecord:
    language_key: str
    tier: str
    basis_indicator: str | None
    basis_value: float | None
    method_version: str
    release_id: str
    plottable: bool
    unplotted_reason: str | None
