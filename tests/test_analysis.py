"""Tests for TraceBudget memory-budget analysis."""
from __future__ import annotations

import json

import pytest

from tracebudget.analysis import (
    anchor_profile,
    gist_cliffs,
    gist_plateau_intervals,
    summarize,
    wilson_interval,
    window_cliffs,
)


class TestWilsonInterval:
    def test_zero_n(self):
        assert wilson_interval(0, 0) == (0.0, 0.0)

    def test_p0(self):
        lo, hi = wilson_interval(0, 200)
        assert lo >= 0.0
        assert hi < 0.03

    def test_p1(self):
        lo, hi = wilson_interval(200, 200)
        assert lo > 0.97
        assert hi <= 1.0

    def test_contains_p(self):
        lo, hi = wilson_interval(100, 200)
        assert lo <= 0.5 <= hi


def _rec(study, E, gap, **kw):
    base = {"study": study, "total_events": E, "gap": gap, "success": 1.0, "n": 200}
    base.update(kw)
    return base


class TestWindowCliffs:
    def test_gap_plus_one_law(self):
        # for gap g, success is 0 until w=g+1, then 1.0
        records = []
        for E, gap in [(10, 2), (50, 4), (200, 4)]:
            for w in range(1, gap + 3):
                records.append(_rec("window_cliff", E, gap, w=w, success=0.0 if w <= gap else 1.0))
        cliffs = window_cliffs(records, [2, 4], [10, 50, 200])
        by = {(c["total_events"], c["gap"]): c for c in cliffs}
        # w90 == gap+1 independent of episode length
        assert by[(10, 2)]["w90"] == 3
        assert by[(50, 4)]["w90"] == 5
        assert by[(200, 4)]["w90"] == 5
        assert by[(10, 2)]["formula"] == "gap+1"

    def test_w50_before_w90(self):
        records = [
            _rec("window_cliff", 20, 3, w=1, success=0.1),
            _rec("window_cliff", 20, 3, w=2, success=0.6),
            _rec("window_cliff", 20, 3, w=4, success=1.0),
        ]
        c = window_cliffs(records, [3], [20])[0]
        assert c["w50"] == 2
        assert c["w90"] == 4


class TestAnchorProfile:
    def test_phase_sensitivity(self):
        # anchor interval k: reliable until k=5, then fails
        records = [_rec("anchor_study", 40, 3, k=k, success=1.0 if k <= 5 else 0.5)
                   for k in range(1, 9)]
        a = anchor_profile(records, [3], [40])[0]
        assert a["max_reliable_k"] == 5
        assert a["first_fail_k"] == 6

    def test_non_monotonic_detected(self):
        records = [_rec("anchor_study", 40, 3, k=3, success=0.8),
                   _rec("anchor_study", 40, 3, k=4, success=1.0),
                   _rec("anchor_study", 40, 3, k=5, success=0.7)]
        a = anchor_profile(records, [3], [40])[0]
        assert a["non_monotonic"] is True

    def test_all_fail(self):
        records = [_rec("anchor_study", 40, 3, k=1, success=0.2),
                   _rec("anchor_study", 40, 3, k=2, success=0.3)]
        a = anchor_profile(records, [3], [40])[0]
        assert a["max_reliable_k"] == 0


class TestGist:
    def test_q90_found(self):
        records = [_rec("gist_study", 30, 2, q=2, success=0.6),
                   _rec("gist_study", 30, 2, q=4, success=0.95),
                   _rec("gist_study", 30, 2, q=8, success=1.0)]
        g = gist_cliffs(records, [2], [30])[0]
        assert g["q90"] == 4  # first q reaching 90%

    def test_q90_none(self):
        records = [_rec("gist_study", 30, 2, q=4, success=0.3)]
        g = gist_cliffs(records, [2], [30])[0]
        assert g["q90"] is None

    def test_plateau_intervals(self):
        records = [_rec("gist_study", 30, 2, q=1, success=0.5, n=200),
                   _rec("gist_study", 30, 2, q=2, success=0.6, n=200)]
        pi = gist_plateau_intervals(records)
        assert len(pi) == 2
        for p in pi:
            assert p["ci_lo"] <= p["ci_hi"]
            assert p["n"] == 200


class TestSummarize:
    def _data(self):
        records = [
            _rec("window_cliff", 20, 3, w=1, success=0.1),
            _rec("window_cliff", 20, 3, w=4, success=1.0),
            _rec("anchor_study", 20, 3, k=4, success=1.0),
            _rec("gist_study", 20, 3, q=4, success=0.95),
        ]
        return {"meta": {"name": "t"}, "records": records}

    def test_summarize_shape(self, tmp_path):
        f = tmp_path / "sweep.json"
        f.write_text(json.dumps(self._data()), encoding="utf-8")
        s = summarize(f)
        assert set(s) >= {"window_cliffs", "anchor_profiles", "gist_cliffs"}
        assert s["window_cliffs"][0]["w90"] == 4
