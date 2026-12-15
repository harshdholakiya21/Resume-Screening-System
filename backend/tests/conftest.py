"""Shared pytest fixtures — warm MIND ontology cache for intelligence tests."""

import pytest

from app.ontology import init_ontology, is_ontology_ready


@pytest.fixture(scope="session", autouse=True)
def load_mind_ontology():
    """Load ontology once per test session (mirrors app lifespan)."""
    if not is_ontology_ready():
        init_ontology()
    yield
