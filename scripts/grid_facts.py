#!/usr/bin/env python3
"""Extract the cross-grid law verification claims for the report.

Reads ``data/sweep/grid_sweep.json`` (produced by ``run_grid_sweep.py``) and
prints the exact numbers the report's cross-grid section quotes:
the window-law minimal w per (grid, horizon, gap), the gist-law minimal q per
grid, and the cell-size error rule that explains the q = ceil(grid/3) boundary.
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

CONFIGS = [(16, 4), (16, 8), (24, 6), (24, 16), (32, 8), (32, 24)]
GRIDS = (4, 8, 12)
GIST_QS = (1, 2, 3, 4, 6, 8, 12, 16)


def window_minima(records: list[dict]) -> dict:
    """Minimal window w reaching >=90% success, keyed by (grid, E, gap)."""
    w_min: dict[tuple[int, int, int], int | None] = defaultdict(lambda: None)
    for r in records:
        if r["study"] != "window_cliff":
            continue
        key = (r["grid_size"], r["total_events"], r["gap"])
        if r["success"] >= 0.9 and (w_min[key] is None or r["w"] < w_min[key]):
            w_min[key] = r["w"]
    return dict(w_min)


def window_law_holds(records: list[dict]) -> tuple[bool, int, int]:
    """Whether w_min == gap+1 everywhere; returns (holds, passed, total)."""
    w_min = window_minima(records)
    ok, total = 0, 0
    for size in GRIDS:
        for E, gap in CONFIGS:
            total += 1
            if w_min.get((size, E, gap)) == gap + 1:
                ok += 1
    return ok == total, ok, total


def gist_min_q(records: list[dict], grid_size: int) -> int | None:
    """Minimal q (in GIST_QS order) reaching >=90% on the given grid, across
    every (horizon, gap) configuration (must hold on all of them)."""
    per_conf: dict[tuple[int, int], int | None] = {}
    for E, gap in CONFIGS:
        cell = [r for r in records
                if r["study"] == "gist_study"
                and r["grid_size"] == grid_size
                and r["total_events"] == E and r["gap"] == gap]
        cell.sort(key=lambda r: GIST_QS.index(r["q"]))
        m = next((r["q"] for r in cell if r["success"] >= 0.9), None)
        per_conf[(E, gap)] = m
    vals = {per_conf[c] for c in CONFIGS}
    if None in vals:
        return None
    return min(vals) if len(vals) == 1 else None


def gist_law_prediction(grid_size: int) -> int:
    return grid_size // 3 + (1 if grid_size % 3 else 0)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sweep", default="data/sweep/grid_sweep.json", type=Path)
    args = ap.parse_args()
    data = json.loads(Path(args.sweep).read_text(encoding="utf-8"))
    recs = data["records"]

    print("== window law across grids (minimal w for >=90% success) ==")
    w_min = window_minima(recs)
    ok_all = 0
    for size in GRIDS:
        for E, gap in CONFIGS:
            m = w_min.get((size, E, gap))
            ok = m == gap + 1
            ok_all += int(ok)
            print(f"  grid {size} E {E} gap {gap}: w_min={m} (law {gap + 1}) {'OK' if ok else 'FAIL'}")
    print(f"  window law holds in {ok_all}/{3 * len(CONFIGS)} (grid, config) cells")

    print("\n== gist law across grids (minimal q for >=90% success) ==")
    for size in GRIDS:
        q = gist_min_q(recs, size)
        print(f"  grid {size}: minimal q = {q}  |  prediction ceil(grid/3) = {gist_law_prediction(size)}")

    print("\n== cell-width error rule ==")
    print("  gist quantises to the cell centre; because the centre index is")
    print("  floored, the max error is floor(cell/2), so one-cell tolerance")
    print("  requires cell <= 3, i.e. q >= ceil(grid/3).")
    for size, q in [(8, 3), (12, 4), (4, 2)]:
        print(f"  grid {size} q={q}: cell={size/q:.3f}, floor(cell/2)={int(size/q)//2} <= 1")


if __name__ == "__main__":
    main()

