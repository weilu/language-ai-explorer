"""Meta's current parallel-data resource levels (facebookresearch/bouquet, MIT),
the successor to the NLLB definition. The levels live in a Python module; it is
parsed, never imported or executed."""
from __future__ import annotations

import ast
from pathlib import Path

import requests

from lae_pipeline.config import PipelineConfig
from lae_pipeline.models import FetchMeta
from lae_pipeline.schema import SourceSchemaError
from lae_pipeline.sources.pinned import PinnedFile

SOURCE_ID = "omt"
FILE = PinnedFile(SOURCE_ID, "omt", "resource_levels.py",
                  "https://raw.githubusercontent.com/facebookresearch/bouquet/{version}/src/bouquet_eval/metaeval/resource_levels.py")
ASSIGNMENT = "LANG2RESOURCELEVEL"


def fetch_omt(session: requests.Session, cfg: PipelineConfig) -> list[FetchMeta]:
    return [FILE.fetch(session, cfg.raw_dir, cfg.omt_commit)]


def load_omt(raw_dir: Path, commit: str) -> dict[str, str]:
    tree = ast.parse(FILE.path(raw_dir, commit).read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == ASSIGNMENT for t in node.targets):
            return ast.literal_eval(node.value)
    raise SourceSchemaError(f"{SOURCE_ID}: {ASSIGNMENT} not found in {FILE.filename}")
