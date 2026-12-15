"""
Curated skill taxonomy — recruiter analytics, categorization, false-positive control.

Only tokens in these sets (or validated via normalize_skill) are accepted as skills.
"""

from __future__ import annotations

from typing import Dict, List

SKILL_CATEGORIES: Dict[str, frozenset[str]] = {
    "programming_languages": frozenset({
        "python", "javascript", "typescript", "java", "c++", "c#", "golang", "go",
        "ruby", "php", "swift", "kotlin", "rust", "scala", "r", "dart", "matlab",
        "perl", "lua", "objective-c", "vb.net",
    }),
    "frontend": frozenset({
        "react", "react.js", "react native", "angular", "vue", "vue.js", "next.js",
        "html", "css", "sass", "scss", "tailwind", "bootstrap", "redux", "webpack",
        "vite", "jquery", "figma", "ui/ux", "responsive design", "material-ui",
    }),
    "backend": frozenset({
        "node.js", "express", "django", "flask", "fastapi", "spring boot", "spring",
        ".net", "asp.net", "graphql", "rest api", "microservices", "api design",
        "laravel", "ruby on rails",
    }),
    "databases": frozenset({
        "sql", "postgresql", "mysql", "mongodb", "redis", "elasticsearch", "dynamodb",
        "sqlite", "oracle", "cassandra", "neo4j", "supabase", "firebase", "mariadb",
    }),
    "cloud": frozenset({
        "aws", "amazon web services", "azure", "google cloud", "gcp", "heroku",
        "vercel", "netlify", "cloudflare", "digitalocean", "ibm cloud",
    }),
    "devops": frozenset({
        "docker", "kubernetes", "terraform", "ansible", "ci/cd", "jenkins",
        "github actions", "gitlab ci", "linux", "bash", "powershell", "nginx",
        "helm", "prometheus", "grafana", "argocd",
    }),
    "ai_ml": frozenset({
        "machine learning", "deep learning", "nlp", "natural language processing",
        "computer vision", "tensorflow", "pytorch", "keras", "scikit-learn",
        "pandas", "numpy", "matplotlib", "opencv", "bert", "transformers",
        "hugging face", "llm", "rag", "generative ai", "data science",
    }),
    "cybersecurity": frozenset({
        "cybersecurity", "penetration testing", "ethical hacking", "siem", "soc",
        "firewall", "cryptography", "owasp", "vulnerability assessment",
        "network security", "incident response", "metasploit", "wireshark",
    }),
    "tools": frozenset({
        "git", "jira", "confluence", "postman", "swagger", "openapi", "selenium",
        "pytest", "jest", "cypress", "unit testing", "tableau", "power bi",
        "spark", "hadoop", "kafka", "airflow", "dbt", "snowflake",
        # Engineering/simulation tools — use full canonical names to avoid false positives
        "ansys", "ansys fluent", "nastran", "patran", "catia", "catia v5",
        "solidworks", "autocad",
        "simulink", "abaqus", "hypermesh", "cfd", "finite element analysis",
        "aerodynamics", "propulsion", "structural analysis", "mechanical design",
        "creo", "nx", "revit", "staad pro", "arduino", "plc",
        # "fluent" removed — too ambiguous (ANSYS Fluent vs English fluency)
        # "fea" removed — 3-letter abbreviation; causes noise in software resumes
    }),
    "methodologies": frozenset({
        "agile", "scrum", "kanban", "waterfall", "devops", "tdd", "bdd",
        "microservices", "rest", "oop", "solid", "design patterns", "ci/cd",
        "code review", "pair programming",
    }),
    "soft_skills": frozenset({
        "leadership", "communication", "teamwork", "problem solving",
        "critical thinking", "time management", "collaboration", "mentoring",
        "presentation", "negotiation", "adaptability", "creativity",
    }),
}

# Legacy alias — engineering merged into tools for unified taxonomy
SKILL_CATEGORIES["engineering"] = SKILL_CATEGORIES["tools"]

SOFT_SKILL_PHRASES = SKILL_CATEGORIES["soft_skills"]


def all_categorized_skills() -> frozenset[str]:
    combined: set[str] = set()
    for cat, skills in SKILL_CATEGORIES.items():
        if cat != "engineering":  # avoid duplicate bucket
            combined.update(skills)
    combined.update(SKILL_CATEGORIES["tools"])
    return frozenset(combined)


def skills_by_length(category: str) -> List[str]:
    cat = "tools" if category == "engineering" else category
    return sorted(SKILL_CATEGORIES.get(cat, frozenset()), key=len, reverse=True)
