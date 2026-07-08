"""Smart context retrieval — re-rank, dedupe, budget-fit assembly."""

from app.services.context_retrieval.assembler import (
    AssembledContext,
    assemble_chat_context,
    assemble_legacy_style,
    merge_into_context_used,
)
from app.services.context_retrieval.rerank import hybrid_relevance, lexical_overlap

__all__ = [
    "AssembledContext",
    "assemble_chat_context",
    "assemble_legacy_style",
    "merge_into_context_used",
    "hybrid_relevance",
    "lexical_overlap",
]
