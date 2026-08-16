# TraceBudget

**How much memory does a long-horizon task actually need?**

A quantitative map of the memory-budget → reliability boundary for
persistent-memory policies on non-Markovian manipulation tasks — the exact
trade-off at the heart of MemoryWAM-style world action models.

We build deterministic tabletop episodes in which the target object is hidden
or relocated mid-episode (the query answer exists only in the past), then
sweep three memory components across budget axes and measure where
reliability collapses.

**Scale:** 342 budget cells × 200 seeds each = **68,400 deterministic
episodes**, plus a cross-grid validation sweep (648 cells at 4×4/8×8/12×12)
that re-derives both laws, all in pure Python (seconds on a laptop). Every
claim is derived by `scripts/paper_facts.py` / `scripts/grid_facts.py` from a
sweep table.

## The three laws

| Component | Budget knob | Law | Failure mode |
|---|---|---|---|
| Window | `w` snapshots | `w = gap + 1`, independent of episode length | trace evicted |
| Anchor | `k` events/snapshot | reliability is **phase-sensitive**: the last anchor must land after the target's final relocation | periodic snapshots miss the event |
| Gist | `q` levels/axis | `q ≥ ceil(grid/3)` (cell ≤ 3; verified at grids 4/8/12) | quantisation merges the answer cell |

Headline: the window has a one-step-wide cliff (100% at `gap+1`, ~0% at
`gap`); anchors are reliable or broken depending on their *phase* against the
event stream; gist degrades steeply but softly (q=2 still answers ~60% of
queries). The required window depends only on the gap, not the episode
length — the same gap needs the same window at horizons 16 and 32 — and the
cross-grid sweep confirms the window law is also independent of the world
discretisation (18/18 cells at grids 4×4, 8×8, 12×12).

## Repository layout

```
tracebudget/
├── src/tracebudget/
│   ├── episode.py      # deterministic non-Markovian task generator
│   ├── memory.py       # window / anchor / gist memory components
│   ├── policy.py       # memory-augmented retrieval policy
│   ├── analysis.py     # cliff locations, anchor phase, gist resolution
│   └── ui/app.py       # FastAPI dashboard
├── scripts/
│   ├── run_sweep.py    # full budget sweep (window/anchor/gist)
│   ├── render_figures.py
│   └── render_paper.py
├── ui/static/index.html
├── docs/paper/report.md
└── data/sweep/sweep.json
```

## Reproduce

```bash
# install (analysis + figures + report + dashboard)
pip install -e ".[paper,ui]"

# full sweep (342 cells × 200 seeds; seconds on a laptop)
python scripts/run_sweep.py --seeds 200 --out data/sweep

# analysis + figures + report
python src/tracebudget/analysis.py --sweep data/sweep/sweep.json
python scripts/render_figures.py --sweep data/sweep/sweep.json
python scripts/render_paper.py
```

## Tests

```bash
python -m pytest -q        # 13 tests: the three laws, Wilson intervals, cliffs
```

CI (`.github/workflows/ci.yml`) runs the suite on every push to `main`.

## Dashboard

```bash
python -m uvicorn tracebudget.ui.app:app --port 8738
# open http://localhost:8738
```

## Method

- **Tasks:** 8×8 tabletop, 4 colour objects, `place/move/hide/reveal/query`
  events; target answer placed `gap` events before the query and hidden.
  Non-Markovian by construction: a memoryless policy scores 0% everywhere.
- **Horizons:** 16 / 24 / 32 events; gaps 4–24.
- **Memory:** window (exact, recent) → anchor (last-known snapshot every k
  events) → gist (quantised global summary), consulted most-specific-first.
- **Full sweep:** 342 budget×task cells, 200 seeds each (68,400 episodes).
---

## Live report

The technical report, figures and every number are served at **[https://wyc66-66.github.io/tracebudget/](https://wyc66-66.github.io/tracebudget/)**.
