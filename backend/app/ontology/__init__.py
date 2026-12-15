"""
MIND Tech Ontology — canonical skill intelligence for Resume AI.

Modules:
  loader    — JSON ingestion & validation
  cache     — in-memory alias / canonical indexes
  normalizer — alias → canonical mapping + noise rejection
  inferencer — implied skills & domain categorization
  service   — startup init & extraction orchestration
"""

from app.ontology.service import (
    OntologyService,
    get_ontology_cache,
    init_ontology,
    is_ontology_ready,
)

__all__ = [
    "OntologyService",
    "get_ontology_cache",
    "init_ontology",
    "is_ontology_ready",
]
