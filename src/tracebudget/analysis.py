"""Statistical analysis of the memory-budget sweep.

Extracts three artefacts from the raw sweep:

1. **Window cliff locations** — for each (horizon, gap) the minimal window
   length reaching >=50% and >=90% success. These are the "minimum memory
   budgets" the task actually requires.
2. **Anchor reliability** — success as a function of anchor interval, and the
   first interval at which the periodic snapshot loses the target's final
   relocation (the phase-alignment failure).
3. **Gist quantisation cliff** — the coarsest quantisation that still resolves
   the answer cell.
"""
from __future__ import annotations

import json
from math import sqrt
from pathlib import Path


def wilson_interval(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def load(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _by(records, *keys):
    out = {}
    for r in records:
        out[tuple(r[k] for k in keys)] = r
    return out


def window_cliffs(records, gap_values, total_events) -> list[dict]:
    rows = []
    for E in total_events:
        for gap in gap_values:
            rs = [r for r in records
                  if r["study"] == "window_cliff" and r["total_events"] == E and r["gap"] == gap]
            if not rs:
                continue
            w50 = w90 = None
            for r in sorted(rs, key=lambda r: r["w"]):
                if w50 is None and r["success"] >= 0.5:
                    w50 = r["w"]
                if w90 is None and r["success"] >= 0.9:
                    w90 = r["w"]
            rows.append({
                "total_events": E, "gap": gap, "w50": w50, "w90": w90,
                "formula": f"gap+{int((w90 or 0) - gap)}" if w90 else None,
            })
    return rows


def anchor_profile(records, gap_values, total_events) -> list[dict]:
    rows = []
    for E in total_events:
        for gap in gap_values:
            rs = [r for r in records
                  if r["study"] == "anchor_study" and r["total_events"] == E and r["gap"] == gap]
            if not rs:
                continue
            prof = sorted(((r["k"], r["success"]) for r in rs), key=lambda kv: kv[0])
            ok_ks = [k for k, s in prof if s >= 0.9]
            first_fail = next((k for k, s in prof if s < 0.9), None)
            rows.append({
                "total_events": E, "gap": gap,
                "profile": [{"k": k, "success": s} for k, s in prof],
                "max_reliable_k": max(ok_ks) if ok_ks else 0,
                "first_fail_k": first_fail,
                "non_monotonic": any(
                    prof[i][1] < 0.9 < prof[i + 1][1] for i in range(len(prof) - 1)
                ),
            })
    return rows


def gist_cliffs(records, gap_values, total_events) -> list[dict]:
    rows = []
    for E in total_events:
        for gap in gap_values:
            rs = [r for r in records
                  if r["study"] == "gist_study" and r["total_events"] == E and r["gap"] == gap]
            if not rs:
                continue
            q90 = None
            for r in sorted(rs, key=lambda r: r["q"]):
                if r["success"] >= 0.9:
                    q90 = r["q"]
                    break
            rows.append({"total_events": E, "gap": gap, "q90": q90})
    return rows


def gist_plateau_intervals(records) -> list[dict]:
    """Wilson 95% intervals for the gist partial-reliability plateau (q=1,2)."""
    out = []
    for q in (1, 2):
        rs = [r for r in records if r["study"] == "gist_study" and r["q"] == q]
        if not rs:
            continue
        n = rs[0]["n"]
        lo, hi = min(r["success"] for r in rs), max(r["success"] for r in rs)
        ci_lo = min(wilson_interval(int(round(r["success"] * n)), n)[0] for r in rs)
        ci_hi = max(wilson_interval(int(round(r["success"] * n)), n)[1] for r in rs)
        out.append({
            "q": q, "min_success": lo, "max_success": hi,
            "n": n, "ci_lo": ci_lo, "ci_hi": ci_hi,
        })
    return out


def summarize(path: Path) -> dict:
    data = load(path)
    records = data["records"]
    gaps_all = sorted({r["gap"] for r in records})
    events_all = sorted({r["total_events"] for r in records})

    return {
        "meta": data["meta"],
        "window_cliffs": window_cliffs(records, gaps_all, events_all),
        "anchor_profiles": anchor_profile(records, gaps_all, events_all),
        "gist_cliffs": gist_cliffs(records, gaps_all, events_all),
        "gist_plateau_intervals": gist_plateau_intervals(records),
    }


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--sweep", default="data/sweep/sweep.json", type=Path)
    ap.add_argument("--out", default="data/sweep/summary.json", type=Path)
    args = ap.parse_args()

    summary = summarize(args.sweep)
    args.out.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print("window cliff (E, gap -> w90):")
    for c in summary["window_cliffs"]:
        print(f"  E={c['total_events']:2d} gap={c['gap']:2d} -> w90={c['w90']} "
              f"({c['formula']})")
    print("\nanchor reliability:")
    for a in summary["anchor_profiles"]:
        print(f"  E={a['total_events']:2d} gap={a['gap']:2d} max_reliable_k={a['max_reliable_k']} "
              f"first_fail={a['first_fail_k']} non_monotonic={a['non_monotonic']}")
    print("\ngist quantisation:")
    for g in summary["gist_cliffs"]:
        print(f"  E={g['total_events']:2d} gap={g['gap']:2d} q90={g['q90']}")
    print("\ngist plateau intervals (95% Wilson):")
    for g in summary["gist_plateau_intervals"]:
        print(f"  q={g['q']} success {g['min_success']:.3f}-{g['max_success']:.3f} "
              f"CI [{g['ci_lo']:.3f}, {g['ci_hi']:.3f}]")
