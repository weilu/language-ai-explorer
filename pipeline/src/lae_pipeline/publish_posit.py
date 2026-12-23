"""`lae publish-posit`: deploys the assembled static site to an existing Posit
Connect content item through Connect's API and checks the live release. Dry run
by default."""
from __future__ import annotations

import hashlib
import io
import json
import tarfile
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

from lae_pipeline.validate import Floors, validate_bundle


class PublishRefused(RuntimeError):
    pass


class PublishVerificationError(RuntimeError):
    pass


@dataclass(frozen=True)
class PublishResult:
    deployed: bool
    bundle_id: str | None
    live_release: str | None


def _bundle(site: Path) -> tuple[bytes, int]:
    """A gzipped tar of the site with Connect's static-content manifest at its root."""
    files = sorted(p for p in site.rglob("*") if p.is_file())
    manifest = {
        "version": 1,
        "metadata": {"appmode": "static", "primary_html": "index.html", "entrypoint": "index.html"},
        "files": {p.relative_to(site).as_posix(): {"checksum": hashlib.md5(p.read_bytes()).hexdigest()} for p in files},
    }
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        data = json.dumps(manifest, indent=2).encode()
        info = tarfile.TarInfo("manifest.json")
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))
        for p in files:
            tar.add(p, arcname=p.relative_to(site).as_posix())
    return buffer.getvalue(), len(files)


# Allows for clock skew between this machine and Connect when matching a bundle to its upload.
CLOCK_SKEW = timedelta(minutes=10)
LOOKUP_ATTEMPTS = 4
# Right after activation some servers behind the load balancer still serve the
# previous bundle (or none), so the live check retries before failing.
VERIFY_ATTEMPTS = 24


def _list_bundles(session: requests.Session, api: str, guid: str, *, timeout_s: float, poll_s: float, sleep) -> list[dict]:
    # The network that lost the upload's response is often still flaky; retry briefly.
    for attempt in range(LOOKUP_ATTEMPTS):
        try:
            bundles = session.get(f"{api}/content/{guid}/bundles", timeout=timeout_s)
            bundles.raise_for_status()
            return bundles.json()
        except (requests.Timeout, requests.ConnectionError):
            if attempt == LOOKUP_ATTEMPTS - 1:
                raise
            sleep(poll_s)
    return []


def _upload(session: requests.Session, api: str, guid: str, archive: bytes, *, timeout_s: float, poll_s: float,
            sleep) -> str:
    started = datetime.now(timezone.utc) - CLOCK_SKEW
    try:
        upload = session.post(f"{api}/content/{guid}/bundles", data=archive,
                              headers={"Content-Type": "application/gzip"}, timeout=timeout_s)
        upload.raise_for_status()
        return str(upload.json()["id"])
    except (requests.Timeout, requests.ConnectionError):
        # The bundle can reach Connect while its response is lost on the way back;
        # find it by its exact size among bundles created since the upload began.
        bundles = _list_bundles(session, api, guid, timeout_s=timeout_s, poll_s=poll_s, sleep=sleep)
        matches = [b for b in bundles if b.get("size") == len(archive)
                   and datetime.fromisoformat(b["created_time"].replace("Z", "+00:00")) >= started]
        if not matches:
            raise PublishVerificationError("the upload's response was lost and Connect has no matching bundle") from None
        return str(max(matches, key=lambda b: b["created_time"])["id"])


def _activate(session: requests.Session, api: str, guid: str, bundle_id: str, *, timeout_s: float,
              task_timeout_s: float, poll_s: float, sleep) -> None:
    response = session.post(f"{api}/content/{guid}/deploy", json={"bundle_id": bundle_id}, timeout=timeout_s)
    response.raise_for_status()
    task_id = response.json()["task_id"]
    deadline = time.monotonic() + task_timeout_s
    while True:
        task = session.get(f"{api}/tasks/{task_id}", params={"wait": 5}, timeout=timeout_s)
        status = task.json() if task.headers.get("content-type", "").startswith("application/json") else {}
        if task.ok and status.get("finished"):
            if status.get("code") or status.get("error"):
                raise PublishVerificationError(f"Connect could not activate bundle {bundle_id}: {status.get('error')}")
            return
        if not task.ok:
            # Behind a load balancer without sticky sessions, task lookups often reach
            # a node that never ran the task; the content's active bundle settles it.
            content = session.get(f"{api}/content/{guid}", timeout=timeout_s)
            if content.ok and str(content.json().get("bundle_id")) == bundle_id:
                return
        if time.monotonic() >= deadline:
            raise PublishVerificationError(f"activation of bundle {bundle_id} did not finish in {task_timeout_s:.0f}s")
        sleep(poll_s)


def publish(site: Path, *, server: str, content_guid: str, api_key: str | None, dry_run: bool = True,
            timeout_s: float = 300, task_timeout_s: float = 900, poll_s: float = 5, sleep=time.sleep) -> PublishResult:
    manifest = json.loads((site / "data" / "release.json").read_text())
    if manifest.get("mode") != "production":
        raise PublishRefused(f"site was built from {manifest.get('mode')} data; only production bundles are published")
    errors = validate_bundle(site / "data", expect_mode="production", floors=Floors())
    if errors:
        raise PublishRefused("bundle failed validation: " + "; ".join(errors[:5]))

    archive, count = _bundle(site)
    if dry_run:
        print(f"dry run; would upload {count} files ({len(archive) / 1e6:.1f} MB) to {server} content {content_guid} "
              "and activate them")
        return PublishResult(False, None, None)
    if not api_key:
        raise PublishRefused("CONNECT_API_KEY is not set")

    api = f"{server.rstrip('/')}/__api__/v1"
    with requests.Session() as session:
        # The key goes only in this header, never into logs or error messages.
        session.headers["Authorization"] = f"Key {api_key}"
        bundle_id = _upload(session, api, content_guid, archive, timeout_s=timeout_s, poll_s=poll_s, sleep=sleep)
        _activate(session, api, content_guid, bundle_id, timeout_s=timeout_s, task_timeout_s=task_timeout_s,
                  poll_s=poll_s, sleep=sleep)
        live = _live_release(session, f"{server.rstrip('/')}/content/{content_guid}/data/release.json",
                             manifest["release_id"], timeout_s=timeout_s, poll_s=poll_s, sleep=sleep)
    return PublishResult(True, bundle_id, live)


def _live_release(session: requests.Session, url: str, expected: str, *, timeout_s: float, poll_s: float, sleep) -> str:
    seen: str | None = None
    for attempt in range(VERIFY_ATTEMPTS):
        response = session.get(url, timeout=timeout_s)
        if response.ok:
            seen = response.json().get("release_id")
            if seen == expected:
                return seen
        elif response.status_code != 404:
            response.raise_for_status()
        if attempt < VERIFY_ATTEMPTS - 1:
            sleep(poll_s)
    raise PublishVerificationError(f"Connect serves release {seen!r}, expected {expected!r}")
