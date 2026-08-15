"""Deterministic non-Markovian tabletop task episodes.

The environment is a small 2D grid with colour-named objects. Each episode is
a scripted sequence of events (place / move / hide / reveal / query). The
defining property is *non-Markovianity*: the target object's answer location
is visible at some early event and then hidden or moved away, so the final
observation alone does not contain the answer. A policy can only solve the
query if its memory system still holds the relevant trace.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from enum import Enum


class EventKind(str, Enum):
    PLACE = "place"
    MOVE = "move"
    HIDE = "hide"
    REVEAL = "reveal"
    QUERY = "query"


@dataclass
class Event:
    kind: EventKind
    obj: str | None
    pos: tuple[int, int] | None = None


@dataclass
class Episode:
    objects: list[str]
    size: int
    events: list[Event] = field(default_factory=list)
    target: str = ""
    answer: tuple[int, int] = (0, 0)
    # event index of the last time the target was visible before the query
    target_last_seen: int = -1
    gap: int = 0          # events between last visibility and the query
    meta: dict = field(default_factory=dict)

    @property
    def n_events(self) -> int:
        return len(self.events)


def _free_positions(occupied: set[tuple[int, int]], size: int,
                    rng: random.Random) -> tuple[int, int]:
    while True:
        p = (rng.randrange(size), rng.randrange(size))
        if p not in occupied:
            return p


def make_episode(
    *,
    seed: int,
    objects: tuple[str, ...] = ("red", "blue", "green", "yellow"),
    size: int = 8,
    total_events: int = 24,
    gap: int | None = None,
    hide_target: bool = True,
    target: str | None = None,
    distract: bool = True,
    target_moves: int = 0,
) -> Episode:
    """Generate one deterministic non-Markovian episode.

    The episode is ``total_events`` long. The target's *final* visible
    placement happens at event index ``total_events - 1 - gap``; the query is
    the final event. So ``gap`` is exactly the number of events between the
    last time the target was visible and the query — the number of time-steps
    the memory system must bridge.

    ``target_moves`` > 0 inserts that many extra target relocations during the
    leading segment, so the target's last-known position keeps changing until
    it is finally hidden. This stresses periodic memories: an anchor snapshot
    taken before the final relocation carries a stale position.
    """
    rng = random.Random(seed)
    target = target or objects[0]
    if gap is None:
        gap = rng.randrange(max(2, total_events // 3), max(2, 2 * total_events // 3))
    gap = max(1, int(gap))
    # index of the target's final visible event; must leave room for the query
    # and at least one trailing event (the hide).
    last_visible = total_events - 1 - gap
    assert last_visible >= len(objects) + target_moves, (
        f"gap={gap} too large for total_events={total_events} "
        f"(needs last_visible >= {len(objects) + target_moves})"
    )

    occupied: set[tuple[int, int]] = set()
    state: dict[str, tuple[int, int]] = {}
    hidden: set[str] = set()
    events: list[Event] = []

    distractor_objs = [o for o in objects if o != target]

    def add_distractor() -> None:
        obj = rng.choice(distractor_objs)
        roll = rng.random()
        if obj in hidden:
            pos = _free_positions(occupied, size, rng)
            occupied.add(pos)
            state[obj] = pos
            hidden.discard(obj)
            events.append(Event(EventKind.REVEAL, obj, pos))
        elif roll < 0.6:
            occupied.discard(state[obj])
            pos = _free_positions(occupied, size, rng)
            occupied.add(pos)
            state[obj] = pos
            events.append(Event(EventKind.MOVE, obj, pos))
        else:
            hidden.add(obj)
            events.append(Event(EventKind.HIDE, obj))

    def move_target() -> None:
        nonlocal state, occupied
        occupied.discard(state[target])
        pos = _free_positions(occupied, size, rng)
        occupied.add(pos)
        state[target] = pos
        events.append(Event(EventKind.MOVE, target, pos))

    # 1. initial placement of every object (indices 0..n-1)
    for obj in objects:
        pos = _free_positions(occupied, size, rng)
        occupied.add(pos)
        state[obj] = pos
        events.append(Event(EventKind.PLACE, obj, pos))

    # 2. leading distractors and periodic target relocations
    moves_left = target_moves
    while len(events) < last_visible:
        if moves_left > 0 and rng.random() < 0.35:
            move_target()
            moves_left -= 1
        elif distract:
            add_distractor()
        else:
            move_target()
            moves_left = max(0, moves_left - 1)
    while moves_left > 0 and len(events) < last_visible:
        move_target()
        moves_left -= 1

    # 3. place the target at its final answer position (this is last_visible)
    occupied.discard(state[target])
    ans = _free_positions(occupied, size, rng)
    occupied.add(ans)
    state[target] = ans
    events.append(Event(EventKind.PLACE, target, ans))
    target_last_seen = len(events) - 1

    # 4. hide the target (optional) then fill to the query with distractors
    if hide_target:
        hidden.add(target)
        events.append(Event(EventKind.HIDE, target))

    if distract:
        while len(events) < total_events - 1:
            add_distractor()

    events = events[: total_events - 1]

    events.append(Event(EventKind.QUERY, target, ans))
    gap_actual = len(events) - 1 - target_last_seen

    return Episode(
        objects=list(objects),
        size=size,
        events=events,
        target=target,
        answer=ans,
        target_last_seen=target_last_seen,
        gap=gap_actual,
        meta={"seed": seed, "total_events": len(events), "hide_target": hide_target,
              "target_moves": target_moves},
    )


def observations(ep: Episode) -> list[dict[str, tuple[int, int]]]:
    """Replay the episode, returning the visible-object map after each event."""
    obs: list[dict[str, tuple[int, int]]] = []
    state: dict[str, tuple[int, int]] = {}
    hidden: set[str] = set()
    for ev in ep.events:
        if ev.kind == EventKind.PLACE or ev.kind == EventKind.MOVE:
            if ev.obj and ev.pos:
                state[ev.obj] = ev.pos
                hidden.discard(ev.obj)
        elif ev.kind == EventKind.REVEAL:
            if ev.obj and ev.pos:
                state[ev.obj] = ev.pos
                hidden.discard(ev.obj)
        elif ev.kind == EventKind.HIDE:
            if ev.obj:
                hidden.add(ev.obj)
        obs.append({o: p for o, p in state.items() if o not in hidden})
    return obs
