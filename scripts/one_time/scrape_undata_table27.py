#!/usr/bin/env python3
"""One-time scrape of UN Demographic Yearbook table 27, "Population by
language, sex and urban/rural residence" (data.un.org POP datamart).

Why this script exists (do not generalize it into the recurring pipeline):
UNdata's own export mechanisms for this table are broken as of 2026-12-19 —
both `Handlers/DownloadHandler.ashx` (CSV export) and `Handlers/DataHandler.ashx`
(the AJAX paging endpoint the page itself uses) return HTTP 404 regardless of
cookies, referer or query parameters. The only working path to the full table
is the server-rendered HTML page, which still paginates correctly via the
`v=<page>` query parameter. This script pages through it once, in full, and
writes a frozen raw snapshot plus fetch provenance. See
docs/superpowers/specs/2026-12-19-language-ai-explorer-design.md §4.1.1.

TODO: once UNdata's download or paging handler works again, replace this
script's role with a real adapter in lae_pipeline and delete this file (or
keep it only as a historical record). The pipeline's `fetch` step for this
source currently raises NotImplementedError pointing back here.

Usage:
    python scripts/one_time/scrape_undata_table27.py --out-dir data/raw/undata_pop_language/2026-12-19

Resumable: progress is written incrementally to <out-dir>/_pages/page_%04d.json;
rerunning skips pages already fetched. Run `--finalize` once all pages are
present to assemble the combined CSV and _fetch.json.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE_URL = "https://data.un.org/Data.aspx"
TABLE_FILTER = "tableCode:27"
DATAMART = "POP"
USER_AGENT = (
    "language-ai-explorer-one-time-research-scrape/1.0 "
    "(World Bank MEGA; contact via repo issue tracker; "
    "one-time fetch of public DYB table 27, see repo docs/superpowers/specs "
    "2026-12-19 design doc section 4.1.1; polite rate ~1 req/sec)"
)
REQUEST_DELAY_SECONDS = 1.1
MAX_RETRIES = 4
EXPECTED_COLUMNS = [
    "country_or_area",
    "year",
    "area",
    "sex",
    "language",
    "record_type",
    "reliability",
    "source_year",
    "value",
]

ROW_RE = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S)
CELL_RE = re.compile(r"<t[dh][^>]*>(.*?)</t[dh]>", re.S)
TAG_RE = re.compile(r"<[^>]+>")
FOOTNOTE_REF_RE = re.compile(r'<a href="#f_(\d+)" title="([^"]*)">')
PAGE_INDEX_RE = re.compile(r'spanPageIndexB">(\d+)')
PAGE_COUNT_RE = re.compile(r'spanPageCountB">(\d+)')
RECORD_COUNT_RE = re.compile(r'spanRecordCountB">([\d,]+)')


def strip_tags(cell_html: str) -> str:
    return html.unescape(TAG_RE.sub("", cell_html)).strip()


def fetch_page(page: int) -> str:
    url = f"{BASE_URL}?d={DATAMART}&f={TABLE_FILTER.replace(':', '%3a')}"
    if page > 1:
        url += f"&v={page}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    last_err: Exception | None = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return resp.read().decode("utf-8")
        except (urllib.error.URLError, TimeoutError) as exc:
            last_err = exc
            time.sleep(2 * attempt)
    raise RuntimeError(f"failed to fetch page {page} after {MAX_RETRIES} attempts") from last_err


def parse_page(body: str, page: int) -> dict:
    pi = PAGE_INDEX_RE.search(body)
    pc = PAGE_COUNT_RE.search(body)
    rc = RECORD_COUNT_RE.search(body)
    if not (pi and pc and rc):
        raise RuntimeError(f"page {page}: could not find page/record count markers; site layout may have changed")

    rows = []
    for row_html in ROW_RE.findall(body):
        cells_html = CELL_RE.findall(row_html)
        if len(cells_html) != len(EXPECTED_COLUMNS) + 1:  # +1 trailing footnote cell
            continue  # header row or a non-data row
        values = [strip_tags(c) for c in cells_html[:-1]]
        if values[0] == "Country or Area":
            continue  # header row rendered as a <tr>
        footnote_cell = cells_html[-1]
        footnotes = [
            {"marker": m, "text": html.unescape(t)}
            for m, t in FOOTNOTE_REF_RE.findall(footnote_cell)
        ]
        record = dict(zip(EXPECTED_COLUMNS, values))
        record["footnotes"] = footnotes
        rows.append(record)

    return {
        "page": page,
        "page_index_reported": int(pi.group(1)),
        "page_count_reported": int(pc.group(1)),
        "record_count_reported": int(rc.group(1).replace(",", "")),
        "rows": rows,
    }


def run_fetch(out_dir: Path) -> None:
    pages_dir = out_dir / "_pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    first_body = fetch_page(1)
    first_parsed = parse_page(first_body, 1)
    total_pages = first_parsed["page_count_reported"]
    total_records = first_parsed["record_count_reported"]
    print(f"UNdata reports {total_pages} pages, {total_records} records", file=sys.stderr)

    (pages_dir / "page_0001.json").write_text(json.dumps(first_parsed, ensure_ascii=False))

    for page in range(2, total_pages + 1):
        page_file = pages_dir / f"page_{page:04d}.json"
        if page_file.exists():
            continue
        time.sleep(REQUEST_DELAY_SECONDS)
        body = fetch_page(page)
        parsed = parse_page(body, page)
        page_file.write_text(json.dumps(parsed, ensure_ascii=False))
        if page % 25 == 0 or page == total_pages:
            print(f"fetched page {page}/{total_pages}", file=sys.stderr)

    print("fetch complete; run with --finalize to assemble the CSV", file=sys.stderr)


def run_finalize(out_dir: Path) -> None:
    pages_dir = out_dir / "_pages"
    page_files = sorted(pages_dir.glob("page_*.json"))
    if not page_files:
        raise SystemExit("no pages found; run without --finalize first")

    all_rows: list[dict] = []
    page_count_reported = None
    record_count_reported = None
    seen_pages = set()
    for pf in page_files:
        parsed = json.loads(pf.read_text())
        seen_pages.add(parsed["page"])
        page_count_reported = parsed["page_count_reported"]
        record_count_reported = parsed["record_count_reported"]
        all_rows.extend(parsed["rows"])

    missing = set(range(1, page_count_reported + 1)) - seen_pages
    if missing:
        raise SystemExit(
            f"missing {len(missing)} page(s), cannot finalize: {sorted(missing)[:10]}..."
        )

    if len(all_rows) != record_count_reported:
        print(
            f"WARNING: parsed {len(all_rows)} rows but UNdata reported "
            f"{record_count_reported}; difference may be header/blank rows "
            "on boundary pages — inspect before treating the snapshot as valid.",
            file=sys.stderr,
        )

    csv_path = out_dir / "population_by_language.csv"
    import csv

    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(EXPECTED_COLUMNS + ["footnote_markers", "footnote_text"])
        for row in all_rows:
            markers = ";".join(fn["marker"] for fn in row["footnotes"])
            texts = " | ".join(fn["text"] for fn in row["footnotes"])
            writer.writerow([row[c] for c in EXPECTED_COLUMNS] + [markers, texts])

    fetch_meta = {
        "source_id": "undata_pop_language_table27",
        "source_name": 'UN Demographic Yearbook table 27, "Population by language, sex and urban/rural residence"',
        "source_url": f"{BASE_URL}?d={DATAMART}&f={TABLE_FILTER.replace(':', '%3a')}",
        "fetch_method": "one_time_html_page_scrape",
        "fetch_reason": (
            "UNdata's CSV download handler (Handlers/DownloadHandler.ashx) and "
            "AJAX paging handler (Handlers/DataHandler.ashx) both return HTTP "
            "404 as of this scrape date; the public HTML table at Data.aspx "
            "still paginates correctly via the v= parameter, so this snapshot "
            "was built by paging it once. See design doc section 4.1.1."
        ),
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "pages_fetched": len(page_files),
        "page_count_reported_by_site": page_count_reported,
        "record_count_reported_by_site": record_count_reported,
        "record_count_parsed": len(all_rows),
        "license_note": "UNdata terms: free to copy and redistribute with citation to the United Nations Statistics Division.",
        "todo": (
            "Re-check whether UNdata's download/paging handlers work again; "
            "if so, replace this one-time scrape with a real fetch adapter in "
            "lae_pipeline and remove the NotImplementedError stub."
        ),
    }
    (out_dir / "_fetch.json").write_text(json.dumps(fetch_meta, indent=2, ensure_ascii=False))
    print(f"wrote {csv_path} ({len(all_rows)} rows) and _fetch.json", file=sys.stderr)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--finalize", action="store_true", help="assemble CSV from already-fetched pages")
    args = parser.parse_args()

    if args.finalize:
        run_finalize(args.out_dir)
    else:
        run_fetch(args.out_dir)


if __name__ == "__main__":
    main()
