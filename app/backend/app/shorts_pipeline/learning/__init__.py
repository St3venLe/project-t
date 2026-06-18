"""Cross-video learning: a persistent knowledge store that compounds over time.

The pipeline keeps nothing between jobs except ``jobs.db``. This package adds a
small JSON knowledge base (per-series + global) that is *recalled* before
profiling a new video and *accumulated* after each job, plus a supervised
feedback path (manual labels + real engagement) that nudges clip selection.

Everything degrades gracefully: a missing or unreadable store behaves like a
clean first run and never crashes the pipeline.
"""
