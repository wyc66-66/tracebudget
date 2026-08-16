#!/usr/bin/env python3
"""Cross-grid validation of the three budget laws.

The window and gist laws in the main report are measured on an 8x8 grid. This
script re-runs the same two studies on 4x4 and 12x12 grids to test whether the
laws are properties of the task construction rather than of the 8x8 grid:

- **window law** — the minimal window is `gap + 1`, independent of episode
  length. If the law is a property of the event stream (not the grid), it must
  hold unchanged on any grid size.
- **gist law** — reliability needs cell width <= 3, i.e. `q >= ceil(grid/3)`
  levels per axis. If resolution is a property of the world grid, the required
  q must *scale* with grid size: q >= 2 on a 4x4 grid, q >= 3 on 8x8,
  q >= 4 on a 12x12 grid.

The anchor law is phase-sensitivity of periodic snapshots against the event
stream; it does not reference grid coordinates, so it is not re-measured here.

Results are written to ``data/sweep/grid_sweep.json``.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tracebudget.episode import make_episode
from tracebudget.memory import MemoryBudget
from tracebudget.policy import solve

OBJECTS = ("red", "blue", "green", "yellow")
GRIDS = (4, 8, 12)
N_SEEDS = 200


def window_at(size: int, total_events: int, gap: int, w: int, n_seeds: int) -> float:
    ok = 0
    for s in range(n_seeds):
        ep = make_episode(seed=s, objects=OBJECTS, size=size,
                          total_events=total_events, gap=gap, hide_target=True)
        if solve(ep, MemoryBudget(window=w)):
            ok += 1
    return ok / n_seeds


def gist_at(size: int, total_events: int, gap: int, q: int, n_seeds: int) -> float:
    ok = 0
    for s in range(n_seeds):
        ep = make_episode(seed=s, objects=OBJECTS, size=size,
                          total_events=total_events, gap=gap, hide_target=True)
        if solve(ep, MemoryBudget(window=0, anchor=0, gist=q), tolerance=1):
            ok += 1
    return ok / n_seeds


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/sweep", type=Path)
    ap.add_argument("--seeds", type=int, default=N_SEEDS)
    args = ap.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    n = args.seeds

    # horizons x gaps: reuse the main report's configurations (two gaps each,
    # chosen so window and gist laws are testable on every grid size)
    configs = [(16, 4), (16, 8), (24, 6), (24, 16), (32, 8), (32, 24)]
    window_ws = list(range(0, 28))   # max gap here is 24 -> w up to 25
    gist_qs = [1, 2, 3, 4, 6, 8, 12, 16]   # 3 added to test q = ceil(size/3)

    records = []
    for size in GRIDS:
        for E, gap in configs:
            for w in window_ws:
                records.append({
                    "study": "window_cliff", "grid_size": size,
                    "total_events": E, "gap": gap, "w": w, "k": 0, "q": 0,
                    "success": window_at(size, E, gap, w, n), "n": n,
                })
            for q in gist_qs:
                records.append({
                    "study": "gist_study", "grid_size": size,
                    "total_events": E, "gap": gap, "w": 0, "k": 0, "q": q,
                    "success": gist_at(size, E, gap, q, n), "n": n,
                })

    result = {
        "meta": {
            "objects": list(OBJECTS),
            "grid_sizes": list(GRIDS),
            "seeds_per_cell": n,
            "configs": [list(c) for c in configs],
            "note": "anchor law is phase-sensitivity against the event stream "
                    "and does not reference grid coordinates, so it is not "
                    "re-measured here.",
        },
        "records": records,
    }
    out = args.out / "grid_sweep.json"
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[grid-sweep] wrote {len(records)} records -> {out}")


if __name__ == "__main__":
    main()
