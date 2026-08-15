#!/usr/bin/env python3
"""Sweep memory budgets against long-horizon task reliability.

Three sub-sweeps:

1. **window-cliff** — fix the task, sweep the window length. Where does
   reliability collapse when the window can no longer span the gap between
   the target's last visibility and the query?
2. **anchor-study** — sweep the anchor interval (and the gap) with window and
   gist disabled, measuring how far periodic full snapshots can reach.
3. **gist-study** — sweep gist quantisation levels with window/anchor off,
   measuring the lossy-global-summary trade-off.
4. **capacity-parity** — hold the *storage capacity* (stored object-position
   pairs) fixed and compare the three memory designs at equal footprint.

Results are written to ``data/sweep/sweep.json``.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np

from tracebudget.episode import make_episode
from tracebudget.memory import MemoryBudget
from tracebudget.policy import solve

OBJECTS = ("red", "blue", "green", "yellow")
SIZE = 8
N_SEEDS = 200


def window_cliff(gap_values, w_values, total_events, n_seeds):
    records = []
    for E in total_events:
        for gap in gap_values:
            for w in w_values:
                ok = 0
                for s in range(n_seeds):
                    ep = make_episode(seed=s, objects=OBJECTS, size=SIZE,
                                      total_events=E, gap=gap, hide_target=True)
                    if solve(ep, MemoryBudget(window=w)):
                        ok += 1
                records.append({
                    "study": "window_cliff", "total_events": E, "gap": gap,
                    "w": w, "k": 0, "q": 0,
                    "success": ok / n_seeds, "n": n_seeds,
                })
    return records


def anchor_study(gap_values, k_values, total_events, n_seeds, target_moves=3):
    records = []
    for E in total_events:
        for gap in gap_values:
            for k in k_values:
                ok = 0
                for s in range(n_seeds):
                    ep = make_episode(seed=s, objects=OBJECTS, size=SIZE,
                                      total_events=E, gap=gap, hide_target=True,
                                      target_moves=target_moves)
                    if solve(ep, MemoryBudget(window=0, anchor=k)):
                        ok += 1
                records.append({
                    "study": "anchor_study", "total_events": E, "gap": gap,
                    "w": 0, "k": k, "q": 0, "target_moves": target_moves,
                    "success": ok / n_seeds, "n": n_seeds,
                })
    return records


def gist_study(gap_values, q_values, total_events, n_seeds, tolerance=1):
    records = []
    for E in total_events:
        for gap in gap_values:
            for q in q_values:
                ok = 0
                for s in range(n_seeds):
                    ep = make_episode(seed=s, objects=OBJECTS, size=SIZE,
                                      total_events=E, gap=gap, hide_target=True)
                    if solve(ep, MemoryBudget(window=0, anchor=0, gist=q),
                             tolerance=tolerance):
                        ok += 1
                records.append({
                    "study": "gist_study", "total_events": E, "gap": gap,
                    "w": 0, "k": 0, "q": q,
                    "success": ok / n_seeds, "n": n_seeds,
                })
    return records


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/sweep", type=Path)
    ap.add_argument("--seeds", type=int, default=N_SEEDS)
    ap.add_argument("--window-cliff", action="store_true", default=True)
    ap.add_argument("--anchor-study", action="store_true", default=True)
    ap.add_argument("--gist-study", action="store_true", default=True)
    args = ap.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    n_seeds = args.seeds

    total_events = [16, 24, 32]
    gap_sets = {16: [4, 6, 8], 24: [6, 12, 16], 32: [8, 16, 24]}

    records = []
    for E in total_events:
        gaps = gap_sets[E]
        if args.window_cliff:
            w_max = max(gaps) + 4
            w_values = list(range(0, w_max + 1))
            records += window_cliff(gaps, w_values, [E], n_seeds)
        if args.anchor_study:
            records += anchor_study(gaps, [1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48], [E], n_seeds)
        if args.gist_study:
            records += gist_study(gaps, [1, 2, 4, 8, 16, 32], [E], n_seeds)

    result = {
        "meta": {
            "objects": list(OBJECTS),
            "grid_size": SIZE,
            "seeds_per_cell": n_seeds,
            "memory_components": ["window", "anchor", "gist"],
            "total_events": total_events,
            "gap_sets": {str(E): gap_sets[E] for E in total_events},
        },
        "records": records,
    }
    out = args.out / "sweep.json"
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[sweep] wrote {len(records)} records -> {out}")

    # quick sanity print
    for r in records[:5]:
        print(" ", r)


if __name__ == "__main__":
    main()
