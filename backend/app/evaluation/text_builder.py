"""
Synthesize resume plain text from structured ground-truth profiles.

Benchmark runs feed this text into ResumeIntelligenceEngine so parser output
can be compared against CSV ground truth without PDF files.
"""

from __future__ import annotations

from typing import List

from app.evaluation.types import GroundTruthProfile


def build_resume_text(profile: GroundTruthProfile) -> str:
    """Build sectioned resume text mimicking typical upload format."""
    lines: List[str] = []

    if profile.full_name:
        lines.append(profile.full_name)
    if profile.email:
        lines.append(profile.email)

    if profile.skills:
        lines.append("")
        lines.append("TECHNICAL SKILLS")
        lines.append(", ".join(profile.skills[:80]))

    if profile.education:
        lines.append("")
        lines.append("EDUCATION")
        for edu in profile.education[:5]:
            parts = [edu.get("degree"), edu.get("institution")]
            lines.append(" — ".join(p for p in parts if p))

    if profile.experience:
        lines.append("")
        lines.append("EXPERIENCE")
        for exp in profile.experience[:8]:
            parts = [exp.get("role"), exp.get("company")]
            lines.append(" — ".join(p for p in parts if p))

    if profile.certifications:
        lines.append("")
        lines.append("CERTIFICATIONS")
        for cert in profile.certifications[:5]:
            lines.append(cert.get("title") or str(cert))

    if profile.achievements:
        lines.append("")
        lines.append("ACHIEVEMENTS")
        for ach in profile.achievements[:5]:
            lines.append(ach.get("title") or str(ach))

    if profile.projects:
        lines.append("")
        lines.append("PROJECTS")
        for proj in profile.projects[:5]:
            lines.append(proj.get("name") or str(proj))

    text = "\n".join(lines).strip()
    profile.resume_text = text
    return text
