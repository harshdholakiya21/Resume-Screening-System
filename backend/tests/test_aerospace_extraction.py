"""Aerospace-style resume extraction (Drashti-style content)."""

from app.ai_engine.resume_intelligence import ResumeIntelligenceEngine
from app.utils.text_cleaner import clean_resume_text, fix_pdf_spacing

AEROSPACE_SAMPLE = """
DRASHTI CHAUDHARI
(+91)7862865315 | drashti10125@gmail.com | LinkedIn | GitHub | Portfolio
Vadodara,Gujarat,India
PROFESSIONALSUMMARY
AeronauticalEngineeringundergraduatewithhands-onexperienceinaircraftstructuralanalysis,finite
element modeling, and aerodynamic design. Skilled in ANSYS, NASTRAN, PATRAN, and CATIA V5.
EDUCATION
Bachelor of Technology in Aeronautical Engineering
Parul University
2022 - 2025
TECHNICALSKILLS
ANSYS, NASTRAN, PATRAN, CATIA V5, MATLAB, SolidWorks, CFD, FEA
INTERNSHIP
Structural Analysis Intern
ABC Aerospace
Jan 2024 - Jun 2024
"""


def test_pdf_spacing_fix():
    fixed = fix_pdf_spacing("PROFESSIONALSUMMARY")
    assert "PROFESSIONAL SUMMARY" in fixed
    fixed2 = fix_pdf_spacing("AeronauticalEngineeringundergraduate")
    assert "Aeronautical Engineering" in fixed2 or "Aeronautical" in fixed2


def test_aerospace_skills_extracted():
    text = clean_resume_text(AEROSPACE_SAMPLE)
    result = ResumeIntelligenceEngine().extract(text)
    flat_lower = [s.lower() for s in result.skills.flat_list()]
    assert (
        any("ansys" in s for s in flat_lower)
        or any("nastran" in s for s in flat_lower)
        or any("catia" in s for s in flat_lower)
    )
    assert len(result.education) >= 1
    assert result.personal_info.full_name
    assert "Aerospace" in result.domains or any("ansys" in s for s in flat_lower)
