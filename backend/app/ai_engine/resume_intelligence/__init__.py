"""
Resume Intelligence Engine — structured NLP extraction pipeline.

Public API:
  ResumeIntelligenceEngine.extract(text) → ResumeIntelligenceResult

Lazy exports avoid circular imports with the ontology module at startup.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

__all__ = ["ResumeIntelligenceEngine", "ResumeIntelligenceResult"]

if TYPE_CHECKING:
    from app.ai_engine.resume_intelligence.engine import ResumeIntelligenceEngine
    from app.ai_engine.resume_intelligence.models import ResumeIntelligenceResult


def __getattr__(name: str):
    if name == "ResumeIntelligenceEngine":
        from app.ai_engine.resume_intelligence.engine import ResumeIntelligenceEngine

        return ResumeIntelligenceEngine
    if name == "ResumeIntelligenceResult":
        from app.ai_engine.resume_intelligence.models import ResumeIntelligenceResult

        return ResumeIntelligenceResult
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
