"""
Tests for the enhanced post-extraction reconstruction pipeline.

Covers:
  - PDF CID artifact removal (pdf_normalizer)
  - Separator-line removal (pdf_normalizer)
  - Unicode separator normalization (pdf_normalizer)
  - URL fragment reconstruction (url_reconstructor)
  - Section label skill extraction (entity_cleanup)
  - PreprocessReport quality metrics (text_cleaner)
  - Header detector URL integration (header_detector)
"""

from __future__ import annotations

import pytest

from app.utils.pdf_normalizer import (
    normalize_pdf_encoding,
    normalize_pdf_text,
    remove_cid_artifacts,
    fix_separator_lines,
)
from app.utils.url_reconstructor import (
    reconstruct_url_fragments,
    repair_fragmented_urls_in_block,
    extract_clean_linkedin,
    extract_clean_github,
    extract_clean_leetcode,
)
from app.utils.entity_cleanup import (
    extract_skills_from_label,
    expand_label_lines_to_skills,
    is_section_label_token,
)
from app.utils.text_cleaner import preprocess_resume_text


# ──────────────────────────────────────────────────────────────────────────────
# 1. CID artifact removal
# ──────────────────────────────────────────────────────────────────────────────

class TestCidArtifacts:
    def test_removes_single_cid(self):
        text = "Python(cid:127)Django"
        result = remove_cid_artifacts(text)
        assert "(cid:" not in result
        assert "Python" in result
        assert "Django" in result

    def test_removes_multiple_cid(self):
        text = "(cid:58)React(cid:127)(cid:61)Node"
        result = remove_cid_artifacts(text)
        assert "(cid:" not in result

    def test_preserves_normal_text(self):
        text = "React, Django, PostgreSQL"
        assert remove_cid_artifacts(text) == text

    def test_cid_count_in_report(self):
        text = "Skills: Python(cid:127) React(cid:58)\nExperience: 2 years"
        _, report = preprocess_resume_text(text, log_changes=False)
        assert report.quality.cid_artifacts_removed == 2


# ──────────────────────────────────────────────────────────────────────────────
# 2. Separator line removal
# ──────────────────────────────────────────────────────────────────────────────

class TestSeparatorLines:
    def test_removes_dash_separator(self):
        text = "EXPERIENCE\n----------\nSoftware Engineer"
        result = fix_separator_lines(text)
        assert "----------" not in result
        assert "Software Engineer" in result

    def test_removes_equals_separator(self):
        text = "SKILLS\n======\nPython"
        result = fix_separator_lines(text)
        assert "======" not in result

    def test_removes_dot_separator(self):
        text = "EDUCATION\n......\nB.Tech"
        result = fix_separator_lines(text)
        assert "......" not in result

    def test_preserves_short_separators(self):
        """Lines with 3 or fewer separator chars should be kept."""
        text = "C++\n---\nPython"
        result = fix_separator_lines(text)
        assert "---" in result

    def test_preserves_content_lines(self):
        text = "React - Frontend library"
        result = fix_separator_lines(text)
        assert result == text

    def test_separator_count_in_report(self):
        text = "EXPERIENCE\n----------\nWorked at Company\n=====\nMore text"
        _, report = preprocess_resume_text(text, log_changes=False)
        assert report.quality.separator_lines_removed >= 2


# ──────────────────────────────────────────────────────────────────────────────
# 3. Unicode separator normalization
# ──────────────────────────────────────────────────────────────────────────────

