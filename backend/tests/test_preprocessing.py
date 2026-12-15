"""Document preprocessing pipeline tests."""

from app.utils.entity_cleanup import (
    detect_resume_domain,
    normalize_engineering_term,
    repair_email,
    repair_semantic_tokens,
)
from app.utils.pdf_normalizer import fix_pdf_spacing, normalize_pdf_text
from app.utils.text_cleaner import preprocess_resume_text


def test_repair_split_email():
    text = "DRASHTI CHAUDHARI | drashti 10125@gmail.com | LinkedIn"
    assert repair_email(text) == "drashti10125@gmail.com"


def test_repair_markdown_nested_email():
    text = "drashti [10125@gmail.com](mailto:10125@gmail.com)"
    assert repair_email(text) == "drashti10125@gmail.com"


def test_reject_section_label_skills():
    from app.utils.entity_cleanup import is_section_label_token

    assert is_section_label_token("Frameworks & Libraries: React.Js")
    assert is_section_label_token("Tools: ANSYS, CFD")


def test_repair_email_spaces():
    text = "contact: user.name @ example . com"
    assert repair_email(text) == "user.name@example.com"


def test_pdf_glued_headers():
    assert "PROFESSIONAL SUMMARY" in fix_pdf_spacing("PROFESSIONALSUMMARY")
    assert "TECHNICAL SKILLS" in fix_pdf_spacing("TECHNICALSKILLS")


def test_engineering_term_normalization():
    assert normalize_engineering_term("catia v5") == "CATIA V5"
    assert normalize_engineering_term("fea") == "FEA"
    assert normalize_engineering_term("finite element analysis") == "Finite Element Analysis"


def test_aerospace_domain_detection():
    text = "Aeronautical Engineering ANSYS NASTRAN CATIA V5 CFD FEA"
    hint = detect_resume_domain(text)
    assert hint.primary == "aerospace"
    assert hint.confidence > 0.3


def test_reject_noisy_tokens():
    repaired, rejected = repair_semantic_tokens(["ANSYS", "oops", "Oop", "ci", "CFD"])
    assert "ANSYS" in repaired
    assert "CFD" in repaired
    assert "oops" in rejected


def test_preprocess_pipeline():
    raw = """
PROFESSIONALSUMMARY
AeronauticalEngineeringundergraduate
drashti 10125@gmail.com
TECHNICALSKILLS
ANSYS, CFD, FEA
"""
    cleaned, report = preprocess_resume_text(raw)
    assert "PROFESSIONAL SUMMARY" in cleaned or "Aeronautical" in cleaned
    assert report.repaired_email == "drashti10125@gmail.com"
    assert report.domain_hint is not None
