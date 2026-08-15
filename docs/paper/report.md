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
memory? MemoryWAM-style architectures mix a sliding window, event-boundary
anchor frames, and compact gist tokens — yet the relationship between the
*budget* allocated to each component and the *reliability* of the policy has
never been mapped.

We build a family of deterministic, non-Markovian tabletop tasks (the target
object is hidden or relocated mid-episode, so the query answer exists only in
the past) and sweep each memory component's budget against query success
across task horizons of 16–32 events. Three laws emerge, each precise enough
to be a design rule:

1. **The window law.** A sliding window of recent observations needs at least
   `gap + 1` snapshots, where `gap` is the number of events between the
   target's last visibility and the query. Reliability is 100% at `w = gap+1`
   and near-zero one step below — and the requirement is *independent of
   episode length*.
2. **The anchor phase law.** Periodic anchor snapshots are reliable if and
   only if an anchor lands *after* the target's final relocation. Because the
   last anchor is a periodic function of the interval, reliability is
   non-monotonic in the interval: a 24-event anchor can succeed where a
   16-event anchor fails.
3. **The gist resolution law.** A global quantised summary answers correctly
   only while quantisation keeps the answer cell within half a cell of its
   true location — on an 8×8 grid that means at least 4 levels per axis,
   independent of task length or gap.

## 1. Motivation

The target object is placed, then the robot looks away — occluders move in,
other objects are rearranged, and eventually the query arrives: *where is the
red cube?* A Markovian policy (observe-and-act) has no answer. A policy with
memory has one, but only if the memory budget was large enough to retain the
relevant trace through the intervening events.

This is the same trade-off at the heart of persistent-memory world action
models: window frames are exact but short, anchors stretch further but sample
sparsely, gist tokens span everything but compress. The question we answer is
quantitative: **for a given task, what is the smallest budget that keeps
reliability above 90%, and what happens just below it?**

## 2. Task design

Each episode is a deterministic script of `E` events on an 8×8 tabletop:
`place`, `move`, `hide`, `reveal`, and a final `query`. Four colour-named
objects exist; only the target's location matters at query time. The target
is placed at its answer position at event `E-1-gap`, then hidden. Between the
answer placement and the query there are exactly `gap` events of distractor
motion. The policy sees, after every event, only the *visible* objects.

The task is non-Markovian by construction: the final observation contains no
trace of the target, so a memoryless policy scores exactly 0% on every
episode. Every non-zero success is attributable to memory.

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
does not scale with episode length — only with the gap. A 32-event task with a
small gap needs a smaller window than a 16-event task with a large gap.

The cliff itself is one step wide: success is 100% at `gap+1` and 0% at `gap`.

### 4.2 The anchor phase law: periodic snapshots are phase-sensitive

![Anchor phase](../figures/fig2_anchor_phase.png)

Anchors record the last-known state every `k` events. Query success is 100%
whenever the final anchor lands *after* the target's final relocation, and
near-zero otherwise. Since the final anchor index is `⌊(E-1)/k⌋·k`, this
condition is non-monotonic in `k`:

- Horizon 16, gap 8: `k = 8` fails (last anchor at 8 < answer placement at 7
  … boundary) but `k = 12` succeeds (last anchor at 12 ≥ 7).
- Horizon 32, gap 8: `k = 16` fails (last anchor at 16 < 23) but `k = 24`
  succeeds (24 ≥ 23), and `k = 32` fails again (only the first anchor at 0).

Periodic anchoring therefore cannot guarantee reliability: the exact interval
that works depends on the *phase* between the event stream and the anchor
grid. This is a concrete argument for event-driven anchoring (snapshot at
semantic boundaries) over fixed-period anchoring.

### 4.3 The gist resolution law: `q ≥ grid/2`

![Gist resolution](../figures/fig3_gist_resolution.png)

The gist summary quantises every object's last-known position to `q` levels
per axis. With one-cell tolerance, success is near-zero for `q ≤ 2` (cells of
4 world units, error up to 2) and 100% at `q ≥ 4` (cells of 2, error ≤ 1).
The cliff sits at `q = 4` for *every* (horizon, gap) configuration: resolution
is a property of the world grid, not of the task. A compact summary is cheap,
but it can only ever be as reliable as its coarsest cell.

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
3. **Keep gist resolution above half a world cell.** Below that, the summary
   merges the answer cell with its neighbours and reliability collapses
   regardless of how much history the gist covers.

These are exactly the design levers exposed by MemoryWAM-style memory
architectures — and, as we show, each has a sharp, measurable failure point.

## 6. Reproducibility

- **Task generator:** deterministic, seeded (200 seeds per cell); 8×8 grid,
  4 objects, events `place/move/hide/reveal/query`
- **Horizons:** 16, 24, 32 events; gaps 4–24
- **Sweeps:** window `w ∈ [0, gap+4]` (single-component), anchor
  `k ∈ [1, 48]`, gist `q ∈ [1, 32]`
- **Data:** `data/sweep/sweep.json` (342 records), `data/sweep/summary.json`
- **Cost:** pure-Python; the full sweep runs in seconds on a laptop
