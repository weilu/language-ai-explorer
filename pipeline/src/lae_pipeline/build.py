"""`lae build`: loads every source from a raw snapshot, harmonises and
classifies, and writes the curated tables (Parquet here; Delta in Unity Catalog
when run on Databricks)."""
from __future__ import annotations

import hashlib
import json
import shutil
from dataclasses import asdict, dataclass, is_dataclass
from importlib import metadata
from pathlib import Path

import pandas as pd

from lae_pipeline.aggregate import aggregate_geographies
from lae_pipeline.classify import classify_languages
from lae_pipeline.config import PipelineConfig
from lae_pipeline.fsutil import recover_dir, replace_dir
from lae_pipeline.harmonize import build_country_languages, build_languages
from lae_pipeline.http import MANIFEST, sha256
from lae_pipeline.models import IndicatorObservation, SourceRegistryEntry
from lae_pipeline.names import NameIndex
from lae_pipeline.population import compute_population_indicators
from lae_pipeline.references import build_reference_observations
from lae_pipeline.registry import SOURCES
from lae_pipeline.similarity import SIMILARITY_METRICS, genealogical_relatives, top_k_neighbours
from lae_pipeline.sources import byol, fineweb2, glottolog, iso639, joshi, omt, opus, undata, worldbank
from lae_pipeline.sources.equate import load_equate
from lae_pipeline.sources.nllb import load_nllb_2022
from lae_pipeline.sources.urielplus_source import load_feature_matrices


TABLES = (
    "source_registry", "languages", "countries", "country_languages", "indicator_observations",
    "language_classification", "country_aggregates", "region_aggregates", "country_population_indicator",
    "census_language_population", "language_similarity", "language_relatives", "opus_corpora",
    "fineweb2_scripts", "qa_issues",
)


RELEASE_INFO = "_release.json"


class ModeMismatchError(ValueError):
    pass


@dataclass(frozen=True)
class BuildResult:
    release_id: str
    tables: dict[str, Path]
    qa_count: int
    mode: str = "production"

    @classmethod
    def load(cls, cfg: PipelineConfig) -> BuildResult:
        """The result of an earlier `lae build` for cfg.release_id, read back from
        the curated directory so build and export can run as separate steps."""
        recover_dir(cfg.curated_dir / cfg.release_id)
        tables = {name: cfg.curated_dir / cfg.release_id / f"{name}.parquet" for name in TABLES}
        missing = [name for name, path in tables.items() if not path.exists()]
        if missing:
            raise FileNotFoundError(f"release {cfg.release_id}: run `lae build` first (missing {missing})")
        info = cfg.curated_dir / cfg.release_id / RELEASE_INFO
        if not info.exists():
            raise FileNotFoundError(f"release {cfg.release_id}: {RELEASE_INFO} missing; rebuild with `lae build`")
        mode = json.loads(info.read_text())["mode"]
        return cls(cfg.release_id, tables, len(pd.read_parquet(tables["qa_issues"])), mode)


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


def _retrieved_at(path: Path) -> str:
    """Retrieval time from the directory's _fetch.json: a list of download
    entries written by `lae fetch`, or a single object for manual and one-time
    snapshots (EQUATE records `provided_at`)."""
    manifest = path.parent / MANIFEST
    if not manifest.exists():
        return ""
    data = json.loads(manifest.read_text())
    if isinstance(data, dict):
        return data.get("retrieved_at") or data.get("provided_at", "")
    return {e["file_path"]: e for e in data}.get(path.name, {}).get("retrieved_at", "")


def _fingerprint(paths: list[Path]) -> str:
    """One checksum over every file a source contributes, so a change to any
    consumed file changes the recorded source version."""
    files = sorted(p for p in paths if p.is_file())
    if not files:
        return ""
    if len(files) == 1:
        return sha256(files[0])
    digest = "\n".join(f"{p.name}:{sha256(p)}" for p in files)
    return hashlib.sha256(digest.encode()).hexdigest()


def _registry(cfg: PipelineConfig) -> list[SourceRegistryEntry]:
    opus_dir = cfg.raw_dir / "opus" / cfg.snapshot_date
    files = {
        "glottolog": ([f.path(cfg.raw_dir, cfg.glottolog_release) for f in glottolog.FILES.values()],
                      cfg.glottolog_release),
        "worldbank": ([cfg.raw_dir / "worldbank" / cfg.snapshot_date / "countries.json"], cfg.snapshot_date),
        "fineweb2": ([fineweb2.FILE.path(cfg.raw_dir, cfg.fineweb2_commit)], cfg.fineweb2_commit),
        "byol": ([byol.FILE.path(cfg.raw_dir, cfg.byol_commit)], cfg.byol_commit),
        "iso639_3": ([iso639.FILE.path(cfg.raw_dir, cfg.snapshot_date)], cfg.snapshot_date),
        "equate": ([cfg.equate_path], cfg.equate_file),
        "joshi2020": ([joshi.FILE.path(cfg.raw_dir, cfg.joshi_commit)], cfg.joshi_commit),
        "nllb2022": ([cfg.nllb_path], "arXiv:2207.04672v3"),
        "omt": ([omt.FILE.path(cfg.raw_dir, cfg.omt_commit)], cfg.omt_commit),
        "opus": ([opus_dir / "languages.json", *(opus_dir / "pairs").glob("*.json")], cfg.snapshot_date),
        "urielplus": ([], metadata.version("urielplus")),
        # The reviewed crosswalk changes census results, so it is part of the input.
        "undata_pop_language": ([cfg.census_path, cfg.crosswalk_path], cfg.undata_snapshot),
    }
    return [
        SourceRegistryEntry(source_id, info.name, info.url, info.license, info.redistributable, version,
                            _retrieved_at(paths[0]) if paths else "", _fingerprint(paths), info.citation)
        for source_id, info in SOURCES.items()
        for paths, version in [files[source_id]]
    ]


