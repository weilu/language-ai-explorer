"""Candidate related languages: URIEL+ typological/genetic/geographic distances
and Glottolog genealogy. These suggest languages to investigate together; they
are not validated transfer recommendations."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

import numpy as np

from lae_pipeline.models import LanguageRecord, QAIssue
from lae_pipeline.sources.urielplus_source import SOURCE_ID, FeatureMatrix

SIMILARITY_METRICS = ("genetic", "syntactic", "phonological", "inventory", "featural", "geographic")
BATCH_ROWS = 500


@dataclass(frozen=True)
class SimilarityRecord:
    source_key: str
    target_key: str
    metric: str
    distance: float
    shared_features: int
    total_features: int
    source_id: str = SOURCE_ID


@dataclass(frozen=True)
class RelativeRecord:
    source_key: str
    target_key: str
    shared_ancestor: str
    depth: int


def angular_distance_matrix(fm: FeatureMatrix, rows: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Angular distance from each selected language to every language, over the
    features both have (URIELPlus._angular_distance on shared features).
    Returns (distance, shared feature count); distance is NaN with no overlap."""
    m = fm.mask.astype(np.float64)
    x = np.where(fm.mask, fm.values, 0.0)
    xr, mr = x[rows], m[rows]
    dot = xr @ x.T
    norm_i = (xr ** 2) @ m.T     # |x_i|^2 over features j also has
    norm_j = mr @ (x ** 2).T     # |x_j|^2 over features i also has
    sum_i = xr @ m.T
    sum_j = mr @ x.T
    shared = mr @ m.T

    with np.errstate(divide="ignore", invalid="ignore"):
        cos = dot / np.sqrt(norm_i * norm_j)
        # URIEL+ replaces an all-zero vector with a constant 1e-10 vector, whose
        # unit vector is 1/sqrt(shared) in every component.
        cos = np.where((norm_i == 0) & (norm_j > 0), sum_j / np.sqrt(norm_j * shared), cos)
        cos = np.where((norm_j == 0) & (norm_i > 0), sum_i / np.sqrt(norm_i * shared), cos)
        cos = np.where((norm_i == 0) & (norm_j == 0), 1.0, cos)
    distance = np.round(2 * np.arccos(np.clip(cos, -1.0, 1.0)) / np.pi, 4)
    distance[shared == 0] = np.nan
    return distance, shared.astype(int)


def top_k_neighbours(matrices: dict[str, FeatureMatrix], languages: list[LanguageRecord],
                     k: int = 10, release_id: str = "") -> tuple[list[SimilarityRecord], list[QAIssue]]:
    in_scope = {lang.language_key for lang in languages if lang.in_scope}
    covered: set[str] = set()
    records: list[SimilarityRecord] = []
    for metric, fm in matrices.items():
        present = np.isin(fm.glottocodes, list(in_scope))
        idx = np.where(present)[0]
        covered.update(fm.glottocodes[idx])
        total = fm.values.shape[1]
        for start in range(0, len(idx), BATCH_ROWS):
            rows = idx[start:start + BATCH_ROWS]
            dist, shared = angular_distance_matrix(fm, rows)
            dist = dist[:, idx]
            shared = shared[:, idx]
            dist[np.arange(len(rows)), np.arange(start, start + len(rows))] = np.nan  # exclude self
            order = np.argsort(np.where(np.isnan(dist), np.inf, dist), axis=1, kind="stable")[:, :k]
            for r, row in enumerate(rows):
                for c in order[r]:
                    if np.isnan(dist[r, c]):
                        break
                    records.append(SimilarityRecord(str(fm.glottocodes[row]), str(fm.glottocodes[idx[c]]),
                                                    metric, float(dist[r, c]), int(shared[r, c]), total))
    issues = [QAIssue(release_id, SOURCE_ID, key, "urielplus_missing", "")
              for key in sorted(in_scope - covered)]
    return records, issues


def genealogical_relatives(languages: list[LanguageRecord], k: int = 10) -> list[RelativeRecord]:
    in_scope = [lang for lang in languages if lang.in_scope]
    members: dict[str, set[str]] = defaultdict(set)
    for lang in in_scope:
        for node in lang.classification_path:
            members[node].add(lang.language_key)
    names = {lang.language_key: lang.name for lang in in_scope}

    relatives = []
    for lang in in_scope:
        seen = {lang.language_key}
        for depth in range(len(lang.classification_path), 0, -1):
            node = lang.classification_path[depth - 1]
            for target in sorted(members[node] - seen, key=names.get):
                if len(seen) > k:
                    break
                relatives.append(RelativeRecord(lang.language_key, target, node, depth))
                seen.add(target)
    return relatives
