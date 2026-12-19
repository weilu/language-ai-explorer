"""Meta's current parallel-data resource levels (facebookresearch/bouquet, MIT),
the successor to the NLLB definition. The levels live in a Python module; it is
parsed, never imported or executed."""
from __future__ import annotations

import ast
from pathlib import Path

import requests

from lae_pipeline.config import PipelineConfig
from lae_pipeline.http import download
from lae_pipeline.models import FetchMeta
from lae_pipeline.schema import SourceSchemaError

SOURCE_ID = "omt"
FILE = "resource_levels.py"
URL = "https://raw.githubusercontent.com/facebookresearch/bouquet/{commit}/src/bouquet_eval/metaeval/" + FILE
ASSIGNMENT = "LANG2RESOURCELEVEL"


def fetch_omt(session: requests.Session, cfg: PipelineConfig) -> list[FetchMeta]:
    dest = cfg.raw_dir / SOURCE_ID / cfg.omt_commit / FILE
    return [download(session, URL.format(commit=cfg.omt_commit), dest, SOURCE_ID)]


def load_omt(raw_dir: Path, commit: str) -> dict[str, str]:
    tree = ast.parse((raw_dir / SOURCE_ID / commit / FILE).read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == ASSIGNMENT for t in node.targets):
            return ast.literal_eval(node.value)
    raise SourceSchemaError(f"{SOURCE_ID}: {ASSIGNMENT} not found in {FILE}")