class TestUnicodeSeparators:
    def test_nbsp_becomes_space(self):
        text = "Python\u00a0Django"
        result = normalize_pdf_encoding(text)
        assert "\u00a0" not in result
        assert "Python Django" in result

    def test_zero_width_removed(self):
        text = "React\u200bJS"
        result = normalize_pdf_encoding(text)
        assert "\u200b" not in result

    def test_en_dash_becomes_hyphen(self):
        text = "Jan 2022\u20132023"
        result = normalize_pdf_encoding(text)
        assert "\u2013" not in result
        assert "-" in result

    def test_soft_hyphen_removed(self):
        """Soft hyphen (U+00AD) must be stripped to prevent mid-word breaks."""
        text = "aero\u00adnautical"
        result = normalize_pdf_encoding(text)
        assert "\u00ad" not in result
        assert "aeronautical" in result

    def test_bullet_variants_normalized(self):
        for bullet_char in ("\u25cf", "\u25e6", "\u2043"):
            result = normalize_pdf_encoding(f"{bullet_char} React")
            assert "•" in result


# ──────────────────────────────────────────────────────────────────────────────
# 4. URL fragment reconstruction
# ──────────────────────────────────────────────────────────────────────────────

class TestUrlReconstructor:
    def test_linkedin_fragmented_spaces(self):
        """Spaces inside LinkedIn slug must be collapsed."""
        text = "linkedin.com/in/yuvraj-gohil-ab 55922 a 7"
        result, repairs = reconstruct_url_fragments(text)
        assert " " not in result.split("linkedin.com/in/")[1].split()[0]
        assert len(repairs) > 0

    def test_github_clean_url_unchanged(self):
        text = "github.com/alexkumar"
        result, repairs = reconstruct_url_fragments(text)
        # No fragmentation — should be unchanged and no repairs
        assert "github.com/alexkumar" in result
        assert len(repairs) == 0

    def test_extract_clean_linkedin(self):
        text = "Connect: linkedin.com/in/jane-doe-12 3abc 4"
        url = extract_clean_linkedin(text)
        assert url is not None
        assert " " not in url

    def test_extract_clean_github(self):
        text = "See github.com/janedoe"
        url = extract_clean_github(text)
        assert url == "github.com/janedoe"

    def test_extract_clean_leetcode(self):
        text = "leetcode.com/u/jdoe"
        url = extract_clean_leetcode(text)
        assert url is not None
        assert "leetcode" in url

    def test_repair_fragmented_urls_in_block(self):
        lines = [
            "Yuvraj Gohil",
            "linkedin.com/in/yuvraj-gohil-ab 55922 a 7",
            "github.com/yuvrajgohil",
        ]
        repaired, repairs = repair_fragmented_urls_in_block(lines)
        linkedin_line = repaired[1]
        assert " " not in linkedin_line.split("linkedin.com/in/")[1]

    def test_linkedin_does_not_absorb_leetcode(self):
        """
        When LinkedIn and LeetCode URLs appear on the same line with spaces,
        LinkedIn slug reconstruction must stop at the LeetCode domain boundary.
        """
        line = (
            "github.com/yuvrajgohil 0 | "
            "linkedin.com/in/yuvraj-gohil-ab 55922 a 7 "
            "leetcode.com/u/yuvraj_gohil 0"
        )
        result, _ = reconstruct_url_fragments(line)
        # LinkedIn slug should be clean
        li_slug = result.split("linkedin.com/in/")[1].split()[0] if "linkedin.com/in/" in result else ""
        assert "leetcode" not in li_slug, f"LeetCode absorbed into LinkedIn slug: {li_slug}"
        # LeetCode must still be present and clean
        assert "leetcode.com/u/yuvraj_gohil0" in result, "LeetCode URL lost"
        # GitHub slug must also be fixed
        assert "github.com/yuvrajgohil0" in result, "GitHub slug not fixed"

    def test_no_false_merge_on_email(self):
        """Email lines must not be absorbed into URL reconstruction."""
        text = "yuvraj@gmail.com"
        result, repairs = reconstruct_url_fragments(text)
        assert result == text  # email is not a URL; unchanged
        assert len(repairs) == 0


# ──────────────────────────────────────────────────────────────────────────────
# 5. Skill extraction from section labels
# ──────────────────────────────────────────────────────────────────────────────

