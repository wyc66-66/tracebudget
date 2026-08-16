# TraceBudget: How Much Memory Does a Long-Horizon Task Actually Need?

*The reliability boundary of memory budgets in non-Markovian manipulation*

**Subject:** persistent-memory policies on long-horizon tasks where the
current observation does not contain the answer
**Method:** a three-part memory system — sliding *window*, periodic *anchors*,
lossy *gist* — swept across budget axes on deterministic tabletop episodes
**Main result:** three simple laws governing when reliability collapses

---

## Abstract

World action models that operate over long horizons need memory: the current
observation alone rarely tells you where the target object is. But how much
memory? MemoryWAM [1] — a persistent-memory world action model for robotic
manipulation — mixes a sliding window of recent frames, event-boundary anchor
frames, and compact gist tokens, and shows this hybrid design beats
full-history-caching baselines on long-horizon, memory-dependent tasks. Yet the
relationship between the *budget* allocated to each component and the
*reliability* of the policy has never been mapped.

We build a family of deterministic, non-Markovian tabletop tasks (the target
object is hidden or relocated mid-episode, so the query answer exists only in
the past) and sweep each memory component's budget against query success
across task horizons of 16–32 events. The result is three budget laws. Each is
precise enough to be a design rule, but none is an empirical fit: §4 derives
each one from the task construction, so the sweeps verify rather than merely
observe them.

1. **The window law.** A sliding window of recent observations needs at least
   `gap + 1` snapshots, where `gap` is the number of events between the
   target's last visibility and the query. Reliability is 100% at `w = gap+1`
   and near-zero one step below — and the requirement is *independent of
   episode length*.
2. **The anchor phase law.** Periodic anchor snapshots are reliable if and
   only if an anchor lands *after* the target's final relocation. Because the
   last anchor is a periodic function of the interval, reliability is
   non-monotonic in the interval: at a 32-event horizon, a 24-event anchor
   succeeds where a 16-event anchor fails (the phase alignment differs;
   at shorter horizons the same intervals can both fail, §4.2).
3. **The gist resolution law.** A global quantised summary answers correctly
   only while quantisation keeps the answer cell within floor(cell/2) of its
   true location — on an 8×8 grid that means at least 3 levels per axis
   (§4.4 cross-grid validation pins the boundary at `q = ceil(grid/3)`),
   independent of task length or gap.

## 1. Motivation

The target object is placed, then the robot looks away — occluders move in,
other objects are rearranged, and eventually the query arrives: *where is the
red cube?* A Markovian policy (observe-and-act) has no answer. A policy with
memory has one, but only if the memory budget was large enough to retain the
relevant trace through the intervening events.

This is the same trade-off at the heart of persistent-memory world action
models. MemoryWAM [1] retains long-horizon context with a hybrid design: a
sliding-window cache over recent frames for immediate closed-loop control,
event-boundary anchor frames that preserve task-onset context at full visual
tokens, and a compact set of learnable gist tokens per frame that compresses
long-range history — reducing the KV cache by an order of magnitude compared
with full-history attention. Each of these three components is a *budget*
decision: window length, anchor density, and the number of gist tokens all
trade against latency and memory, yet the paper's evaluation reports aggregate
task success for the fixed design. The question we answer is quantitative:
**for a given task, what is the smallest budget that keeps reliability above
90%, and what happens just below it?** Window frames are exact but short,
anchors stretch further but sample sparsely, gist tokens span everything but
compress — we map the exact failure point of each component as a function of
its budget.

## 2. Task design

Each episode is a deterministic script of `E` events on an 8×8 tabletop:
`place`, `move`, `hide`, `reveal`, and a final `query`. Four colour-named
objects exist; only the target's location matters at query time. The target
is placed at its answer position at event `E-1-gap`, then hidden. Between the
answer placement and the query there are exactly `gap` events of distractor
motion. The policy sees, after every event, only the *visible* objects.

The task is non-Markovian by construction: the final observation contains no
trace of the target, so a memoryless policy scores exactly 0% on every
episode. Every non-zero success is attributable to memory. Between the
target's final visible placement and the query there are exactly `gap` events
— one `hide`, followed by `gap − 1` distractor events — which is the span any
memory component must bridge.

## 3. The three memory components

| Component | Stores | Budget knob | Failure mode |
|---|---|---|---|
| Window | last `w` observation snapshots (exact) | `w` | trace evicted when `w < gap+1` |
| Anchor | full last-known snapshot every `k` events | `k` | last anchor predates the final relocation |
| Gist | every object's last-known position, quantised | `q` levels/axis | quantisation merges the answer cell |

