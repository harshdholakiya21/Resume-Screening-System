"""Tests for MIND Tech Ontology module and ontology-driven extraction."""

import pytest

from app.ai_engine.resume_intelligence import ResumeIntelligenceEngine
from app.ontology import OntologyService, get_ontology_cache
from app.ontology.normalizer import OntologyNormalizer


@pytest.fixture
def ontology_service():
    return OntologyService()


@pytest.fixture
def normalizer():
    return OntologyNormalizer(get_ontology_cache())


def test_cache_loaded():
    cache = get_ontology_cache()
    assert cache.is_loaded
    assert cache.skill_count > 1000
    assert cache.alias_count > cache.skill_count


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("reactjs", "React"),
        ("react.js", "React"),
        ("postgres sql", "PostgreSQL"),
        ("nodejs", "Node.js"),
    ],
)
def test_canonical_normalization(normalizer, raw, expected):
    resolved, reason = normalizer.normalize_token(raw)
    assert reason is None
    assert resolved is not None
    assert resolved.canonical_name == expected
    assert resolved.source == "direct"
    assert resolved.confidence >= 0.85


def test_fastapi_implies_python(ontology_service):
    cache = get_ontology_cache()
    record = cache.resolve_alias("FastAPI")
    assert record is not None
    assert "Python" in record.implied_skills


def test_inferencer_nextjs(ontology_service):
    direct, _, _ = ontology_service.normalizer.normalize_batch(["Next.js"])
    inferred, _ = ontology_service.inferencer.infer_implied(direct)
    implied_names = {m.canonical_name for m in inferred}
    assert "React" in implied_names or "JavaScript" in implied_names


def test_reject_noise_tokens(normalizer):
    for bad in ("2023", "summary", "harshraj", "ci", "the"):
        _, reason = normalizer.normalize_token(bad)
        assert reason is not None


def test_engine_ontology_intelligence():
    sample = """
John Doe
john@email.com

SKILLS
React, FastAPI, PostgreSQL, Docker

EXPERIENCE
Developer at Acme
Built APIs with FastAPI
"""
    result = ResumeIntelligenceEngine().extract(sample)
    assert result.extraction_meta.ontology_enabled
    flat = result.skills.flat_list()
    assert any(s in flat for s in ("React", "FastAPI", "PostgreSQL"))
    assert result.ontology_intelligence.get("canonical_skill_count", 0) >= 2
    assert "ontology_intelligence" in result.to_dict()
