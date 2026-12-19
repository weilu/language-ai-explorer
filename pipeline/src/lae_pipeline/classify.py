"""BYOL resource tiers applied to FineWeb2 word counts (design spec section 4.4).
Tiers come from fixed thresholds, not BYOL's k-means clusters, which straddle
them; the cluster is kept as a separate reference observation."""
from __future__ import annotations

from dataclasses import dataclass

from lae_pipeline.models import ClassificationRecord, IndicatorObservation, LanguageRecord, QAIssue
from lae_pipeline.sources.byol import ByolRow
from lae_pipeline.sources.fineweb2 import FineWeb2Language
from lae_pipeline.sources.iso639 import Iso639Table

METHOD_VERSION = "byol-thresholds-v1/fineweb2"
TIER_UPPER_BOUNDS = (
    ("very_low", 5_000_000),
    ("low", 2_000_000_000),
    ("medium", 100_000_000_000),
)
UNKNOWN = "unknown"
NO_OBSERVATION = "no_observation"


def tier_for(words: int | None) -> str:
    if words is None:
        return UNKNOWN
    for tier, upper in TIER_UPPER_BOUNDS:
        if words <= upper:
            return tier
    return "high"


@dataclass(frozen=True)
class ClassifyResult:
    classifications: list[ClassificationRecord]
    observations: list[IndicatorObservation]
    qa: list[QAIssue]


def _unplotted_reason(words: int | None, speakers: int | None) -> str | None:
    if words is None:
        return "no_word_count"
    # A measured zero cannot sit on a log axis; it is listed, not plotted.
    if words == 0:
        return "zero_words"
    if speakers is None:
        return "no_speaker_estimate"
    return None


def _unmatched_issues(codes: set[str], matched: set[str], source_id: str,
                      iso: Iso639Table, release_id: str) -> list[QAIssue]:
    return [
        QAIssue(release_id, source_id, code,
                "unmatched_iso_macrolanguage" if code in iso.macrolanguages else "unmatched_iso",
                iso.names.get(code, ""))
        for code in sorted(codes - matched)
    ]


def classify_languages(
    languages: list[LanguageRecord],
    fineweb2: dict[str, FineWeb2Language],
    byol: dict[str, ByolRow],
    iso: Iso639Table,
    release_id: str,
) -> ClassifyResult:
    classifications, observations, matched = [], [], set()

    def observe(key: str, indicator: str, value, unit: str, source: str) -> None:
        observations.append(IndicatorObservation(
            key, indicator, value, unit, None, source, release_id,
            None if value is not None else NO_OBSERVATION, METHOD_VERSION))

    for lang in languages:
        if not lang.in_scope:
            continue
        code = lang.iso639_3
        fw = fineweb2.get(code) if code else None
        by = byol.get(code) if code else None
        if fw or by:
            matched.add(code)

        if fw is not None:
            words, basis = fw.words, "fineweb2_words"
        elif by is not None:
            # Only English reaches here in practice: BYOL takes its size from
            # FineWeb (v1), which FineWeb2 deliberately excludes.
            words, basis = by.corpus_words, "byol_corpus_words"
        else:
            words, basis = None, None
        speakers = by.speakers if by else None

        observe(lang.language_key, "fineweb2_words", fw.words if fw else None, "words", "fineweb2")
        if basis == "byol_corpus_words":
            observe(lang.language_key, "byol_corpus_words", words, "words", "byol")
        observe(lang.language_key, "byol_speakers", speakers, "speakers", "byol")
        observe(lang.language_key, "byol_cluster", by.cluster if by else None, "cluster_index", "byol")

        reason = _unplotted_reason(words, speakers)
        classifications.append(ClassificationRecord(
            language_key=lang.language_key,
            tier=tier_for(words),
            basis_indicator=basis,
            basis_value=words,
            method_version=METHOD_VERSION,
            release_id=release_id,
            plottable=reason is None,
            unplotted_reason=reason,
        ))

    qa = (_unmatched_issues(set(fineweb2), matched, "fineweb2", iso, release_id)
          + _unmatched_issues(set(byol), matched, "byol", iso, release_id))
    return ClassifyResult(classifications, observations, qa)
