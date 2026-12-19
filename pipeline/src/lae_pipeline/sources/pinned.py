"""A source file pinned to a version (commit, release tag or retrieval date),
stored at raw/<subdir>/<version>/<filename>. Keeps the fetch URL and the local
path in one place so fetch and load cannot drift apart."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import requests

from lae_pipeline.http import download
from lae_pipeline.models import FetchMeta


@dataclass(frozen=True)
class PinnedFile:
    source_id: str
    subdir: str
    filename: str
    url_template: str  # may reference {version}

    def path(self, raw_dir: Path, version: str) -> Path:
        return raw_dir / self.subdir / version / self.filename

    def fetch(self, session: requests.Session, raw_dir: Path, version: str) -> FetchMeta:
        url = self.url_template.format(version=version)
        return download(session, url, self.path(raw_dir, version), self.source_id)
