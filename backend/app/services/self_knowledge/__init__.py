"""Novaro AI self-knowledge — capabilities registry and introspection."""

from app.services.self_knowledge.answers import build_self_knowledge_answer, is_self_knowledge_query
from app.services.self_knowledge.registry import build_capabilities_registry

__all__ = [
    "build_capabilities_registry",
    "build_self_knowledge_answer",
    "is_self_knowledge_query",
]