The policy answers a query by consulting current observation → window → anchor
→ gist, most specific first. Success is exact-position (window/anchor) or
within one cell (gist, reflecting its coarse-grained purpose).

## 4. Results

### 4.1 The window law: `w = gap + 1`

![Window cliff](../figures/fig1_window_cliff.png)

For every one of the 9 (horizon, gap) configurations the minimal window for
90% success is exactly `gap + 1`:

| Horizon E | gap | minimal window w (90%) |
|---|---|---|
| 16 | 4 | 5 |
| 16 | 6 | 7 |
| 16 | 8 | 9 |
| 24 | 6 | 7 |
| 24 | 12 | 13 |
| 24 | 16 | 17 |
| 32 | 8 | 9 |
| 32 | 16 | 17 |
| 32 | 24 | 25 |

The window needs to retain the snapshot in which the target was *last seen*;
that snapshot is `gap` events before the query, and the hidden-event snapshot
occupies one more slot, giving `gap + 1` exactly. Crucially, the requirement
does not scale with episode length — only with the gap. Across the three
horizons (16, 24, 32 events), the same `gap` yields the same required window
(compare gap 8: w = 9 at both E = 16 and E = 32).

The cliff itself is one step wide: success is 100% at `gap+1` and 0% at `gap`.

### 4.2 The anchor phase law: periodic snapshots are phase-sensitive

![Anchor phase](../figures/fig2_anchor_phase.png)

*Measurement note: the anchor study uses a variant task — the target is
periodically relocated (`target_moves = 3`) before its final placement — because
phase sensitivity only appears when the target moves. So unlike the window and
gist laws, which share one task construction, the anchor law is measured on its
own construction; the qualitative claim (periodic snapshots are phase-dependent)
is what transfers, not the exact horizon numbers (§8).*

Anchors record the last-known state every `k` events. Query success is 100%
whenever the final anchor lands *after* the target's final relocation, and
near-zero otherwise. Since the final anchor index is `⌊(E-1)/k⌋·k`, this
condition is non-monotonic in `k`:

- Horizon 16, gap 4: `k = 8` fails (last anchor at 8 < final placement at 11)
  but `k = 12` succeeds (last anchor at 12 ≥ 11); `k = 16` fails again (only
  the first anchor at 0).
- Horizon 32, gap 8: `k = 16` fails (last anchor at 16 < 23) but `k = 24`
  succeeds (24 ≥ 23), and `k = 32` fails again (only the first anchor at 0).

The "failed" cells are not exactly zero (0.5–2.5% residual success): on a few
seeds the target happens to be relocated back to a cell an early anchor already
held, so a stale snapshot still answers the query. This residual never changes
the non-monotonic pattern.

Periodic anchoring therefore cannot guarantee reliability: the exact interval
that works depends on the *phase* between the event stream and the anchor
grid. This is a concrete argument for event-driven anchoring (snapshot at
semantic boundaries) over fixed-period anchoring.

### 4.3 The gist resolution law: `q ≥ ceil(grid/3)`

![Gist resolution](../figures/fig3_gist_resolution.png)

The gist summary quantises every object's last-known position to `q` levels
per axis. With one-cell tolerance, success degrades steeply with coarsening:
at `q = 1` (8-cell cells) reliability is only 11–17%, at `q = 2` (4-cell
cells) it recovers to 56–65%, and at `q = 3` (2.7-cell cells) it reaches
100% (confirmed in the cross-grid sweep, §4.4). With 200 seeds per cell, the
95% Wilson interval at `q = 2` is ≈ [0.49, 0.71], so the partial-reliability
plateau is robust rather than a sampling fluke. The cliff sits at `q = 3` for
*every* (horizon, gap) configuration on the 8×8 grid: resolution is a property
of the world grid, not of the task. A compact summary is cheap, but it can
only ever be as reliable as its coarsest cell — and unlike the window law,
the gist cliff is a *soft* step, with a measurable partial-reliability plateau
at `q = 2` rather than an all-or-nothing drop.

Why `ceil(grid/3)` rather than the half-cell bound one might expect? The
quantiser maps each coordinate to the *centre* of its cell, and that centre
index is floored, so the worst-case reconstruction error is `floor(cell/2)`
in world units — not `cell/2`. One-cell tolerance therefore requires
`floor(cell/2) ≤ 1`, i.e. `cell ≤ 3`, i.e. `q ≥ ceil(grid/3)`. The cross-grid
sweep (§4.4) is exactly this prediction tested at two other grid sizes.

