#!/usr/bin/env python3
"""Render paper figures from the TraceBudget sweep.

Figure 1: the window cliff — success vs window length, one curve per gap.
          The vertical dashed line marks the gap+1 law.
Figure 2: anchor reliability vs anchor interval (phase-alignment cliffs).
Figure 3: gist quantisation cliff — success vs quantisation levels.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from tracebudget.analysis import load

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.dpi": 150,
})

PALETTE = ["#2e86c1", "#1e8449", "#c0392b", "#7d3c98", "#e67e22", "#2471a3", "#117a65"]


def fig_window_cliff(records, out: Path):
    fig, axes = plt.subplots(1, 3, figsize=(15.0, 4.2), sharey=True)
    for ax, E in zip(axes, [16, 24, 32]):
        gaps = sorted({r["gap"] for r in records
                       if r["study"] == "window_cliff" and r["total_events"] == E})
        for i, gap in enumerate(gaps):
            rs = sorted((r for r in records
                         if r["study"] == "window_cliff" and r["total_events"] == E and r["gap"] == gap),
                        key=lambda r: r["w"])
            if not rs:
                continue
            ws = [r["w"] for r in rs]
            ss = [r["success"] * 100 for r in rs]
            ax.plot(ws, ss, "-o", ms=3.5, lw=1.8, color=PALETTE[i % len(PALETTE)],
                    label=f"gap = {gap}")
            ax.axvline(gap + 1, color=PALETTE[i % len(PALETTE)], ls=":", lw=1.0, alpha=0.6)
        ax.axhline(90, color="#7f8c8d", lw=0.8, ls="--")
        ax.set_xlabel("Window length  w")
        ax.set_title(f"Horizon = {E} events")
        ax.legend(frameon=False, fontsize=8, title="gap")
        if ax is axes[0]:
            ax.set_ylabel("Query success rate (%)")
        ax.set_ylim(-5, 108)
    fig.suptitle("The window law: reliability collapses one step below w = gap + 1 "
                 "(dotted lines mark the law)", fontsize=11)
    fig.tight_layout()
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)


def fig_anchor(records, out: Path):
    fig, axes = plt.subplots(1, 3, figsize=(14.5, 3.9), sharey=True)
    for ax, E in zip(axes, [16, 24, 32]):
        gaps = sorted({r["gap"] for r in records
                       if r["study"] == "anchor_study" and r["total_events"] == E})
        for i, gap in enumerate(gaps):
            rs = sorted((r for r in records
                         if r["study"] == "anchor_study" and r["total_events"] == E and r["gap"] == gap),
                        key=lambda r: r["k"])
            ks = [r["k"] for r in rs]
            ss = [r["success"] * 100 for r in rs]
            ax.plot(ks, ss, "-o", ms=4, lw=1.8, color=PALETTE[i % len(PALETTE)],
                    label=f"gap = {gap}")
        ax.set_xscale("log", base=2)
        ax.set_xticks([1, 2, 4, 8, 16, 32, 64])
        ax.set_xticklabels(["1", "2", "4", "8", "16", "32", "64"])
        ax.set_xlabel("Anchor interval  k  (events per snapshot)")
        ax.set_title(f"Horizon = {E} events")
        ax.axhline(90, color="#7f8c8d", lw=0.8, ls="--")
        ax.legend(frameon=False, fontsize=8)
        if ax is axes[0]:
            ax.set_ylabel("Query success rate (%)")
        ax.set_ylim(-5, 108)
    fig.suptitle("Anchor reliability is phase-sensitive: reliability drops where the final anchor\n"
                 "lands before the target's final relocation, then returns as k grows",
                 fontsize=11, y=1.02)
    fig.tight_layout()
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)


def fig_gist(records, out: Path):
    fig, axes = plt.subplots(1, 3, figsize=(14.5, 4.0), sharey=True)
    for ax, E in zip(axes, [16, 24, 32]):
        gaps = sorted({r["gap"] for r in records
                       if r["study"] == "gist_study" and r["total_events"] == E})
        for i, gap in enumerate(gaps):
            rs = sorted((r for r in records
                         if r["study"] == "gist_study" and r["total_events"] == E and r["gap"] == gap),
                        key=lambda r: r["q"])
            if not rs:
                continue
            qs = [r["q"] for r in rs]
            ss = [r["success"] * 100 for r in rs]
            ax.plot(qs, ss, "-o", ms=4, lw=1.8, color=PALETTE[i % len(PALETTE)],
                    label=f"gap = {gap}")
        ax.axvline(4, color="#c0392b", ls=":", lw=1.2)
        ax.axhline(90, color="#7f8c8d", lw=0.8, ls="--")
        ax.set_xscale("log", base=2)
        ax.set_xticks([1, 2, 4, 8, 16, 32])
        ax.set_xticklabels(["1", "2", "4", "8", "16", "32"])
        ax.set_xlabel("Gist quantisation levels per axis  q")
        ax.set_title(f"Horizon = {E} events")
        ax.legend(frameon=False, fontsize=8)
        if ax is axes[0]:
            ax.set_ylabel("Query success rate (%)")
        ax.set_ylim(-5, 108)
    fig.suptitle("The gist resolution law: q >= 4 (half-cell precision) is required for 100%,\n"
                 "with a soft partial-reliability plateau at q = 2", fontsize=11)
    fig.tight_layout()
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)


def main():
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--sweep", default="data/sweep/sweep.json", type=Path)
    ap.add_argument("--out", default="docs/figures", type=Path)
    args = ap.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    data = load(args.sweep)
    records = data["records"]

    fig_window_cliff(records, args.out / "fig1_window_cliff.png")
    fig_anchor(records, args.out / "fig2_anchor_phase.png")
    fig_gist(records, args.out / "fig3_gist_resolution.png")
    print(f"[figures] wrote 3 figures -> {args.out}")


if __name__ == "__main__":
    main()
