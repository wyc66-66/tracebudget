"""Memory-augmented retrieval policy.

The policy replays an episode, feeding each observation into its memory system,
and answers the final query by looking up the target's best-known position.
Success is scored against the ground-truth answer with a positional tolerance
that accommodates gist quantisation error.

Because the policy is deterministic and memory-only, every failure is
attributable to the *budget*: the window was too short to span the gap, the
anchor missed the target's last visibility, or the gist quantisation merged
the answer cell into a neighbour.
"""
from __future__ import annotations

from .episode import Episode, EventKind
from .memory import MemoryBudget, MemorySystem


def answer_query(
    ep: Episode,
    budget: MemoryBudget,
    *,
    tolerance: int = 0,
) -> tuple[int, int] | None:
    """Replay the episode with the given memory budget; return the predicted
    position of the target (None if the memory system has no trace of it)."""
    from .episode import observations

    mem = MemorySystem(budget, size=ep.size)
    obs_seq = observations(ep)
    for obs in obs_seq:
        mem.update(obs)
    return mem.lookup(ep.target)


def solve(
    ep: Episode,
    budget: MemoryBudget,
    *,
    tolerance: int = 0,
) -> bool:
    """True if the policy retrieves the target within ``tolerance`` cells."""
    pred = answer_query(ep, budget, tolerance=tolerance)
    if pred is None:
        return False
    dx = abs(pred[0] - ep.answer[0])
    dy = abs(pred[1] - ep.answer[1])
    return max(dx, dy) <= tolerance


def trace_failure(
    ep: Episode,
    budget: MemoryBudget,
) -> str:
    """Diagnostic: explain *why* the budget failed on this episode."""
    from .episode import observations

    mem = MemorySystem(budget, size=ep.size)
    for obs in observations(ep):
        mem.update(obs)
    w = mem.window.lookup(ep.target)
    a = mem.anchors.lookup(ep.target)
    g = mem.gist.lookup(ep.target)
    parts = []
    if w is None:
        parts.append("window evicted")
    elif w != ep.answer:
        parts.append(f"window stale@{w}")
    if a is None:
        parts.append("anchor miss")
    elif a != ep.answer:
        parts.append(f"anchor stale@{a}")
    if g is None:
        parts.append("gist miss")
    elif g != ep.answer:
        parts.append(f"gist quantised@{g}")
    if not parts:
        parts.append("all components correct")
    return "; ".join(parts)
