#!/usr/bin/env python3
"""One-time extraction of Table 1 (language resource levels) from the NLLB paper,
"No Language Left Behind" (NLLB Team, 2022; arXiv:2207.04672, CC BY-SA 4.0).

The paper is published as PDF only (no LaTeX source on arXiv), so the table is
extracted once with `pdftotext -layout` and committed as
data/reference/nllb_2022_table1.csv with a provenance file. The pipeline reads
the committed CSV; it never re-extracts.

Usage:
    python scripts/one_time/extract_nllb_table1.py [--pdf path/to/2207.04672.pdf]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import subprocess
import tempfile
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

PDF_URL = "https://arxiv.org/pdf/2207.04672v3"
OUT_DIR = Path(__file__).resolve().parents[2] / "data" / "reference"
ROW_RE = re.compile(r"^\s*(?P<code>[a-z]{3}_[A-Z][a-z]{3})\S*\s+(?P<language>.+?)\s{2,}.*?\s(?P<level>High|Low)\b")
EXPECTED_ROWS, EXPECTED_HIGH, EXPECTED_LOW = 204, 54, 150


def extract(pdf: Path) -> list[dict[str, str]]:
    text = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], check=True,
                          capture_output=True, text=True).stdout
    rows = []
    for line in text.splitlines():
        m = ROW_RE.match(line)
        if m:
            rows.append({"code": m["code"], "language": m["language"].strip(), "level": m["level"]})
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", type=Path, help="local copy of the arXiv PDF (downloaded if omitted)")
    args = parser.parse_args()

    pdf = args.pdf
    if pdf is None:
        pdf = Path(tempfile.mkdtemp()) / "2207.04672v3.pdf"
        urllib.request.urlretrieve(PDF_URL, pdf)
    rows = extract(pdf)
    levels = [r["level"] for r in rows]
    counts = (len(rows), levels.count("High"), levels.count("Low"))
    if counts != (EXPECTED_ROWS, EXPECTED_HIGH, EXPECTED_LOW):
        raise SystemExit(f"unexpected extraction counts {counts}; inspect the PDF layout before committing")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with (OUT_DIR / "nllb_2022_table1.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["code", "language", "level"])
        writer.writeheader()
        writer.writerows(rows)
    provenance = {
        "source": "NLLB Team (2022). No Language Left Behind: Scaling Human-Centered Machine Translation. arXiv:2207.04672, Table 1.",
        "license": "CC BY-SA 4.0",
        "pdf_url": PDF_URL,
        "pdf_sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(),
        "extracted_at": datetime.now(timezone.utc).isoformat(),
        "method": "pdftotext -layout, regex over rows starting with a lang_Script code",
        "rows": counts[0], "high": counts[1], "low": counts[2],
        "level_definition": "Low = fewer than 1M publicly available parallel sentences with any other language (paper section 2).",
    }
    (OUT_DIR / "nllb_2022_table1.provenance.json").write_text(json.dumps(provenance, indent=2) + "\n")
    print(f"wrote {counts[0]} rows ({counts[1]} High, {counts[2]} Low)")


if __name__ == "__main__":
    main()
