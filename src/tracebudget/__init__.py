"""tracebudget: how memory budgets decide reliability on long-horizon
non-Markovian tasks.

We build a family of tabletop tasks whose solutions require remembering
information that the *current* observation no longer contains (the target is
hidden, moved, or occluded mid-episode). A policy paired with a three-part
memory system — a sliding *window*, periodic *anchors*, and a quantised
*gist* summary — is swept across memory-budget axes. The core deliverable is
the boundary curve: how much memory does each task actually need, and where
does reliability collapse when the budget falls short?

This is a direct analogue of the memory-vs-efficiency trade-off in
MemoryWAM-style world action models, where window frames, event-boundary
anchors, and compact gist tokens trade capacity against latency and memory.
"""
