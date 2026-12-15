"""Recruiter-grade quality layer — thresholds, scoring, schema."""

from app.ai_engine.matching.scoring_engine import ScoringEngine
from app.ai_engine.matching.semantic_matcher import SemanticMatcher
from app.ai_engine.matching.types import CandidateProfile, JobRequirements
from app.quality.skill_dedup import dedupe_resolved_skills
from app.ontology.types import ResolvedSkill
from app.schemas.resume import ExtractedResumeDetailsSchema, OntologyIntelligenceSchema


def test_dedupe_prefers_direct_over_inferred():
    direct = ResolvedSkill("Python", "python", 0.95, "direct")
    inferred = ResolvedSkill("Python", "python", 0.8, "inferred", implied_from="Django")
    out = dedupe_resolved_skills([inferred, direct])
    assert len(out) == 1
    assert out[0].source == "direct"


def test_scoring_inferred_partial_credit():
    engine = ScoringEngine("software")
    job = JobRequirements(required_skills=["Python", "React", "AWS"])
    cand = CandidateProfile()
    overall, breakdown, _components = engine.score(
        job,
        cand,
        required_matched=["Python", "React"],
        required_missing=["AWS"],
        preferred_matched=[],
        inferred_matched=["Django"],
        domain_overlap=[],
        experience_score=80,
        education_score=75,
        certification_score=70,
        project_score=60,
        role_fit_score=55,
        required_matched_direct=["Python"],
        required_matched_inferred=["React"],
    )
    assert overall < 100
    assert breakdown["required_skills"] > 0


def test_semantic_match_confidence_explanations():
    matcher = SemanticMatcher(threshold=0.5, domain_profile="software")
    report = matcher.match(
        CandidateProfile(
            canonical_skills=["python", "react"],
            inferred_skills=["javascript"],
            all_skills=["python", "react", "javascript"],
        ),
        JobRequirements(required_skills=["Python"], preferred_skills=["React"]),
    )
    assert report.confidence_explanations
    assert "overall_score" in report.to_dict()


def test_api_schema_accepts_ontology_intelligence():
    payload = {
        "personal_info": {},
        "ontology_intelligence": {
            "canonical_skill_count": 5,
            "direct_matches": [
                {"canonical_name": "Python", "matched_alias": "python", "confidence": 0.95},
            ],
            "preprocessing": {"domain_primary": "software", "repaired_email": "a@b.com"},
        },
    }
    parsed = ExtractedResumeDetailsSchema.model_validate(payload)
    assert parsed.ontology_intelligence is not None
    assert parsed.ontology_intelligence.canonical_skill_count == 5
    OntologyIntelligenceSchema.model_validate(payload["ontology_intelligence"])
