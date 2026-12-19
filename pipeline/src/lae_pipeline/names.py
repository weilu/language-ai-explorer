"""Matching free-text language labels (Joshi names, census labels) to
Glottocodes without guessing: a label that fits several languages is reported
as ambiguous rather than resolved to one of them."""
from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from typing import Literal

from lae_pipeline.models import LanguageRecord
from lae_pipeline.sources.glottolog import GlottologTables

MatchStatus = Literal["exact", "alternate", "ambiguous", "none"]


def normalize(label: str) -> str:
    stripped = unicodedata.normalize("NFKD", label)
    stripped = "".join(c for c in stripped if not unicodedata.combining(c))
    return re.sub(r"[\W_]+", " ", stripped.casefold()).strip()


@dataclass(frozen=True)
class NameMatch:
    glottocode: str | None
    status: MatchStatus
    candidates: tuple[str, ...] = ()


class NameIndex:
    def __init__(self, primary: dict[str, list[str]], alternates: dict[str, list[str]]):
        self._primary = self._invert(primary)
        self._alternate = self._invert(alternates)

    @staticmethod
    def _invert(names: dict[str, list[str]]) -> dict[str, set[str]]:
        index: dict[str, set[str]] = defaultdict(set)
        for glottocode, labels in names.items():
            for label in labels:
                index[normalize(label)].add(glottocode)
        return index

    @classmethod
    def from_glottolog(cls, t: GlottologTables, languages: list[LanguageRecord]) -> NameIndex:
        in_scope = {lang.language_key for lang in languages if lang.in_scope}
        primary = {lang.language_key: [lang.name] for lang in languages if lang.in_scope}
        alternates: dict[str, list[str]] = defaultdict(list)
        for row in t.names[t.names["Language_ID"].isin(in_scope)].itertuples(index=False):
            alternates[row.Language_ID].append(row.Name)
        return cls(primary, alternates)

    def match(self, label: str, restrict_to: set[str] | None = None,
              prefer_primary: bool = False) -> NameMatch:
        """prefer_primary resolves an ambiguous label when exactly one candidate
        has it as its primary name; use it only for sources whose labels are
        primary English names (Joshi), never for census labels."""
        key = normalize(label)
        primary = self._primary.get(key, set())
        # A label that is one language's primary name and another's alternate is
        # still ambiguous; reviewed exceptions belong in the crosswalk, not here.
        found = primary | self._alternate.get(key, set())
        if restrict_to is not None:
            found &= restrict_to
        if not found:
            return NameMatch(None, "none")
        if len(found) > 1:
            primaries = found & primary
            if prefer_primary and len(primaries) == 1:
                return NameMatch(next(iter(primaries)), "exact", tuple(sorted(found)))
            return NameMatch(None, "ambiguous", tuple(sorted(found)))
        glottocode = next(iter(found))
        return NameMatch(glottocode, "exact" if glottocode in primary else "alternate", (glottocode,))
