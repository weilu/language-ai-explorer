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

    def match(self, label: str, restrict_to: set[str] | None = None) -> NameMatch:
        key = normalize(label)
        # Primary names win over alternates so "Lao" is never shadowed by an
        # alternate name of some other language.
        for status, index in (("exact", self._primary), ("alternate", self._alternate)):
            found = index.get(key, set())
            if restrict_to is not None:
                found = found & restrict_to
            if len(found) == 1:
                return NameMatch(next(iter(found)), status, tuple(found))
            if len(found) > 1:
                return NameMatch(None, "ambiguous", tuple(sorted(found)))
        return NameMatch(None, "none")
