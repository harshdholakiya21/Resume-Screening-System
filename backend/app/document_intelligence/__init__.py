"""
Document intelligence — structure-aware resume understanding.

Modules:
  layout_analyzer    — line features (future OCR / multi-column)
  section_classifier — header → region mapping + confidence
  header_detector    — identity/contact block isolation
  section_segmenter  — bounded sections without header leakage
  entity_owner       — single category per skill (dedupe)
  pipeline           — orchestration entry points

Extension points (Part 7):
  - OCR text layers → layout_analyzer bounding boxes
  - Multi-column → segment_document column-aware splits
  - Embeddings → semantic section boundary refinement
"""

from app.document_intelligence.pipeline import (
    analyze_document_structure,
    apply_ownership_to_skills,
)
from app.document_intelligence.types import DocumentStructure

__all__ = [
    "DocumentStructure",
    "analyze_document_structure",
    "apply_ownership_to_skills",
]
