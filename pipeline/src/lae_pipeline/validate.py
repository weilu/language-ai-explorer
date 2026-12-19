"""`lae validate`: fail-closed checks on an exported bundle before it can be
published. Returns a list of problems; an empty list means the bundle is valid."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from lae_pipeline.export import DETAIL_SOURCES, FIELD_SOURCES, SCHEMA_VERSION
from lae_pipeline.http import sha256
from lae_pipeline.registry import SOURCES

GLOTTOCODE = re.compile(r"\A[a-z0-9]{4}[0-9]{4}\Z")
TIERS = {"very_low", "low", "medium", "high", "unknown"}
MODES = {"production", "fixture"}
JSON_ARRAYS = ("languages.json", "countries.json", "regions.json", "sources.json", "qa-summary.json")
CORE_FILES = (*JSON_ARRAYS, "NOTICE.md")
MANIFEST_TYPES = {"release_id": str, "built_at": str, "mode": str, "schema_version": str,
                  "withheld": dict, "sources": list, "files": dict}


@dataclass(frozen=True)
class Floors:
    """Minimum sizes for a production bundle; a much smaller bundle means a
    source was truncated or failed to join."""
    languages: int = 6_500
    classified: int = 1_700
    countries: int = 200


UNREADABLE = object()


def _reject_constant(name: str):
    # Browsers' JSON.parse rejects NaN/Infinity, so the explorer couldn't load them.
    raise ValueError(f"non-standard JSON constant {name}")


def _inside(path: Path, root: Path) -> bool:
    try:
        return path.resolve(strict=False).is_relative_to(root.resolve())
    except (OSError, RuntimeError):
        # Unresolvable paths (e.g. symlink loops) are treated as escaping.
        return False


def _load(path: Path, errors: list[str], label: str | None = None, root: Path | None = None):
    """Parsed JSON, or UNREADABLE (with the reason appended to errors), so a
    file containing a literal null is still distinguishable from a failure.
    Paths resolving outside root are never read."""
    label = label or path.name
    if root is not None and not _inside(path, root):
        errors.append(f"{label} points outside the bundle")
        return UNREADABLE
    try:
        return json.loads(path.read_text(), parse_constant=_reject_constant)
    except FileNotFoundError:
        errors.append(f"{label} missing")
    except (ValueError, UnicodeDecodeError) as exc:
        errors.append(f"{label} is not valid JSON: {exc}")
    except OSError as exc:
        errors.append(f"{label} unreadable: {exc}")
    return UNREADABLE


def _manifest_errors(manifest: dict, expect_mode: str | None) -> list[str]:
    errors = [f"manifest {key} must be {kind.__name__}" for key, kind in MANIFEST_TYPES.items()
              if not isinstance(manifest.get(key), kind) or (kind is str and not manifest.get(key))]
    if not isinstance(manifest.get("mode"), str) or manifest["mode"] not in MODES:
        errors.append(f"manifest mode {manifest.get('mode')!r} not in {sorted(MODES)}")
    if manifest.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"schema_version {manifest.get('schema_version')!r} != {SCHEMA_VERSION!r}")
    if expect_mode and manifest.get("mode") != expect_mode:
        errors.append(f"mode is {manifest.get('mode')!r}, expected {expect_mode!r}")
    if isinstance(manifest.get("sources"), list) and not all(
            isinstance(s, dict) and isinstance(s.get("source_id"), str) and s["source_id"]
            and isinstance(s.get("redistributable"), bool)
            for s in manifest["sources"]):
        errors.append("manifest sources must list objects with a non-empty string source_id and boolean "
                      "redistributable")
    return errors


def _licence_errors(manifest: dict, languages: list[dict], details: dict[str, dict]) -> list[str]:
    """Withholding is derived from the source licences, not from what the
    manifest claims to have withheld. A governing source with no licence entry
    counts as restricted."""
    declared = {s["source_id"] for s in manifest["sources"]}
    governing = set(FIELD_SOURCES.values()) | set(DETAIL_SOURCES.values())
    # Every pipeline source contributes published data, so each needs a
    # licence entry; a missing one counts as restricted.
    undeclared = set(SOURCES) - declared
    errors = [f"no licence entry for source {s}" for s in sorted(undeclared)]
    blocked = {s["source_id"] for s in manifest["sources"] if not s["redistributable"]} | undeclared
    errors += [f"source {s} is not redistributable and cannot be withheld"
               for s in sorted(blocked - governing)]
    for field, source in FIELD_SOURCES.items():
        leaked = [lang["key"] for lang in languages if source in blocked and lang.get(field) is not None]
        if leaked:
            errors.append(f"{field} published for {len(leaked)} languages although {source} is not redistributable")
    sections = [s for s, source in DETAIL_SOURCES.items() if source in blocked]
    for key, detail in details.items():
        for section in sections:
            if detail.get(section) is not None:
                errors.append(f"lang/{key}.json publishes {section} from a restricted source")
    return errors


def _load_array(dist_data: Path, rel: str, errors: list[str]) -> list:
    data = _load(dist_data / rel, errors, rel, dist_data)
    if data is not UNREADABLE and not isinstance(data, list):
        errors.append(f"{rel} must be a JSON array")
    return data if isinstance(data, list) else []


def validate_bundle(dist_data: Path, *, expect_mode: str | None = None, floors: Floors | None = None) -> list[str]:
    """floors apply only when the bundle's own manifest says it is a production bundle."""
    errors: list[str] = []
    manifest = _load(dist_data / "manifest.json", errors, "manifest.json", dist_data)
    if manifest is UNREADABLE or not isinstance(manifest, dict):
        return errors or ["manifest.json must be a JSON object"]
    errors += _manifest_errors(manifest, expect_mode)
    if errors:
        return errors

    listed = manifest["files"]
    root = dist_data.resolve()
    for rel, digest in listed.items():
        path = dist_data / rel
        if Path(rel).is_absolute() or ".." in Path(rel).parts or not _inside(path, root):
            errors.append(f"{rel} points outside the bundle")
        elif not path.exists():
            errors.append(f"{rel} listed in manifest but missing")
        elif not path.is_file():
            errors.append(f"{rel} is not a file")
        else:
            try:
                if sha256(path) != digest:
                    errors.append(f"checksum mismatch for {rel}")
            except OSError as exc:
                errors.append(f"{rel} unreadable: {exc}")
    on_disk = {str(p.relative_to(dist_data)) for p in dist_data.rglob("*") if p.is_file()} - {"manifest.json"}
    errors += [f"{rel} present but not listed in manifest" for rel in sorted(on_disk - set(listed))]
    errors += [f"{rel} missing or not a file" for rel in CORE_FILES if not (dist_data / rel).is_file()]
    arrays = {rel: _load_array(dist_data, rel, errors) for rel in JSON_ARRAYS if (dist_data / rel).exists()}

    languages = arrays.get("languages.json", [])
    bad_rows = [i for i, lang in enumerate(languages)
                if not isinstance(lang, dict) or not isinstance(lang.get("key"), str)
                or not isinstance(lang.get("tier"), str)]
    if bad_rows:
        errors.append(f"languages.json rows {bad_rows[:5]} lack a string key or tier")
        languages = [lang for i, lang in enumerate(languages) if i not in set(bad_rows)]
    keys = [lang["key"] for lang in languages]
    if len(keys) != len(set(keys)):
        errors.append("duplicate language keys in languages.json")
    errors += [f"invalid Glottocode {k!r}" for k in keys if not GLOTTOCODE.match(k)]
    errors += [f"invalid tier {lang['tier']!r} for {lang['key']}" for lang in languages if lang["tier"] not in TIERS]

    details: dict[str, dict] = {}
    for key in keys:
        if not GLOTTOCODE.match(key):
            continue  # already reported; never used as a path
        detail = _load(dist_data / "lang" / f"{key}.json", errors, f"lang/{key}.json", dist_data)
        if detail is not UNREADABLE and not isinstance(detail, dict):
            errors.append(f"lang/{key}.json must be a JSON object")
        elif isinstance(detail, dict) and detail.get("key") != key:
            errors.append(f"lang/{key}.json has key {detail.get('key')!r}")
        elif isinstance(detail, dict):
            details[key] = detail
    published = {p.stem for p in (dist_data / "lang").glob("*.json")} if (dist_data / "lang").exists() else set()
    errors += [f"lang/{key}.json has no languages.json entry" for key in sorted(published - set(keys))]
    errors += _licence_errors(manifest, languages, details)

    if floors is not None and manifest["mode"] == "production":
        countries = {c["key"] for c in arrays.get("countries.json", [])
                     if isinstance(c, dict) and isinstance(c.get("key"), str) and c["key"]}
        classified = sum(1 for lang in languages if lang["tier"] != "unknown")
        for label, actual, minimum in (("languages", len(languages), floors.languages),
                                       ("classified languages", classified, floors.classified),
                                       ("countries", len(countries), floors.countries)):
            if actual < minimum:
                errors.append(f"only {actual} {label}; expected at least {minimum}")
    return errors