def _observation_frame(rows: list[IndicatorObservation]) -> pd.DataFrame:
    """Splits the mixed-type value into typed columns so the table has a stable
    schema in Parquet and Delta."""
    df = pd.DataFrame([asdict(r) for r in rows])
    numeric = df["value"].map(lambda v: isinstance(v, (int, float)) and not isinstance(v, bool))
    df["value_num"] = df["value"].where(numeric).astype("float64")
    df["value_text"] = df["value"].where(df["value"].map(lambda v: isinstance(v, str))).astype("string")
    return df.drop(columns=["value"])


def _frame(rows) -> pd.DataFrame:
    return pd.DataFrame([asdict(r) if is_dataclass(r) else r for r in rows])


def build(cfg: PipelineConfig) -> BuildResult:
    raw, rid = cfg.raw_dir, cfg.release_id
    tables = glottolog.load_glottolog(raw, cfg.glottolog_release)
    languages, qa = build_languages(tables, rid)
    countries = worldbank.load_worldbank_countries(raw, cfg.snapshot_date)
    links, issues = build_country_languages(tables, languages, countries, rid)
    qa += issues

    iso = iso639.load_iso639(raw, cfg.snapshot_date)
    fw2 = fineweb2.load_fineweb2(raw, cfg.fineweb2_commit)
    classified = classify_languages(languages, fw2, byol.load_byol(raw, cfg.byol_commit), iso, rid)
    observations = list(classified.observations)
    qa += classified.qa

    name_index = NameIndex.from_glottolog(tables, languages)
    reference_obs, issues = build_reference_observations(
        languages, name_index, iso, load_equate(cfg.equate_path), joshi.load_joshi(raw, cfg.joshi_commit),
        load_nllb_2022(cfg.nllb_path), omt.load_omt(raw, cfg.omt_commit), rid)
    observations += reference_obs
    qa += issues

    opus_obs, corpora, issues = opus.load_opus(raw, cfg.snapshot_date, iso, languages, rid)
    observations += opus_obs
    qa += issues

    similarity, issues = top_k_neighbours(load_feature_matrices(SIMILARITY_METRICS), languages, release_id=rid)
    qa += issues
    relatives = genealogical_relatives(languages)

    census, issues = undata.load_undata_population(cfg.census_path, countries, rid)
    qa += issues
    population, census_rows, issues = compute_population_indicators(
        census, cfg.crosswalk_path, name_index, links, classified.classifications, rid)
    qa += issues

    aggregates = aggregate_geographies(links, countries, classified.classifications)
    iso_to_key = {lang.iso639_3: lang.language_key for lang in languages if lang.in_scope and lang.iso639_3}

    frames = {
        "source_registry": _frame(_registry(cfg)),
        "languages": _frame(languages),
        "countries": _frame(countries),
        "country_languages": _frame(links),
        "indicator_observations": _observation_frame(observations),
        "language_classification": _frame(classified.classifications),
        "country_aggregates": _frame(a for a in aggregates if a.geo_type == "country").assign(release_id=rid),
        "region_aggregates": _frame(a for a in aggregates if a.geo_type == "region").assign(release_id=rid),
        "country_population_indicator": _frame(population).assign(release_id=rid),
        "census_language_population": _frame(census_rows).assign(source_id=undata.SOURCE_ID),
        "language_similarity": _frame(similarity),
        "language_relatives": _frame(relatives),
        "opus_corpora": _frame(OpusCorpusRow(key, c.corpus, c.version, c.alignment_pairs, c.source_tokens,
                                             c.target_tokens) for key, cs in corpora.items() for c in cs),
        "fineweb2_scripts": _frame(ScriptWordsRow(iso_to_key[code], script, words)
                                   for code, lang in fw2.items() if code in iso_to_key
                                   for script, words in lang.by_script.items()),
        "qa_issues": _frame(qa),
    }
    if set(frames) != set(TABLES):
        raise RuntimeError(f"build produced {sorted(frames)}, expected {sorted(TABLES)}")
    final = cfg.curated_dir / rid
    # Tables are written to a staging directory and swapped in together, so a
    # failed rebuild never leaves a release with a mix of old and new tables.
    staging = cfg.curated_dir / f"{rid}.staging"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    for name, df in frames.items():
        df.to_parquet(staging / f"{name}.parquet", index=False)
    # The mode travels with the curated release so a later export can't relabel it.
    (staging / RELEASE_INFO).write_text(json.dumps({"release_id": rid, "mode": cfg.mode}))
    # Export history accumulates across rebuilds of the same release, including
    # one whose last promotion was interrupted.
    recover_dir(final)
    history = final / "publication_releases.parquet"
    if history.exists():
        shutil.copy2(history, staging / history.name)
    replace_dir(staging, final)
    return BuildResult(rid, {name: final / f"{name}.parquet" for name in frames}, len(qa), cfg.mode)
