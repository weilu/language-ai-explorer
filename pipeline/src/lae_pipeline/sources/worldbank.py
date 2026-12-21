"""World Bank country list and regions. The API has no release versions, so the
retrieval date is the region version."""
from __future__ import annotations

import json
from pathlib import Path

import requests

from lae_pipeline.config import PipelineConfig
from lae_pipeline.http import atomic_write, download, record, sha256
from lae_pipeline.models import CountryRecord, FetchMeta
from lae_pipeline.schema import SourceSchemaError

SOURCE_ID = "worldbank"
WB_URL = "https://api.worldbank.org/v2/country"
AGGREGATES = "Aggregates"
ROW_KEYS = ("id", "iso2Code", "name", "region")
REGION_KEYS = ("id", "value")
# Taiwan, China is one of the World Bank's 217 economies in its income and
# region classification, but the country API doesn't return it.
TAIWAN = {"id": "TWN", "iso2Code": "TW", "name": "Taiwan, China", "region": {"id": "EAS", "value": "East Asia & Pacific"}}


def _countries_path(raw_dir: Path, release: str) -> Path:
    return raw_dir / SOURCE_ID / release / "countries.json"


def fetch_worldbank_countries(session: requests.Session, cfg: PipelineConfig) -> list[FetchMeta]:
    dest = _countries_path(cfg.raw_dir, cfg.snapshot_date)
    metas, rows, page, pages = [], [], 1, 1
    while page <= pages:
        url = f"{WB_URL}?format=json&per_page=400&page={page}"
        meta = download(session, url, dest.parent / "pages" / f"page_{page}.json", SOURCE_ID)
        header, page_rows = json.loads(meta.file_path.read_text())
        pages = int(header["pages"])
        rows.extend(page_rows)
        metas.append(meta)
        page += 1
    atomic_write(dest, json.dumps([{"pages": 1, "total": len(rows)}, rows], ensure_ascii=False))
    # The merged file is what build reads, so it gets its own manifest entry.
    # Its retrieval time is when the pages were downloaded, so a cached
    # re-run doesn't claim fresh data.
    merged = FetchMeta(SOURCE_ID, f"{WB_URL}?format=json&per_page=400", max(m.retrieved_at for m in metas),
                       sha256(dest), dest, 200)
    record(merged)
    return [*metas, merged]


def load_worldbank_countries(raw_dir: Path, release: str) -> list[CountryRecord]:
    _, rows = json.loads(_countries_path(raw_dir, release).read_text(encoding="utf-8"))
    for row in rows:
        missing = [k for k in ROW_KEYS if k not in row]
        missing += [f"region.{k}" for k in REGION_KEYS if k not in row.get("region", {})]
        if missing:
            raise SourceSchemaError(f"{SOURCE_ID}: missing columns {missing} in row {row.get('id', '?')}")
    if not any(row["id"] == TAIWAN["id"] for row in rows):
        rows = [*rows, TAIWAN]
    return [
        CountryRecord(
            country_key=row["id"],
            iso2=row["iso2Code"],
            name=row["name"],
            wb_region_code=row["region"]["id"],
            # The API pads some region names with trailing spaces.
            wb_region_name=row["region"]["value"].strip(),
            region_version=release,
        )
        for row in rows
        if row["region"]["value"].strip() != AGGREGATES
    ]
