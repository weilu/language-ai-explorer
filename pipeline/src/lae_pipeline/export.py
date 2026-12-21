"""`lae export`: turns one validated release's curated tables into the static
publication bundle the frontend reads (dist/data). Only redistributable
sources are published; everything else is withheld and listed in the manifest."""
from __future__ import annotations

import json
import math
import shutil
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from lae_pipeline.build import BuildResult, ModeMismatchError
from lae_pipeline.config import PipelineConfig
from lae_pipeline.fsutil import replace_dir, write_parquet_atomic
from lae_pipeline.http import sha256
from lae_pipeline.sources.equate import EQUATE_MEASURES

SCHEMA_VERSION = "1"
WITHHELD = "not_licensed_for_publication"
# Nulls carry this reason unless a "missing" map says otherwise.
DEFAULT_MISSING = "no_observation"
# Sources confined to specific fields, which can be withheld field by field.
# Every other source feeds tiers, aggregates or shared detail, so the export
# refuses to run if one of them is not redistributable.
FIELD_SOURCES = {
    "opus_pairs": "opus",
    "joshi_class": "joshi2020",
    "nllb2022_level": "nllb2022",
    "omt_level": "omt",
    "equate_ai_resources": "equate",
}
# Detail-file sections governed by a field-level source.
DETAIL_SOURCES = {"opus_corpora": "opus", "equate": "equate"}
INDICATOR_FIELDS = {
    "byol_speakers": "speakers",
    "opus_en_pairs_raw": "opus_pairs",
    "joshi_class": "joshi_class",
    "nllb2022_level": "nllb2022_level",
    "omt_level": "omt_level",
    "equate_ai_resources": "equate_ai_resources",
}
SHARE_ALIKE = ("CC BY-SA 4.0 (Attribution-ShareAlike): derived data published here from this source is "
               "shared under the same licence. https://creativecommons.org/licenses/by-sa/4.0/")


class UnpublishableSourceError(RuntimeError):
    pass


