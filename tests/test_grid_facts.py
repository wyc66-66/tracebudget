"""Tests for the cross-grid law verification (grid_facts)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from grid_facts import (  # noqa: E402
    CONFIGS,
    GRIDS,
    gist_law_prediction,
    gist_min_q,
    window_law_holds,
    window_minima,
)


def _rec(study, grid, E, gap, **kw):
    base = {"study": study, "grid_size": grid, "total_events": E,
            "gap": gap, "success": 1.0, "n": 200, "w": 0, "k": 0, "q": 0}
    base.update(kw)
    return base


class TestWindowMinima:
    def test_gap_plus_one_across_grids(self):
        # every (grid, config) cell: 0% at w<=gap, 100% at w=gap+1
        records = []
        for grid in GRIDS:
            for E, gap in CONFIGS:
                records.append(_rec("window_cliff", grid, E, gap, w=gap, success=0.0))
                records.append(_rec("window_cliff", grid, E, gap, w=gap + 1, success=1.0))
        assert window_minima(records) == {(g, E, gap): gap + 1
                                          for g in GRIDS for E, gap in CONFIGS}

    def test_law_holds_synthetic(self):
        records = []
        for grid in GRIDS:
            for E, gap in CONFIGS:
                records.append(_rec("window_cliff", grid, E, gap, w=gap, success=0.0))
                records.append(_rec("window_cliff", grid, E, gap, w=gap + 1, success=1.0))
        ok, passed, total = window_law_holds(records)
        assert ok and passed == total == 3 * len(CONFIGS)

    def test_law_breaks_when_shifted(self):
        records = []
        for grid in GRIDS:
            for i, (E, gap) in enumerate(CONFIGS):
                need = gap + (2 if (grid, i) == (4, 0) else 1)
                records.append(_rec("window_cliff", grid, E, gap, w=need, success=1.0))
        ok, passed, total = window_law_holds(records)
        assert not ok
        assert passed == total - 1


class TestGistMinQ:
    def test_matches_prediction(self):
        # 100% at q=2 (grid 4), q=3 (grid 8), q=4 (grid 12); 0% below
        records = []
        for grid in GRIDS:
            pred = gist_law_prediction(grid)
            for E, gap in CONFIGS:
                records.append(_rec("gist_study", grid, E, gap, q=pred - 1, success=0.0))
                records.append(_rec("gist_study", grid, E, gap, q=pred, success=1.0))
        for grid in GRIDS:
            assert gist_min_q(records, grid) == gist_law_prediction(grid)

    def test_inconsistent_across_configs_is_none(self):
        # q=2 works at E=16 but fails at E=24 on the same grid -> not a clean law
        records = [
            _rec("gist_study", 8, 16, 4, q=2, success=1.0),
            _rec("gist_study", 8, 24, 6, q=2, success=0.0),
            _rec("gist_study", 8, 16, 4, q=3, success=1.0),
            _rec("gist_study", 8, 24, 6, q=3, success=1.0),
        ]
        assert gist_min_q(records, 8) is None


class TestPrediction:
    def test_ceil_grid_over_three(self):
        assert gist_law_prediction(4) == 2
        assert gist_law_prediction(8) == 3
        assert gist_law_prediction(12) == 4
        assert gist_law_prediction(9) == 3
