from typing import Dict, List, Tuple


class SkillMatcher:
    """Match candidate skills against job requirements with scoring."""

    def __init__(self, threshold: float = 0.75):
        self.threshold = threshold

    def match(
        self,
        candidate_skills: List[str],
        required_skills: List[str],
        preferred_skills: List[str] | None = None,
    ) -> Tuple[float, List[str], List[str], Dict[str, float]]:
        candidate_set = {s.lower().strip() for s in candidate_skills}
        required = [s.lower().strip() for s in required_skills]
        preferred = [s.lower().strip() for s in (preferred_skills or [])]

        matched = [s for s in required if s in candidate_set]
        missing = [s for s in required if s not in candidate_set]
        preferred_matched = [s for s in preferred if s in candidate_set]

        required_score = (len(matched) / len(required) * 100) if required else 0.0
        preferred_bonus = (len(preferred_matched) / len(preferred) * 10) if preferred else 0.0
        total_score = min(100.0, required_score + preferred_bonus)

        breakdown = {
            "required_coverage": round(required_score, 2),
            "preferred_coverage": round(
                (len(preferred_matched) / len(preferred) * 100) if preferred else 0.0, 2
            ),
            "overall": round(total_score, 2),
        }

        return total_score, matched, missing, breakdown

    def passes_threshold(self, score: float) -> bool:
        return score >= (self.threshold * 100)
