"""Downloads with retries and a per-directory `_fetch.json` manifest, so a
re-run of `lae fetch` against an existing raw snapshot makes no requests."""
from __future__ import annotations

import hashlib
import json
import time
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

import requests

from lae_pipeline.models import FetchMeta

MANIFEST = "_fetch.json"
USER_AGENT = "language-ai-explorer-pipeline/0.1 (+https://github.com/weilu/language-ai-explorer)"


class FetchError(RuntimeError):
    pass


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_manifest(directory: Path) -> dict[str, dict]:
    path = directory / MANIFEST
    if not path.exists():
        return {}
    return {entry["file_path"]: entry for entry in json.loads(path.read_text())}


def _record(meta: FetchMeta) -> None:
    directory = meta.file_path.parent
    manifest = _load_manifest(directory)
    entry = asdict(meta) | {"file_path": meta.file_path.name}
    manifest[entry["file_path"]] = entry
    atomic_write(directory / MANIFEST, json.dumps(list(manifest.values()), indent=2))


def atomic_write(path: Path, text: str) -> None:
    tmp = path.with_suffix(path.suffix + ".part")
    tmp.write_text(text)
    tmp.replace(path)


def _from_manifest(dest: Path, url: str, source_id: str) -> FetchMeta | None:
    entry = _load_manifest(dest.parent).get(dest.name)
    if (entry is None or entry["url"] != url or entry["source_id"] != source_id
            or not dest.exists() or _sha256(dest) != entry["sha256"]):
        return None
    return FetchMeta(**(entry | {"file_path": dest}))


def is_cached(dest: Path, url: str, source_id: str) -> bool:
    """True when download() would reuse dest without a request."""
    return _from_manifest(dest, url, source_id) is not None


def download(
    session: requests.Session,
    url: str,
    dest: Path,
    source_id: str,
    *,
    max_retries: int = 4,
    backoff_s: float = 2.0,
    timeout_s: float = 120.0,
) -> FetchMeta:
    cached = _from_manifest(dest, url, source_id)
    if cached is not None:
        return cached

    dest.parent.mkdir(parents=True, exist_ok=True)
    last_error: Exception | None = None
    for attempt in range(1, max_retries + 1):
        try:
            response = session.get(url, timeout=timeout_s, headers={"User-Agent": USER_AGENT})
        except requests.RequestException as exc:
            last_error = exc
        else:
            # Only a full 200 is cached: a partial body (206) can still parse as
            # valid CSV while silently dropping rows.
            if response.status_code == 200:
                tmp = dest.with_suffix(dest.suffix + ".part")
                tmp.write_bytes(response.content)
                tmp.replace(dest)
                meta = FetchMeta(
                    source_id=source_id,
                    url=url,
                    retrieved_at=datetime.now(timezone.utc).isoformat(),
                    sha256=_sha256(dest),
                    file_path=dest,
                    http_status=response.status_code,
                )
                _record(meta)
                return meta
            if response.status_code < 500:
                raise FetchError(f"{source_id}: HTTP {response.status_code} for {url}")
            last_error = FetchError(f"HTTP {response.status_code}")
        if attempt < max_retries:
            time.sleep(backoff_s * attempt)
    raise FetchError(f"{source_id}: giving up on {url} after {max_retries} attempts") from last_error
