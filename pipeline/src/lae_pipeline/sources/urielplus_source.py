"""URIEL+ (Khan et al. 2025, CC BY-SA 4.0) feature vectors per distance type,
extracted the same way URIELPlus.new_distance builds them so distances can be
computed for all languages at once instead of pair by pair."""
from __future__ import annotations

import warnings
from dataclasses import dataclass

import numpy as np
from urielplus import urielplus as up

SOURCE_ID = "urielplus"
MISSING = -1.0
# Typological feature prefixes per distance type; genetic, featural and
# geographic use every feature of their table.
TYPOLOGICAL_PREFIX = {"syntactic": "S_", "phonological": "P_", "inventory": "INV_", "morphological": "M_"}


@dataclass(frozen=True)
class FeatureMatrix:
    glottocodes: np.ndarray
    values: np.ndarray  # languages x features, MISSING where unknown
    mask: np.ndarray    # True where the language has a value for the feature


def _aggregate(data: np.ndarray, how: str) -> np.ndarray:
    """Collapses per-source values (languages x features x sources) to one value
    per feature over known values, as URIEL+ does: max under its default 'U'
    aggregation, mean for geographic."""
    if data.shape[2] == 1:
        return data[:, :, 0].astype(np.float64)
    known = np.where(np.isfinite(data) & (data != MISSING), data, np.nan).astype(np.float64)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)  # all-NaN slices are expected
        reduced = np.nanmean(known, axis=2) if how == "mean" else np.nanmax(known, axis=2)
    return np.where(np.isnan(reduced), MISSING, reduced)


def load_feature_matrices(metrics: tuple[str, ...]) -> dict[str, FeatureMatrix]:
    uriel = up.URIELPlus()
    uriel.set_glottocodes()
    matrices = {}
    for metric in metrics:
        idx = uriel.map_new_distance_to_loaded_features(metric)
        data = np.asarray(uriel.data[idx])
        feats = np.asarray(uriel.feats[idx])
        if metric in TYPOLOGICAL_PREFIX:
            keep = np.char.startswith(feats.astype(str), TYPOLOGICAL_PREFIX[metric])
            data = data[:, keep, :]
        # A feature counts as present unless every source marks it missing,
        # matching the shared-feature test in URIELPlus.new_distance.
        mask = ~np.all(data == MISSING, axis=2)
        how = "mean" if metric == "geographic" or uriel.aggregation == "A" else "max"
        values = _aggregate(data, how)
        matrices[metric] = FeatureMatrix(np.asarray(uriel.langs[idx]).astype(str), values, mask)
    return matrices
