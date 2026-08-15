"""Three-part persistent memory with independently controllable budgets.

Mirrors the memory architecture of MemoryWAM-style world action models:

- **Window memory** keeps the last ``w`` observation snapshots verbatim. It is
  exact but short: information older than ``w`` events is simply evicted.
- **Anchor memory** stores a full snapshot every ``k`` events (event-boundary
  anchors). It stretches further than the window at the cost of periodicity —
  information that falls between anchors is lost.
- **Gist memory** keeps a global summary of every object's *last known*
  position, quantised to ``q`` levels per axis. It spans the whole episode but
  pays a fixed quantisation error, so nearby objects become ambiguous when the
  grid is coarse.

A budget is a triple ``(w, k, q)`` where ``0`` disables that component. The
policy composes them in order of specificity: window (exact, recent) → anchor
(exact, periodic) → gist (lossy, global).
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class MemoryBudget:
    window: int = 6      # number of recent snapshots kept verbatim
    anchor: int = 0      # snapshot every k events (0 = disabled)
    gist: int = 0        # quantisation levels per axis (0 = disabled)


@dataclass
class WindowMemory:
    budget: int
    snapshots: list[dict[str, tuple[int, int]]] = field(default_factory=list)

    def update(self, visible: dict[str, tuple[int, int]]) -> None:
        if self.budget <= 0:
            return
        self.snapshots.append(dict(visible))
        if len(self.snapshots) > self.budget:
            self.snapshots = self.snapshots[-self.budget:]

    def lookup(self, obj: str) -> tuple[int, int] | None:
        for snap in reversed(self.snapshots):
            if obj in snap:
                return snap[obj]
        return None

    def __len__(self) -> int:
        return len(self.snapshots)


@dataclass
class AnchorMemory:
    budget: int          # snapshot interval (events); 0 = disabled
    interval: int = 0
    anchors: list[dict[str, tuple[int, int]]] = field(default_factory=list)
    last_known: dict[str, tuple[int, int]] = field(default_factory=dict)

    def update(self, visible: dict[str, tuple[int, int]], step: int) -> None:
        if self.budget <= 0:
            return
        # track each object's last known position (hidden objects keep the
        # last place they were seen — this is what an event-boundary anchor
        # frame carries in MemoryWAM-style models)
        for obj, pos in visible.items():
            self.last_known[obj] = pos
        if step % self.budget == 0:
            self.anchors.append(dict(self.last_known))
            self.interval = self.budget

    def lookup(self, obj: str) -> tuple[int, int] | None:
        for snap in reversed(self.anchors):
            if obj in snap:
                return snap[obj]
        return None


@dataclass
class GistMemory:
    budget: int              # quantisation levels per axis; 0 = disabled
    levels: int = 0
    last_known: dict[str, tuple[int, int]] = field(default_factory=dict)
    size: int = 8

    def update(self, visible: dict[str, tuple[int, int]], size: int) -> None:
        self.size = size
        if self.budget <= 0:
            return
        for obj, pos in visible.items():
            self.last_known[obj] = pos

    def lookup(self, obj: str) -> tuple[int, int] | None:
        if self.budget <= 0 or obj not in self.last_known:
            return None
        x, y = self.last_known[obj]
        q = max(1, self.budget)
        # quantise to the centre of the grid cell, then convert back to world
        cell = (x * q // self.size, y * q // self.size)
        cx = min(self.size - 1, int((cell[0] + 0.5) * self.size / q))
        cy = min(self.size - 1, int((cell[1] + 0.5) * self.size / q))
        return (cx, cy)


class MemorySystem:
    """Combined persistent memory with an explicit budget."""

    def __init__(self, budget: MemoryBudget, size: int = 8):
        self.budget = budget
        self.size = size
        self.window = WindowMemory(budget.window)
        self.anchors = AnchorMemory(budget.anchor)
        self.gist = GistMemory(budget.gist, size=size)
        self.step = 0

    def update(self, visible: dict[str, tuple[int, int]]) -> None:
        self.window.update(visible)
        self.anchors.update(visible, self.step)
        self.gist.update(visible, self.size)
        self.step += 1

    def lookup(self, obj: str) -> tuple[int, int] | None:
        """Return the best-known position of ``obj``, most specific first."""
        return (
            self.window.lookup(obj)
            or self.anchors.lookup(obj)
            or self.gist.lookup(obj)
        )

    @property
    def capacity(self) -> dict[str, int]:
        """Rough stored-entity counts per component, for the budget report."""
        return {
            "window_snapshots": len(self.window.snapshots),
            "anchor_snapshots": len(self.anchors.anchors),
            "gist_entries": len(self.gist.last_known),
        }
