"""`lae publish-posit`: deploys the assembled static site to an existing Posit
Connect content item and checks the live release. Dry run by default."""
from __future__ import annotations

import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

import requests

from lae_pipeline.validate import Floors, validate_bundle


class PublishRefused(RuntimeError):
    pass


class PublishVerificationError(RuntimeError):
    pass


@dataclass(frozen=True)
class PublishResult:
    command: list[str]
    deployed: bool
    live_release: str | None


def publish(site: Path, *, server: str, content_guid: str, api_key: str | None, dry_run: bool = True,
            runner=subprocess.run, timeout_s: float = 60) -> PublishResult:
    manifest = json.loads((site / "data" / "manifest.json").read_text())
    if manifest.get("mode") != "production":
        raise PublishRefused(f"site was built from {manifest.get('mode')} data; only production bundles are published")
    errors = validate_bundle(site / "data", expect_mode="production", floors=Floors())
    if errors:
        raise PublishRefused("bundle failed validation: " + "; ".join(errors[:5]))

    # The key travels in the environment (rsconnect reads CONNECT_API_KEY), never
    # on the command line, so it can't appear in process listings or logs.
    command = ["rsconnect", "deploy", "html", "--server", server, "--app-id", content_guid, str(site)]
    if dry_run:
        print("dry run; would execute:", " ".join(command))
        return PublishResult(command, False, None)
    if not api_key:
        raise PublishRefused("CONNECT_API_KEY is not set")
    runner(command, env={**os.environ, "CONNECT_API_KEY": api_key}, check=True)

    url = f"{server.rstrip('/')}/content/{content_guid}/data/manifest.json"
    response = requests.get(url, headers={"Authorization": f"Key {api_key}"}, timeout=timeout_s)
    response.raise_for_status()
    live = response.json().get("release_id")
    if live != manifest["release_id"]:
        raise PublishVerificationError(f"Connect serves release {live!r}, expected {manifest['release_id']!r}")
    return PublishResult(command, True, live)