class TestSkillLabelExtraction:
    def test_extract_from_frontend_label(self):
        line = "Frontend Development: React.Js, Vue.js"
        skills = extract_skills_from_label(line)
        assert "React.Js" in skills
        assert "Vue.js" in skills

    def test_extract_from_programming_languages(self):
        line = "Programming Languages: Python, Java, C++"
        skills = extract_skills_from_label(line)
        assert "Python" in skills
        assert "Java" in skills
        assert "C++" in skills

    def test_extract_from_tools_and_platforms(self):
        line = "Tools And Platforms: Git, Docker, Jenkins"
        skills = extract_skills_from_label(line)
        assert "Git" in skills
        assert "Docker" in skills

    def test_plain_skill_returns_empty(self):
        """A plain skill token (no colon label) should return empty."""
        line = "React"
        skills = extract_skills_from_label(line)
        assert skills == []

    def test_empty_label_returns_empty(self):
        line = "Frameworks: "
        skills = extract_skills_from_label(line)
        assert skills == []

    def test_expand_label_lines_mixed(self):
        lines = [
            "Frontend Development: React, Angular",
            "Python",
            "Tools: Git, Docker",
            "Java",
        ]
        tokens, from_labels = expand_label_lines_to_skills(lines)
        # Label-extracted skills should be present
        assert "React" in tokens
        assert "Git" in tokens
        # Plain skills should pass through
        assert "Python" in tokens
        assert "Java" in tokens
        # Labels themselves should not be in the token list
        assert not any("Frontend Development" in t for t in tokens)
        assert len(from_labels) >= 4

    def test_section_label_rejected_as_skill(self):
        assert is_section_label_token("Frontend Development:")
        assert is_section_label_token("Programming Languages: Python, Java")
        assert not is_section_label_token("React")
        assert not is_section_label_token("Python")

    def test_backend_label_recognized(self):
        line = "Backend Development: Django, FastAPI, Node.js"
        skills = extract_skills_from_label(line)
        assert "Django" in skills
        assert "FastAPI" in skills

    def test_soft_skills_label(self):
        line = "Soft Skills: Communication, Leadership, Teamwork"
        skills = extract_skills_from_label(line)
        # These are soft skills — the label must be stripped
        assert "Communication" in skills


# ──────────────────────────────────────────────────────────────────────────────
# 6. PreprocessReport quality metrics
# ──────────────────────────────────────────────────────────────────────────────

class TestEmailPickBest:
    """Regression tests for the short-local-part email bug (Harshraj case)."""

    def test_harshraj_style_email(self):
        """
        'harshrajthakor 31@gmail.com' (space-split) must produce the full address.
        EMAIL_RE alone finds '31@gmail.com'; _pick_best_email must prefer the repaired version.
        """
        from app.document_intelligence.header_detector import parse_contact_block

        header_lines = [
            "Harshraj Thakor",
            "(+91) 8238673505 | harshrajthakor 31@gmail.com | LinkedIn | GitHub",
            "B.Tech Information Technology",
        ]
        contact = parse_contact_block(header_lines, "")
        assert contact.email is not None
        local = contact.email.split("@")[0]
        # Must NOT be the short numeric fragment
        assert local != "31", f"Got short fragment: {contact.email}"
        # Must be the full reconstructed local
        assert len(local) >= 10, f"Local part too short: {contact.email}"

    def test_normal_email_unchanged(self):
        """A well-formed email must not be changed."""
        from app.document_intelligence.header_detector import parse_contact_block

        header_lines = ["Alex Kumar", "alex.kumar@company.com", "+91 9876543210"]
        contact = parse_contact_block(header_lines, "")
        assert contact.email == "alex.kumar@company.com"

    def test_numeric_only_local_rejected(self):
        """An email with a pure-digit local ('31@gmail.com') must be replaced."""
        from app.document_intelligence.header_detector import _pick_best_email

        result = _pick_best_email("31@gmail.com", "harshrajthakor31@gmail.com")
        assert result == "harshrajthakor31@gmail.com"

    def test_pick_best_no_repaired(self):
        from app.document_intelligence.header_detector import _pick_best_email

        assert _pick_best_email("alice@example.com", None) == "alice@example.com"

    def test_pick_best_no_direct(self):
        from app.document_intelligence.header_detector import _pick_best_email

        assert _pick_best_email(None, "alice@example.com") == "alice@example.com"


