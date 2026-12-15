"""
Skill extraction — delegates to Resume Intelligence categorized skills.

Maintained for screening/matcher modules that import SkillExtractor.
"""

from typing import List, Set

from app.ai_engine.resume_intelligence.engine import ResumeIntelligenceEngine
from app.utils.skill_categories import all_categorized_skills


class SkillExtractor:
    """Extract flat skill list via intelligence engine (word-boundary safe)."""

    def __init__(self, known_skills: Set[str] | None = None):
        self._known = known_skills
        self._engine = ResumeIntelligenceEngine()

    def extract(self, text: str, known_skills: Set[str] | None = None) -> List[str]:
        if not text or not text.strip():
            return []
        result = self._engine.extract(text)
        skills = result.skills.flat_list()
        if known_skills or self._known:
            pool = known_skills or self._known or all_categorized_skills()
            return sorted(set(skills) & pool, key=lambda s: (-len(s), s))
        return skills
