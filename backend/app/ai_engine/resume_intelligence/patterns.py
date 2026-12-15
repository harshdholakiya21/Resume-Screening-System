"""Shared regex patterns for resume intelligence extraction."""

import re

EMAIL_RE = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",
    re.IGNORECASE,
)
PHONE_RE = re.compile(
    r"(?:\+?\d{1,3}[-.\s]?)?(?:\(?\d{2,4}\)?[-.\s]?)?\d{3,4}[-.\s]?\d{3,4}\b",
)
LINKEDIN_RE = re.compile(
    r"(?:https?://)?(?:www\.)?linkedin\.com/in/[\w\-./]+",
    re.IGNORECASE,
)
GITHUB_RE = re.compile(
    r"(?:https?://)?(?:www\.)?github\.com/[\w\-./]+",
    re.IGNORECASE,
)
URL_RE = re.compile(r"https?://[\w\-./?#&=%+]+", re.IGNORECASE)
DATE_RANGE_RE = re.compile(
    r"(?:\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s*)?"
    r"\d{4}\s*[-–—to]+\s*"
    r"(?:(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s*)?"
    r"(?:\d{4}|Present|Current|Now)",
    re.IGNORECASE,
)
YEAR_RE = re.compile(r"\b(19|20)\d{2}\b")
CGPA_RE = re.compile(r"\b(?:CGPA|GPA)\s*[:\-]?\s*(\d(?:\.\d{1,2})?)\s*(?:/|\s*out\s*of\s*)?\s*10\b", re.I)
BULLET_RE = re.compile(r"^[\u2022\u2023\u25E6\u2043\-\*•]\s*")

CODING_PROFILE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("leetcode", re.compile(r"(?:https?://)?(?:www\.)?leetcode\.com/u?/[\w\-./]+", re.I)),
    ("hackerrank", re.compile(r"hackerrank\.com/[\w\-]+", re.I)),
    ("codechef", re.compile(r"codechef\.com/users/[\w\-]+", re.I)),
    ("codewars", re.compile(r"codewars\.com/users/[\w\-]+", re.I)),
    ("geeksforgeeks", re.compile(r"auth\.geeksforgeeks\.org/user/[\w\-]+", re.I)),
]

SECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("summary", re.compile(
        r"^(?:professional\s+)?(?:summary|profile|objective|about(\s+me)?)\s*$", re.I
    )),
    ("experience", re.compile(
        r"^(?:(?:work|professional)\s+)?(?:experience|employment|work\s+history"
        r"|internships?|industrial\s+training|training)\s*$",
        re.I,
    )),
    ("education", re.compile(
        r"^(?:education|educational\s+(?:background|qualification)s?"
        r"|academic\s+(?:background|qualification)s?)\s*$",
        re.I,
    )),
    ("skills", re.compile(
        r"^(?:(?:technical|core|key)\s+)?(?:skills?|competencies|expertise"
        r"|proficiencies)(?:\s*(?:&|and)\s*tools)?\s*$",
        re.I,
    )),
    ("projects", re.compile(
        r"^(?:(?:personal|academic|key)\s+)?projects?\s*$", re.I
    )),
    ("certifications", re.compile(
        r"^certifications?(?:\s*(?:&|and)\s*courses)?\s*$", re.I
    )),
    ("achievements", re.compile(
        r"^(?:achievements?|awards?|honors?|accomplishments?|activities)\s*$", re.I
    )),
]

NAME_STOPWORDS = frozenset({
    "resume", "curriculum", "vitae", "cv", "profile", "contact", "phone", "email",
    "address", "summary", "objective", "skills", "experience", "education",
})

ROLE_KEYWORDS = (
    "engineer", "developer", "manager", "analyst", "lead", "architect",
    "consultant", "designer", "intern", "scientist", "specialist", "administrator",
)

DEGREE_KEYWORDS = (
    "bachelor", "master", "phd", "b.tech", "m.tech", "b.e", "m.e", "b.sc", "m.sc",
    "mba", "bca", "mca", "diploma", "associate", "doctorate",
)

UNIVERSITY_KEYWORDS = ("university", "college", "institute", "school", "iit", "nit")
