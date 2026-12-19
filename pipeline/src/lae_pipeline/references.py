"""Reference classifications shown alongside BYOL tiers: EQUATE AI Resources,
Joshi 2020, NLLB 2022 and Meta OMT. Each uses a different method and date, so
they are kept as separate indicators and never combined."""
from __future__ import annotations

from collections import defaultdict

import pandas as pd

from lae_pipeline.models import IndicatorObservation, LanguageRecord, QAIssue
from lae_pipeline.names import NameIndex
from lae_pipeline.qa import unmatched_code_issues
from lae_pipeline.sources.equate import EQUATE_MEASURES, SUBINDEX
from lae_pipeline.sources.iso639 import Iso639Table

METHOD_VERSION = "source-reported"
EARLIEST_MODEL_DATE = "models_earliest_date"
# EQUATE writes 0 when it has no date, which happens even for languages with
# many models, so a zero date is only "no models" when models_n is also 0.
NO_DATE = "0"
# Lower rank = more resources. NLLB uses High/Low; OMT prefixes levels 0_high..4_zero.
NLLB_RANK = {"High": 0, "Low": 1}


def _omt_rank(level: str) -> int:
    return int(level.split("_", 1)[0])


def _per_language_level(levels: dict[str, str], rank, source_id: str,
                        release_id: str) -> tuple[dict[str, str], list[QAIssue]]:
    """Collapses lang_Script codes to one level per ISO 639-3 code, reporting the
    best-resourced script and flagging scripts that disagree."""
    by_iso: dict[str, set[str]] = defaultdict(set)
    for code, level in levels.items():
        by_iso[code.split("_", 1)[0]].add(level)
    result, issues = {}, []
    for iso, found in by_iso.items():
        result[iso] = min(found, key=rank)
        if len(found) > 1:
            issues.append(QAIssue(release_id, source_id, iso, f"{source_id}_script_conflict",
                                  f"levels by script: {sorted(found)}"))
    return result, issues


def build_reference_observations(
    languages: list[LanguageRecord],
    name_index: NameIndex,
    iso: Iso639Table,
    equate: pd.DataFrame,
    joshi: list[tuple[str, int]],
    nllb: dict[str, str],
    omt: dict[str, str],
    release_id: str,
) -> tuple[list[IndicatorObservation], list[QAIssue]]:
    in_scope = {lang.language_key: lang for lang in languages if lang.in_scope}
    observations: list[IndicatorObservation] = []
    issues: list[QAIssue] = []

    def observe(key: str, indicator: str, value, unit: str, source: str,
                missing_reason: str | None = None) -> None:
        observations.append(IndicatorObservation(
            key, indicator, value, unit, None, source, release_id, missing_reason, METHOD_VERSION))

    for row in equate.itertuples(index=False):
        if row.glottocode not in in_scope:
            issues.append(QAIssue(release_id, "equate", row.glottocode, "equate_out_of_scope", ""))
            continue
        observe(row.glottocode, "equate_ai_resources", float(getattr(row, SUBINDEX)), "index_0_1", "equate")
        for measure in EQUATE_MEASURES:
            raw = getattr(row, measure)
            if measure == EARLIEST_MODEL_DATE:
                missing = raw in ("", NO_DATE)
                reason = ("no_models" if row.models_n in ("0", "0.0") else "no_observation") if missing else None
                observe(row.glottocode, f"equate_{measure}", None if missing else raw[:10], "date", "equate",
                        reason)
            else:
                observe(row.glottocode, f"equate_{measure}", float(raw) if raw != "" else None, measure,
                        "equate", None if raw != "" else "no_observation")

    joshi_by_language: dict[str, dict[int, list[str]]] = defaultdict(lambda: defaultdict(list))
    for name, klass in joshi:
        match = name_index.match(name, prefer_primary=True)
        if match.glottocode is None:
            issues.append(QAIssue(release_id, "joshi2020", name, "joshi_unmatched",
                                  f"{match.status}: {', '.join(match.candidates)}"))
        else:
            joshi_by_language[match.glottocode][klass].append(name)
    for glottocode, classes in joshi_by_language.items():
        # Aliases (e.g. "sinhala"/"sinhalese") can carry different classes;
        # publishing either would be a guess.
        if len(classes) > 1:
            issues.append(QAIssue(release_id, "joshi2020", glottocode, "joshi_conflict",
                                  "; ".join(f"{k}: {', '.join(v)}" for k, v in sorted(classes.items()))))
        else:
            observe(glottocode, "joshi_class", next(iter(classes)), "class_0_5", "joshi2020")

    by_iso = {lang.iso639_3: key for key, lang in in_scope.items() if lang.iso639_3}
    for source_id, indicator, levels, rank in (("nllb", "nllb2022_level", nllb, NLLB_RANK.__getitem__),
                                               ("omt", "omt_level", omt, _omt_rank)):
        collapsed, conflicts = _per_language_level(levels, rank, source_id, release_id)
        issues.extend(conflicts)
        for code, level in collapsed.items():
            if code in by_iso:
                observe(by_iso[code], indicator, level, "level", source_id)
        issues.extend(unmatched_code_issues(collapsed, set(by_iso), source_id, iso, release_id))
    return observations, issues
