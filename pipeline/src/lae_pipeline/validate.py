"""`lae validate`: fail-closed checks on an exported bundle before it can be
published. Returns a list of problems; an empty list means the bundle is valid."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from lae_pipeline.export import DETAIL_SOURCES, FIELD_SOURCES, SCHEMA_VERSION
from lae_pipeline.http import sha256

GLOTTOCODE = re.compile(r"^[a-z0-9]{4}\d{4}$")
TIERS = {"very_low", "low", "medium", "high", "unknown"}
MODES = {"production", "fixture"}
CORE_FILES = ("languages.json", "countries.json", "regions.json", "sources.json", "qa-summary.json", "NOTICE.md")
MANIFEST_TYPES = {"release_id": str, "built_at": str, "mode": str, "schema_version": str,
                  "withheld": dict, "sources": list, "files": dict}


@dataclass(frozen=True)
class Floors:
    """Minimum sizes for a production bundle; a much smaller bundle means a
    source was truncated or failed to join."""
    languages: int = 6_500
    classified: int = 1_700
    countries: int = 200


def _load(path: Path, errors: list[str]):
    try:
        return json.loads(path.read_text())
    except FileNotFoundError:
        errors.append(f"{path.name} missing")
    except json.JSONDecodeError as exc:
        errors.append(f"{path.name} is not valid JSON: {exc}")
    return None


def _manifest_errors(manifest: dict, expect_mode: str | None) -> list[str]:
    errors = [f"manifest {key} must be {kind.__name__}" for key, kind in MANIFEST_TYPES.items()
              if not isinstance(manifest.get(key), kind) or (kind is str and not manifest.get(key))]
    if manifest.get("mode") not in MODES:
        errors.append(f"manifest mode {manifest.get('mode')!r} not in {sorted(MODES)}")
    if manifest.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"schema_version {manifest.get('schema_version')!r} != {SCHEMA_VERSION!r}")
    if expect_mode and manifest.get("mode") != expect_mode:
        errors.append(f"mode is {manifest.get('mode')!r}, expected {expect_mode!r}")
    if isinstance(manifest.get("sources"), list) and not all(
            isinstance(s, dict) and "source_id" in s and isinstance(s.get("redistributable"), bool)
            for s in manifest["sources"]):
        errors.append("manifest sources must list objects with source_id and boolean redistributable")
    return errors


def _licence_errors(dist_data: Path, manifest: dict, languages: list[dict]) -> list[str]:
    """Withholding is derived from the source licences, not from what the
    manifest claims to have withheld."""
    blocked = {s["source_id"] for s in manifest["sources"] if not s["redistributable"]}
    errors = [f"source {s} is not redistributable and cannot be withheld"
              for s in sorted(blocked - set(FIELD_SOURCES.values()))]
    for field, source in FIELD_SOURCES.items():
        leaked = [lang["key"] for lang in languages if source in blocked and lang.get(field) is not None]
        if leaked:
            errors.append(f"{field} published for {len(leaked)} languages although {source} is not redistributable")
    sections = [s for s, source in DETAIL_SOURCES.items() if source in blocked]
    if sections:
        for lang in languages:
            detail = json.loads((dist_data / "lang" / f"{lang['key']}.json").read_text())
            for section in sections:
                if detail.get(section) is not None:
                    errors.append(f"lang/{lang['key']}.json publishes {section} from a restricted source")
    return errors


def validate_bundle(dist_data: Path, *, expect_mode: str | None = None, floors: Floors | None = None) -> list[str]:
    """floors apply only when the bundle's own manifest says it is a production bundle."""
    errors: list[str] = []
    manifest = _load(dist_data / "manifest.json", errors)
    if not isinstance(manifest, dict):
        return errors or ["manifest.json must be a JSON object"]
    errors += _manifest_errors(manifest, expect_mode)
    if errors:
        return errors

    listed = manifest["files"]
    for rel, digest in listed.items():
        path = dist_data / rel
        if not path.exists():
            errors.append(f"{rel} listed in manifest but missing")
        elif sha256(path) != digest:
            errors.append(f"checksum mismatch for {rel}")
    on_disk = {str(p.relative_to(dist_data)) for p in dist_data.rglob("*") if p.is_file()} - {"manifest.json"}
    errors += [f"{rel} present but not listed in manifest" for rel in sorted(on_disk - set(listed))]
    errors += [f"{rel} missing" for rel in CORE_FILES if not (dist_data / rel).exists()]

    languages = _load(dist_data / "languages.json", []) or []
    keys = [lang["key"] for lang in languages]
    if len(keys) != len(set(keys)):
        errors.append("duplicate language keys in languages.json")
    errors += [f"invalid Glottocode {k!r}" for k in keys if not GLOTTOCODE.match(k)]
    errors += [f"invalid tier {lang['tier']!r} for {lang['key']}" for lang in languages if lang["tier"] not in TIERS]
    missing_detail = [f"lang/{k}.json" for k in keys if not (dist_data / "lang" / f"{k}.json").exists()]
    errors += [f"{rel} missing" for rel in missing_detail]
    if not missing_detail:
        errors += _licence_errors(dist_data, manifest, languages)

    if floors is not None and manifest["mode"] == "production":
        countries = _load(dist_data / "countries.json", []) or []
        classified = sum(1 for lang in languages if lang["tier"] != "unknown")
        for label, actual, minimum in (("languages", len(languages), floors.languages),
                                       ("classified languages", classified, floors.classified),
                                       ("countries", len(countries), floors.countries)):
            if actual < minimum:
                errors.append(f"only {actual} {label}; expected at least {minimum}")
    return errors