### 4.4 Cross-grid validation: the laws are properties of the task, not of the 8×8 grid

The three laws were derived and measured on an 8×8 grid. To separate "laws of
long-horizon memory" from "artefacts of one grid size", the full window and
gist studies were re-run on 4×4 and 12×12 grids (200 seeds/cell, 18 window
configs and 24 gist configs per grid; data in `data/sweep/grid_sweep.json`,
claims re-derived by `scripts/grid_facts.py`). The anchor law is phase
sensitivity of periodic snapshots against the *event stream* — it does not
reference grid coordinates, so it is not re-measured here.

| Grid | Window law: minimal w (all 6 configs) | Gist law: minimal q (all 6 configs) | Prediction `ceil(grid/3)` |
|---|---|---|---|
| 4×4 | `gap + 1` in **6/6** | 2 | 2 ✓ |
| 8×8 | `gap + 1` in **6/6** | 3 | 3 ✓ |
| 12×12 | `gap + 1` in **6/6** | 4 | 4 ✓ |

The window law survives unchanged: at every grid size, the minimal window for
90% success is exactly `gap + 1` across all six (horizon, gap) configs (18/18
cells), and the cliff remains one step wide — 0% at `w = gap`, 100% at
`w = gap + 1`. This is the strongest form of the law: it is independent of
both episode length *and* world discretisation. The gist law's *quantitative*
threshold moves with the grid exactly as the `ceil(grid/3)` cell-size rule
predicts (2 → 3 → 4 as the grid grows 4 → 8 → 12), while its *qualitative*
form — resolution is a property of the world grid, not the task — is
unchanged. The laws are thus verified, not merely observed, and their scope
is no longer tied to a single grid.

## 5. Discussion

The three laws compose into a practical budget rule for long-horizon
persistent-memory policies:

1. **Size the window by the gap, not the horizon.** If tasks require recalling
   at most `g` events back, `w = g + 1` is both sufficient and necessary.
   Anything longer is wasted memory; anything shorter is a guaranteed cliff.
2. **Prefer event-driven anchors to fixed-period anchors.** Fixed periods are
   reliable or broken depending on phase alignment with the event stream — a
   property that cannot be tuned offline. Snapshotting at semantic boundaries
   (object appearance, relocation, occlusion) removes the phase sensitivity.
3. **Keep gist cell width at or below 3 world cells.** Below that, the summary
   merges the answer cell with its neighbours and reliability collapses
   regardless of how much history the gist covers. Quantisation to cell
   centres makes the effective error `floor(cell/2)`, so one-cell tolerance
   needs `q ≥ ceil(grid/3)` — verified at grid sizes 4, 8 and 12 (§4.4).

These are the budget levers a MemoryWAM-style design exposes [1], and — at
least on the deterministic grid tasks studied here — each has a sharp,
measurable failure point.

### 5.1 Future work

Whether the cliff *positions* survive contact with a real environment is the
question this study cannot answer and deliberately sets up. Three directions
follow directly.

First, **add perception and control noise to the loop.** The deterministic
tasks give perfect observations; a real manipulation stack does not. Noise
blurs the boundary between `gap + 1` and `gap`, so the window law should soften
into a band rather than a step — the sharp question is whether the *centre* of
that band still tracks the gap. Second, **replace the hand-written retrieval
with a learned memory.** MemoryWAM's gist tokens are trainable; ours are a
fixed quantisation. A learned compressor can spend budget where the task needs
it, which means the gist cliff may move — measuring whether it moves, and how
far, is the experiment that separates a property of the task from a property of
the memory implementation. Third, **test event-driven anchoring empirically.**
§4.2's argument that event-driven snapshots remove phase sensitivity is
analytic; building the semantic-boundary detector and re-running the anchor
sweep would confirm it where it matters — in a policy that has to work without
the benefit of a scripted event stream.

These are the experiments that turn "the laws hold on grid tasks" into "the
laws are what a persistent-memory policy designer should budget against", and
they are the natural next step of this line.

## 6. Related Work

**Persistent-memory world action models.** MemoryWAM [1] is the direct
antecedent: it introduces the hybrid window / anchor / gist memory design we
isolate, and demonstrates on long-horizon manipulation tasks (RMBench and the
real world) that a WAM with persistent memory beats both bounded-window WAMs
and full-history-caching VLA baselines while cutting inference latency and GPU
memory. Its evaluation fixes the memory configuration; the *budget-reliability
boundary* of each component is the open question we map.

