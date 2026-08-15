# TraceBudget

**How much memory does a long-horizon task actually need?**

A quantitative map of the memory-budget → reliability boundary for
persistent-memory policies on non-Markovian manipulation tasks — the exact
trade-off at the heart of MemoryWAM-style world action models.

We build deterministic tabletop episodes in which the target object is hidden
or relocated mid-episode (the query answer exists only in the past), then
sweep three memory components across budget axes and measure where
reliability collapses.

## The three laws

| Component | Budget knob | Law | Failure mode |
|---|---|---|---|
| Window | `w` snapshots | `w = gap + 1`, independent of episode length | trace evicted |
| Anchor | `k` events/snapshot | reliability is **phase-sensitive**: the last anchor must land after the target's final relocation | periodic snapshots miss the event |
| Gist | `q` levels/axis | `q ≥ grid/2` (half-cell precision) | quantisation merges the answer cell |

Headline: reliability is 100% at the boundary and 0% one step below — a
one-step-wide cliff. A 32-event task with a small gap needs *less* memory than
a 16-event task with a large gap.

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
# full sweep (342 cells × 200 seeds; seconds on a laptop)
python scripts/run_sweep.py --seeds 200 --out data/sweep

# analysis + figures + report
python src/tracebudget/analysis.py --sweep data/sweep/sweep.json
python scripts/render_figures.py --sweep data/sweep/sweep.json
python scripts/render_paper.py
```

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
