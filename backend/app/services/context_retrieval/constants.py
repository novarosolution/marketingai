"""Tuning knobs for context retrieval — relevance thresholds and budgets."""

from __future__ import annotations

# Minimum hybrid relevance score (0–1) to include an item in the prompt
BRAIN_RELEVANCE_THRESHOLD = 0.38
MEMORY_RELEVANCE_THRESHOLD = 0.34

# Candidate pool before re-ranking (fetch wide, rank narrow)
BRAIN_CANDIDATE_MULTIPLIER = 6
MEMORY_CANDIDATE_MULTIPLIER = 4

# Hard caps on items passed to the model
MAX_BRAIN_ITEMS = 4
MAX_MEMORY_ITEMS = 5
MAX_ACTIVITY_ITEMS = 4

# Total assembled retrieval block (~1.5k tokens)
MAX_RETRIEVAL_CHARS = 5500
MAX_SNIPPET_CHARS = 520

# Improved document chunking defaults
CHUNK_TARGET_CHARS = 850
CHUNK_OVERLAP_CHARS = 120
MIN_CHUNK_CHARS = 48
