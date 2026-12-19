from __future__ import annotations

from collections.abc import Iterable

from lae_pipeline.models import QAIssue
from lae_pipeline.sources.iso639 import Iso639Table


def unmatched_code_issues(codes: Iterable[str], matched: set[str], source_id: str,
                          iso: Iso639Table, release_id: str) -> list[QAIssue]:
    """One issue per source code that joined to no in-scope language, separating
    macrolanguage codes (never merged by design) from other misses."""
    return [
        QAIssue(release_id, source_id, code,
                "unmatched_iso_macrolanguage" if code in iso.macrolanguages else "unmatched_iso",
                iso.names.get(code, ""))
        for code in sorted(set(codes) - matched)
    ]