def _clean(value):
    """JSON-safe scalar: NaN/None -> None, whole floats -> int, numpy -> Python."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, float) and value.is_integer() and abs(value) < 2**53:
        return int(value)
    return value


def _clean_record(record: dict) -> dict:
    return {k: _clean(v) for k, v in record.items()}


def _write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")


def _observations(df: pd.DataFrame) -> tuple[dict[str, dict[str, object]], dict[str, dict[str, str]]]:
    """Values and non-default missing reasons per language and indicator."""
    values: dict[str, dict[str, object]] = defaultdict(dict)
    reasons: dict[str, dict[str, str]] = defaultdict(dict)
    for row in df.itertuples(index=False):
        value = row.value_text if isinstance(row.value_text, str) else _clean(row.value_num)
        values[row.language_key][row.indicator_id] = value
        if value is None and isinstance(row.missing_reason, str) and row.missing_reason != DEFAULT_MISSING:
            reasons[row.language_key][row.indicator_id] = row.missing_reason
    return values, reasons


def _notice(registry: pd.DataFrame) -> str:
    lines = ["# Data sources and attribution", "",
             "This bundle integrates the following sources. Each value is shown as reported by its source;",
             "classifications are derived as described in the methodology.", ""]
    for row in registry.itertuples(index=False):
        if not row.redistributable:
            continue
        lines += [f"## {row.name}", "", f"- Licence: {row.license}", f"- Version: {row.release_version}",
                  f"- URL: {row.url}", f"- Citation: {row.citation}"]
        if "BY-SA" in row.license:
            lines.append(f"- {SHARE_ALIKE}")
        lines.append("")
    return "\n".join(lines)


def export_bundle(cfg: PipelineConfig, build: BuildResult) -> Path:
    if cfg.mode != build.mode:
        raise ModeMismatchError(f"release {build.release_id} was built in {build.mode} mode; "
                                f"refusing to export it as {cfg.mode}")
    t = {name: pd.read_parquet(path) for name, path in build.tables.items()}
    registry = t["source_registry"]
    allowed = set(registry.loc[registry["redistributable"], "source_id"])
    blocked = set(registry["source_id"]) - allowed
    unwithholdable = blocked - set(FIELD_SOURCES.values())
    if unwithholdable:
        raise UnpublishableSourceError(
            f"sources {sorted(unwithholdable)} are not redistributable and feed shared outputs; refusing to export")
    withheld = {field: WITHHELD for field, source in FIELD_SOURCES.items() if source in blocked}
    withheld |= {f"lang.{section}": WITHHELD for section, source in DETAIL_SOURCES.items() if source in blocked}

    final = cfg.dist_dir / "data"
    # Built in a staging directory and swapped in at the end, so a failed
    # export leaves the last good bundle in place.
    out = cfg.dist_dir / "data.staging"
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    languages = t["languages"][t["languages"]["in_scope"]]
    classification = t["language_classification"].set_index("language_key")
    observations, missing = _observations(t["indicator_observations"])
    countries_of: dict[str, list[str]] = defaultdict(list)
    for row in t["country_languages"].itertuples(index=False):
        countries_of[row.language_key].append(row.country_key)
    names = dict(zip(t["languages"]["language_key"], t["languages"]["name"]))
    # Ancestor nodes (families, subgroups) are not language rows; their names
    # travel with each language's classification path.
    for path, path_names in zip(t["languages"]["classification_path"], t["languages"]["classification_names"]):
        names.update(zip(path, path_names))

    language_rows = []
    for lang in languages.itertuples(index=False):
        c = classification.loc[lang.language_key]
        obs = observations.get(lang.language_key, {})
        row = {
            "key": lang.language_key, "name": lang.name, "iso": _clean(lang.iso639_3), "macrolanguage": _clean(lang.macrolanguage),
            "family": lang.family_name,
            "tier": c["tier"], "words": _clean(c["basis_value"]),
            "plottable": bool(c["plottable"]), "unplotted_reason": _clean(c["unplotted_reason"]),
            "countries": sorted(countries_of.get(lang.language_key, [])),
        }
        row.update({field: obs.get(indicator) for indicator, field in INDICATOR_FIELDS.items()})
        row.update({field: None for field in withheld if field in row})
        reasons = {field: missing[lang.language_key][indicator] for indicator, field in INDICATOR_FIELDS.items()
                   if indicator in missing.get(lang.language_key, {}) and field not in withheld}
        if reasons:
            row["missing"] = reasons
        language_rows.append(row)
    _write_json(out / "languages.json", language_rows)

    population = _indexed(t["country_population_indicator"], "country_key")
    aggregates = _indexed(t["country_aggregates"], "geo_key")
    country_rows = []
    for c in t["countries"].itertuples(index=False):
        pop = population.loc[c.country_key] if c.country_key in population.index else None
        agg = aggregates.loc[c.country_key] if c.country_key in aggregates.index else None
        country_rows.append({
            "key": c.country_key, "iso2": c.iso2, "name": c.name,
            "region_code": c.wb_region_code, "region_name": c.wb_region_name,
            "languages_total": _clean(agg["languages_total"]) if agg is not None else 0,
            "low_share": _clean(agg["low_share"]) if agg is not None else None,
            "population": (_clean_record(pop.to_dict()) | {"country_key": c.country_key})
            if pop is not None else None,
        })
    _write_json(out / "countries.json", country_rows)

    region_names = dict(zip(t["countries"]["wb_region_code"], t["countries"]["wb_region_name"]))
    members: dict[str, list[str]] = defaultdict(list)
    for c in t["countries"].itertuples(index=False):
        members[c.wb_region_code].append(c.country_key)
    _write_json(out / "regions.json", [
        {"key": r.geo_key, "name": region_names.get(r.geo_key, r.geo_key), "countries": sorted(members[r.geo_key]),
         "languages_total": _clean(r.languages_total), "low_share": _clean(r.low_share)}
        for r in t["region_aggregates"].itertuples(index=False)] if not t["region_aggregates"].empty else [])

    sources = [_clean_record(row) for row in registry.to_dict("records")]
    _write_json(out / "sources.json", sources)
    qa = t["qa_issues"]
    _write_json(out / "qa-summary.json", [
        {"source_id": s, "issue_type": i, "count": int(n)}
        for (s, i), n in qa.groupby(["source_id", "issue_type"]).size().items()] if not qa.empty else [])

    _write_language_details(out, t, languages, names, observations, missing, blocked)
    (out / "NOTICE.md").write_text(_notice(registry), encoding="utf-8")

    files = {str(p.relative_to(out)): sha256(p)
             for p in sorted(out.rglob("*")) if p.is_file()}
    built_at = datetime.now(timezone.utc).isoformat()
    _write_json(out / "manifest.json", {
        "release_id": build.release_id, "built_at": built_at, "mode": cfg.mode,
        "schema_version": SCHEMA_VERSION, "withheld": withheld, "default_missing_reason": DEFAULT_MISSING,
        "sources": sources,
        "files": files,
    })
    replace_dir(out, final)
    # Recorded only once the bundle is actually in place.
    _append_release(cfg, build, built_at, files, dict(zip(registry["source_id"], registry["release_version"])))
    return final


def _indexed(df: pd.DataFrame, column: str) -> pd.DataFrame:
    """An index lookup that tolerates an empty table written without columns."""
    return df.set_index(column) if column in df.columns else pd.DataFrame()


def _write_language_details(out: Path, t: dict[str, pd.DataFrame], languages: pd.DataFrame,
                            names: dict[str, str], observations: dict, missing: dict, blocked: set[str]) -> None:
    def grouped(name: str, column: str = "language_key") -> dict[str, pd.DataFrame]:
        df = t[name]
        return dict(tuple(df.groupby(column))) if column in df.columns else {}

    scripts, corpora, census = grouped("fineweb2_scripts"), grouped("opus_corpora"), \
        grouped("census_language_population")
    similarity, relatives = grouped("language_similarity", "source_key"), grouped("language_relatives", "source_key")

    for lang in languages.itertuples(index=False):
        key = lang.language_key
        obs = observations.get(key, {})
        reasons = missing.get(key, {})
        sims = similarity.get(key)
        detail = {
            "key": key,
            "aes_status": _clean(lang.aes_status),
            "classification_path": list(lang.classification_names),
            "scripts": {r.script: int(r.words) for r in scripts[key].itertuples()} if key in scripts else {},
            "byol_cluster": obs.get("byol_cluster"),
            "opus_corpora": None if "opus" in blocked else
            [_clean_record(r) for r in corpora[key].drop(columns="language_key").to_dict("records")]
            if key in corpora else [],
            "equate": None if "equate" in blocked else {m: obs.get(f"equate_{m}") for m in EQUATE_MEASURES},
            "equate_missing": None if "equate" in blocked else
            {m: reasons[f"equate_{m}"] for m in EQUATE_MEASURES if f"equate_{m}" in reasons},
            "similarity": {metric: [{"key": r.target_key, "name": names.get(r.target_key, r.target_key),
                                     "distance": r.distance, "shared_features": int(r.shared_features),
                                     "total_features": int(r.total_features)} for r in g.itertuples()]
                           for metric, g in sims.groupby("metric")} if sims is not None else {},
            "relatives": [{"key": r.target_key, "name": names.get(r.target_key, r.target_key),
                           "shared_ancestor": names.get(r.shared_ancestor, r.shared_ancestor),
                           "depth": int(r.depth)} for r in relatives[key].itertuples()]
            if key in relatives else [],
            "census": [{"country": r.country_key, "year": int(r.census_year), "label": r.census_label,
                        "population": int(r.population)} for r in census[key].itertuples()]
            if key in census else [],
        }
        _write_json(out / "lang" / f"{key}.json", detail)


def _append_release(cfg: PipelineConfig, build: BuildResult, built_at: str, files: dict[str, str],
                    source_versions: dict[str, str]) -> None:
    path = cfg.curated_dir / build.release_id / "publication_releases.parquet"
    path.parent.mkdir(parents=True, exist_ok=True)
    row = pd.DataFrame([{"release_id": build.release_id, "built_at": built_at, "mode": cfg.mode,
                         "schema_version": SCHEMA_VERSION, "source_versions": json.dumps(source_versions),
                         "checksums": json.dumps(files),
                         "publish_status": "exported"}])
    if path.exists():
        row = pd.concat([pd.read_parquet(path), row])
    write_parquet_atomic(row, path)
