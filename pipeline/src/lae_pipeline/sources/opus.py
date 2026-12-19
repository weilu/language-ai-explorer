"""OPUS parallel-corpus metadata (University of Helsinki): sentence-pair counts
with English, per corpus. Counts are summed across corpora as a raw volume;
corpora overlap, so the total is not a count of unique sentence pairs."""
from __future__ import annotations

import json
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import requests

from lae_pipeline.config import PipelineConfig
from lae_pipeline.http import download, is_cached
from lae_pipeline.models import FetchMeta, IndicatorObservation, LanguageRecord, QAIssue
from lae_pipeline.observations import ObservationLog
from lae_pipeline.qa import unmatched_code_issues
from lae_pipeline.schema import SourceSchemaError
from lae_pipeline.sources.iso639 import Iso639Table

SOURCE_ID = "opus"
API_URL = "https://opus.nlpl.eu/opusapi/"
TARGET = "en"
METHOD_VERSION = "opus-latest-sum-v1"
ROW_KEYS = ("corpus", "version", "latest", "alignment_pairs", "source_tokens", "target_tokens")


class IncompleteSnapshotError(RuntimeError):
    pass


@dataclass(frozen=True)
class OpusCorpus:
    corpus: str
    version: str
    alignment_pairs: int | None
    source_tokens: int | None
    target_tokens: int | None


def _snapshot_dir(raw_dir: Path, date: str) -> Path:
    return raw_dir / SOURCE_ID / date


def _is_bare(code: str) -> bool:
    return code.isalpha() and code.islower() and len(code) in (2, 3)


def opus_code_to_iso3(code: str, iso: Iso639Table) -> str | None:
    """OPUS uses ISO 639-1 where one exists, else 639-3. Codes with region or
    script suffixes (pt_BR, ady_cyrl) are variants and are not mapped."""
    if not _is_bare(code):
        return None
    if len(code) == 3:
        return code
    return iso.part1_to_part3.get(code)


def fetch_opus(session: requests.Session, cfg: PipelineConfig, *, delay_s: float = 1.0) -> list[FetchMeta]:
    directory = _snapshot_dir(cfg.raw_dir, cfg.snapshot_date)
    listing = download(session, f"{API_URL}?languages=True", directory / "languages.json", SOURCE_ID)
    metas = [listing]
    for code in json.loads(listing.file_path.read_text())["languages"]:
        if not _is_bare(code):
            continue
        dest = directory / "pairs" / f"{code}.json"
        url = f"{API_URL}?source={code}&target={TARGET}&preprocessing=moses&version=latest"
        cached = is_cached(dest, url, SOURCE_ID)
        metas.append(download(session, url, dest, SOURCE_ID))
        if not cached:
            time.sleep(delay_s)  # OPUS is a volunteer-run service; stay well under any rate limit.
    return metas


def _int_or_none(value) -> int | None:
    return value if isinstance(value, int) else None


def _better_count(candidate: OpusCorpus, current: OpusCorpus) -> bool:
    """A known count (even 0) beats a missing one; otherwise the larger wins."""
    if current.alignment_pairs is None:
        return candidate.alignment_pairs is not None
    return candidate.alignment_pairs is not None and candidate.alignment_pairs > current.alignment_pairs


def load_opus(
    raw_dir: Path, date: str, iso: Iso639Table, languages: list[LanguageRecord], release_id: str,
) -> tuple[list[IndicatorObservation], dict[str, list[OpusCorpus]], list[QAIssue]]:
    directory = _snapshot_dir(raw_dir, date)
    codes = json.loads((directory / "languages.json").read_text())["languages"]
    issues = [QAIssue(release_id, SOURCE_ID, code, "opus_variant_skipped", "")
              for code in codes if not _is_bare(code) and not code.isdigit()]
    # A partial snapshot (interrupted fetch) would understate totals silently.
    missing = sorted(code for code in codes if _is_bare(code) and not (directory / "pairs" / f"{code}.json").exists())
    if missing:
        raise IncompleteSnapshotError(
            f"{SOURCE_ID}: {len(missing)} listed codes have no pair file (e.g. {', '.join(missing[:5])}); "
            "re-run `lae fetch --only opus`")

    by_iso3: dict[str, dict[tuple[str, str], OpusCorpus]] = defaultdict(dict)
    # Only codes in this snapshot's listing count; a pair file left over from an
    # earlier listing would otherwise inflate totals.
    for code in sorted(c for c in codes if _is_bare(c)):
        iso3 = opus_code_to_iso3(code, iso)
        if iso3 is None:
            continue
        for row in json.loads((directory / "pairs" / f"{code}.json").read_text())["corpora"]:
            if missing := [k for k in ROW_KEYS if k not in row]:
                raise SourceSchemaError(f"{SOURCE_ID}: missing columns {missing} in pairs/{code}.json")
            if row["latest"] != "True":
                continue
            corpus = OpusCorpus(row["corpus"], row["version"], _int_or_none(row["alignment_pairs"]),
                                _int_or_none(row["source_tokens"]), _int_or_none(row["target_tokens"]))
            key = (corpus.corpus, corpus.version)
            # One language can appear under a 639-1 and a 639-3 code; a corpus
            # listed under both is counted once.
            previous = by_iso3[iso3].get(key)
            if previous is None or _better_count(corpus, previous):
                by_iso3[iso3][key] = corpus

    log = ObservationLog(release_id, METHOD_VERSION)
    corpora_by_language: dict[str, list[OpusCorpus]] = {}
    for lang in languages:
        if not lang.in_scope:
            continue
        corpora = sorted(by_iso3.get(lang.iso639_3, {}).values(), key=lambda c: c.corpus)
        counted = [c.alignment_pairs for c in corpora if c.alignment_pairs is not None]
        log.add(lang.language_key, "opus_en_pairs_raw", sum(counted) if counted else None,
                "sentence_pairs", SOURCE_ID)
        if corpora:
            corpora_by_language[lang.language_key] = corpora

    matched = {lang.iso639_3 for lang in languages if lang.in_scope and lang.iso639_3}
    issues += unmatched_code_issues(set(by_iso3), matched, SOURCE_ID, iso, release_id)
    return log.rows, corpora_by_language, issues