**Memory and context in LLM/VLA agents.** Separate literatures measure how much
context a language agent needs. StreamingLLM [2] and related work study
attention-window decay; RETRO [3] and RAG systems retrieve relevant memory
instead of retaining it; in robotic manipulation, RT-2 [4] and Octo [5] train
on fixed history windows and thus fail on tasks where the answer is not in the
current context. Our results quantify the mechanism behind these observations:
there is a critical context length below which reliability collapses, and it is
a property of the *task* (the gap), not the *model*.

**Benchmarks for memory-dependent manipulation.** Most manipulation
benchmarks [6] are Markovian by design. The few that stress memory [7] measure
aggregate success; we contribute the per-component budget sweep with an
exact-position success criterion, which turns "needs memory" into "needs a
window of exactly `gap + 1`, an anchor after the final relocation, and gist
resolution above half a cell."

## 7. Limitations

- **Deterministic grid tasks only.** The three laws are measured on synthetic,
  deterministic tabletop episodes with perfect observations. Real manipulation
  adds perception noise, controller error and stochastic transitions; we
  expect the *shape* of the budget-reliability relationship (a sharp window
  cliff, a phase-sensitive anchor, a soft gist step) to persist, but the exact
  constants (`gap + 1`, `q ≥ ceil(grid/3)`) may not.
- **Hand-crafted, non-learned memory and policy.** The retrieval policy is an
  exact lookup, and the three components are hand-implemented. A learned
  memory (e.g. MemoryWAM's trainable gist tokens) can partially compensate for
  budget pressure in ways our analytic system cannot, so the cliffs here are
  an *upper bound* on the reliability cost of cutting a budget.
- **Different success criteria across laws.** Window and anchor use
  exact-position success; gist uses one-cell tolerance. The three curves are
  therefore not directly comparable in absolute terms; the *qualitative* claim
  — each component has its own budget cliff — is the point.
- **Task family is narrow.** All episodes share one structure (one target,
  distractors that move/hide), and the laws are verified at grid sizes 4, 8
  and 12 but within that single task family. We do not claim the laws transfer
  to other task families without re-measurement; the contribution is the
  measurement method and the finding that cliffs *exist* at predictable
  budgets.

## 8. Reproducibility

- **Task generator:** deterministic, seeded (200 seeds per cell); 8×8 grid
  (cross-grid validation additionally runs 4×4 and 12×12), 4 objects, events
  `place/move/hide/reveal/query`. The window and gist studies use a single
  target placement; the anchor study additionally inserts `target_moves = 3`
  periodic target relocations before the final placement, because the phase
  sensitivity of anchors only appears when the target's position changes
  during the episode (the paper text notes when this matters).
- **Horizons:** 16, 24, 32 events; gaps 4–24
- **Sweeps:** window `w ∈ [0, max_gap + 4]` (per horizon, single-component),
  anchor interval `k ∈ {1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48}`,
  gist levels `q ∈ {1, 2, 4, 8, 16, 32}` (cross-grid sweep adds `q = 3`)
- **Data:** `data/sweep/sweep.json` (342 records, 8×8),
  `data/sweep/grid_sweep.json` (648 records, 4×4/8×8/12×12),
  `data/sweep/summary.json`
- **Cost:** pure-Python; both sweeps run in seconds on a laptop
  (`scripts/run_grid_sweep.py` re-derives the cross-grid claims)

## References

1. Yang S., Mu J., Wei T., Lu C., Li X., Xu L., Xue Z., Yuan Z., Lin D., Pang J.,
   Xu H. MemoryWAM: Efficient World Action Modeling with Persistent Memory.
   *arXiv:2606.20562*, 2026.
2. Xiao G., Tian Y., Chen B., Han S., Lewis M. Efficient Streaming Language
   Models with Attention Sinks. *ICLR 2024*.
3. Borgeaud S., Mensch A., Hoffmann J., et al. Improving Language Models by
   Retrieving from Trillions of Tokens. *ICML 2022*.
4. Brohan A., Brown N., Carbajal J., et al. RT-2: Vision-Language-Action Models
   Transfer Web Knowledge to Robotic Control. *CoRL 2023*.
5. Octo Model Team. Octo: An Open-Source Generalist Robot Policy.
   *RSS 2024*.
6. Liu B., Zhu Y., Gao C., et al. LIBERO: Benchmarking Knowledge Transfer for
   Lifelong Robot Learning. *NeurIPS 2022*.
7. Stone A., Xiao T., Lu Y., et al. Open-World Object Manipulation Using
   Pre-Trained Vision-Language Models. *CoRL 2023*.
