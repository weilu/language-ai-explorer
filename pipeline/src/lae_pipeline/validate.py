"""`lae validate`: fail-closed checks on an exported bundle before it can be
published. Returns a list of problems; an empty list means the bundle is valid."""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from lae_pipeline.export import SCHEMA_VERSION

GLOTTOCODE = re.compile(r"^[a-z0-9]{4}\d{4}$")
TIERS = {"very_low", "low", "medium", "high", "unknown"}
MANIFEST_KEYS = {"release_id", "built_at", "mode", "schema_version", "withheld", "sources", "files"}


@dataclass(frozen=True)
class Floors:
    """Minimum sizes for a production bundle; a much smaller bundle means a
    source was truncated or failed to join."""
    languages: int = 6_500
    classified: int = 1_700
    countries: int = 200


def validate_bundle(dist_data: Path, *, expect_mode: str | None = None, floors: Floors | None = None) -> list[str]:
    manifest_path = dist_data / "manifest.json"
    if not manifest_path.exists():
        return [f"manifest.json missing in {dist_data}"]
    manifest = json.loads(manifest_path.read_text())
    errors = [f"manifest missing keys {sorted(MANIFEST_KEYS - set(manifest))}"] if MANIFEST_KEYS - set(manifest) else []
    if manifest.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"schema_version {manifest.get('schema_version')!r} != {SCHEMA_VERSION!r}")
    if expect_mode and manifest.get("mode") != expect_mode:
        errors.append(f"mode is {manifest.get('mode')!r}, expected {expect_mode!r}")

    listed = manifest.get("files", {})
    for rel, digest in listed.items():
        path = dist_data / rel
        if not path.exists():
            errors.append(f"{rel} listed in manifest but missing")
        elif hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            errors.append(f"checksum mismatch for {rel}")
    on_disk = {str(p.relative_to(dist_data)) for p in dist_data.rglob("*") if p.is_file()} - {"manifest.json"}
    errors += [f"{rel} present but not listed in manifest" for rel in sorted(on_disk - set(listed))]

    languages = json.loads((dist_data / "languages.json").read_text()) if (dist_data / "languages.json").exists() else []
    keys = [lang["key"] for lang in languages]
    if len(keys) != len(set(keys)):
        errors.append("duplicate language keys in languages.json")
    errors += [f"invalid Glottocode {k!r}" for k in keys if not GLOTTOCODE.match(k)]
    errors += [f"invalid tier {lang['tier']!r} for {lang['key']}" for lang in languages if lang["tier"] not in TIERS]
    for field in manifest.get("withheld", {}):
        leaked = [lang["key"] for lang in languages if lang.get(field) is not None]
        if leaked:
            errors.append(f"withheld field {field} published for {len(leaked)} languages")

    if floors is not None:
        countries = json.loads((dist_data / "countries.json").read_text())
        classified = sum(1 for lang in languages if lang["tier"] != "unknown")
        for label, actual, minimum in (("languages", len(languages), floors.languages),
                                       ("classified languages", classified, floors.classified),
                                       ("countries", len(countries), floors.countries)):
            if actual < minimum:
                errors.append(f"only {actual} {label}; expected at least {minimum}")
    return errors
