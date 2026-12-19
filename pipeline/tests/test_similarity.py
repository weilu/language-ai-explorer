import numpy as np
import pytest
from urielplus import urielplus as up

from lae_pipeline.models import LanguageRecord
from lae_pipeline.similarity import (SIMILARITY_METRICS, angular_distance_matrix, genealogical_relatives,
                                     top_k_neighbours)
from lae_pipeline.sources.urielplus_source import load_feature_matrices


@pytest.fixture(scope="module")
def matrices():
    return load_feature_matrices(SIMILARITY_METRICS)


@pytest.fixture(scope="module")
def library():
    uriel = up.URIELPlus()
    uriel.set_glottocodes()
    return uriel


def distance(matrices, metric, a, b):
    fm = matrices[metric]
    row = np.where(fm.glottocodes == a)[0]
    col = np.where(fm.glottocodes == b)[0][0]
    dist, _ = angular_distance_matrix(fm, row)
    return dist[0, col]


def test_khmu_vietnamese_reference(matrices):
    # Values returned by URIELPlus().new_distance on 2026-12-19.
    assert distance(matrices, "genetic", "khmu1256", "viet1252") == pytest.approx(0.7837, abs=1e-4)
    assert distance(matrices, "syntactic", "khmu1256", "viet1252") == pytest.approx(0.3661, abs=1e-4)


@pytest.mark.slow
@pytest.mark.parametrize("metric", SIMILARITY_METRICS)
def test_parity_with_urielplus(matrices, library, metric):
    rng = np.random.default_rng(0)
    codes = matrices[metric].glottocodes
    for _ in range(50):
        a, b = rng.choice(codes, size=2, replace=False)
        try:
            expected = library.new_distance(metric, str(a), str(b))
        except ValueError as exc:
            assert "No shared" in str(exc)
            assert np.isnan(distance(matrices, metric, a, b))
            continue
        assert distance(matrices, metric, a, b) == pytest.approx(expected, abs=1e-4), (a, b)


def lang(key, name, path=(), in_scope=True):
    return LanguageRecord(key, key, None, name, path[0] if path else None, "F", None, tuple(path), tuple(path),
                          None, in_scope, None if in_scope else "category:Sign_Language")


def test_top_k_excludes_self_and_out_of_scope(matrices):
    languages = [lang("khmu1256", "Khmu"), lang("viet1252", "Vietnamese"), lang("cent1989", "Central Khmer"),
                 lang("thai1261", "Thai", in_scope=False), lang("zzzz0000", "Not in URIEL+")]
    records, qa = top_k_neighbours(matrices, languages, k=10)
    for record in records:
        assert record.source_key != record.target_key
        assert "thai1261" not in (record.source_key, record.target_key)
    genetic = [r for r in records if r.source_key == "viet1252" and r.metric == "genetic"]
    assert {r.target_key for r in genetic} == {"khmu1256", "cent1989"}
    assert all(0 < r.shared_features <= r.total_features for r in genetic)
    assert ("zzzz0000", "urielplus_missing") in {(i.identifier, i.issue_type) for i in qa}


def test_relatives_share_deepest_ancestor():
    languages = [
        lang("viet1252", "Vietnamese", ("aust1305", "viet1250", "viet1251")),
        lang("muon1246", "Muong", ("aust1305", "viet1250", "viet1251")),
        lang("khmu1256", "Khmu", ("aust1305", "khmu1255")),
        lang("bilu1245", "Bilua"),
    ]
    relatives = genealogical_relatives(languages, k=10)
    vietnamese = [r for r in relatives if r.source_key == "viet1252"]
    assert [(r.target_key, r.depth) for r in vietnamese] == [("muon1246", 3), ("khmu1256", 1)]
    assert vietnamese[0].shared_ancestor == "viet1251"
    assert not [r for r in relatives if r.source_key == "bilu1245"]
