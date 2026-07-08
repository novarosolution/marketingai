"""Atlas Vector Search index definition for Novaro Brain (prod setup)."""

from __future__ import annotations

# Create in MongoDB Atlas → Search Indexes on `brain_knowledge`:
BRAIN_VECTOR_INDEX = {
    "name": "brain_knowledge_vector",
    "type": "vectorSearch",
    "definition": {
        "fields": [
            {
                "type": "vector",
                "path": "embedding",
                "numDimensions": 768,  # Gemini text-embedding-004; local dev uses cosine fallback
                "similarity": "cosine",
            },
            {"type": "filter", "path": "teamId"},
            {"type": "filter", "path": "status"},
            {"type": "filter", "path": "quality"},
            {"type": "filter", "path": "kind"},
        ]
    },
}

ATLAS_INDEX_NAME = "brain_knowledge_vector"