class TestNoisySkillRejection:
    """Regression tests for noise tokens appearing as skills."""

    def test_fea_rejected(self):
        from app.ai_engine.resume_intelligence.normalization import _is_valid_skill_token
        assert not _is_valid_skill_token("fea"), "fea should be rejected"

    def test_oop_rejected(self):
        from app.ai_engine.resume_intelligence.normalization import _is_valid_skill_token
        assert not _is_valid_skill_token("oop"), "oop should be rejected"

    def test_oops_rejected(self):
        from app.ai_engine.resume_intelligence.normalization import _is_valid_skill_token
        assert not _is_valid_skill_token("oops"), "oops should be rejected"

    def test_dsa_rejected(self):
        from app.ai_engine.resume_intelligence.normalization import _is_valid_skill_token
        assert not _is_valid_skill_token("dsa"), "dsa should be rejected"

    def test_fluent_rejected(self):
        from app.ai_engine.resume_intelligence.normalization import _is_valid_skill_token
        assert not _is_valid_skill_token("fluent"), "fluent should be rejected (ambiguous)"

    def test_valid_skills_still_pass(self):
        from app.ai_engine.resume_intelligence.normalization import _is_valid_skill_token
        for skill in ["react", "python", "docker", "postgresql", "kubernetes"]:
            assert _is_valid_skill_token(skill), f"{skill} should be accepted"

    def test_section_label_rejected_by_is_valid(self):
        from app.ai_engine.resume_intelligence.normalization import _is_valid_skill_token
        assert not _is_valid_skill_token(
            "frameworks & libraries: react.js",
            raw_context="Frameworks & Libraries: React.Js",
        )
        assert not _is_valid_skill_token(
            "core concepts: sdlc",
            raw_context="Core Concepts: Sdlc",
        )


class TestPreprocessQualityMetrics:
    def test_email_valid_set(self):
        text = "John Doe\njohn.doe@example.com\nPython, Django"
        _, report = preprocess_resume_text(text, log_changes=False)
        if report.repaired_email:
            assert report.quality.email_valid is True

    def test_reconstruction_confidence_nonzero(self):
        text = "Alice Smith\nalice@test.com\nSkills: Python, React\nExperience: 3 years"
        _, report = preprocess_resume_text(text, log_changes=False)
        assert report.quality.reconstruction_confidence > 0.0

    def test_to_dict_includes_quality(self):
        text = "Jane\njane@mail.com\nReact, Python"
        _, report = preprocess_resume_text(text, log_changes=False)
        d = report.to_dict()
        assert "quality" in d
        assert "reconstruction_confidence" in d["quality"]
        assert "email_valid" in d["quality"]
        assert "cid_artifacts_removed" in d["quality"]

    def test_cid_count_zero_for_clean_text(self):
        text = "Bob Builder\nbob@company.com\nPython, Java"
        _, report = preprocess_resume_text(text, log_changes=False)
        assert report.quality.cid_artifacts_removed == 0

    def test_high_confidence_for_well_formed_resume(self):
        """A clean resume with domain signals should score > 0.5."""
        text = (
            "Alex Kumar\nalex@mail.com\n+91 9876543210\n"
            "Software Engineer\n"
            "SKILLS\nPython, React, Docker, AWS\n"
            "EXPERIENCE\nSoftware Engineer at Acme Corp 2022-2024"
        )
        _, report = preprocess_resume_text(text, log_changes=False)
        assert report.quality.reconstruction_confidence > 0.5
