"""AI engine package — lazy exports to avoid import cycles with ontology startup."""

from __future__ import annotations

from typing import TYPE_CHECKING

__all__ = [
    "SkillExtractor",
    "SkillMatcher",
    "ScreeningSummarizer",
    "SemanticMatcher",
]

if TYPE_CHECKING:
    from app.ai_engine.matcher import SkillMatcher
    from app.ai_engine.matching.semantic_matcher import SemanticMatcher
    from app.ai_engine.skill_extractor import SkillExtractor
    from app.ai_engine.summarizer import ScreeningSummarizer


def __getattr__(name: str):
    if name == "SkillExtractor":
        from app.ai_engine.skill_extractor import SkillExtractor

        return SkillExtractor
    if name == "SkillMatcher":
        from app.ai_engine.matcher import SkillMatcher

        return SkillMatcher
    if name == "ScreeningSummarizer":
        from app.ai_engine.summarizer import ScreeningSummarizer

        return ScreeningSummarizer
    if name == "SemanticMatcher":
        from app.ai_engine.matching.semantic_matcher import SemanticMatcher

        return SemanticMatcher
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
