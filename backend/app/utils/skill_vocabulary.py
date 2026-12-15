"""
Curated IT / software skill vocabulary for resume matching.

Used by skill extraction with word-boundary matching to avoid false positives.
"""

# Sorted longest-first at runtime for greedy multi-word matching
SKILL_VOCABULARY: frozenset[str] = frozenset({
    "amazon web services", "aws", "azure", "google cloud", "gcp",
    "machine learning", "deep learning", "natural language processing", "nlp",
    "computer vision", "data science", "data analysis", "data engineering",
    "artificial intelligence", "generative ai", "llm", "rag",
    "python", "javascript", "typescript", "java", "c++", "c#", "golang", "go",
    "ruby", "php", "swift", "kotlin", "rust", "scala", "r",
    "react", "react.js", "react native", "angular", "vue", "vue.js", "next.js",
    "node.js", "express", "django", "flask", "fastapi", "spring boot", "spring",
    "html", "css", "sass", "tailwind", "bootstrap",
    "sql", "postgresql", "mysql", "mongodb", "redis", "elasticsearch", "dynamodb",
    "docker", "kubernetes", "terraform", "ansible", "ci/cd", "jenkins", "github actions",
    "git", "linux", "bash", "powershell",
    "tensorflow", "pytorch", "keras", "scikit-learn", "pandas", "numpy", "matplotlib",
    "spark", "hadoop", "kafka", "airflow", "dbt", "snowflake", "tableau", "power bi",
    "rest api", "graphql", "microservices", "agile", "scrum", "jira",
    "selenium", "pytest", "jest", "cypress", "unit testing",
    "figma", "ui/ux", "responsive design",
    "blockchain", "solidity", "web3",
    "android", "ios", "flutter", "dart",
    ".net", "asp.net", "entity framework",
    "opencv", "nlp", "bert", "transformers", "hugging face",
    "supabase", "firebase", "vercel", "netlify",
    "openapi", "swagger", "oauth", "jwt",
    "etl", "elt", "api design", "system design",
})

# Longest phrases first — critical for "machine learning" vs "machine"
def skills_sorted_by_length() -> list[str]:
    return sorted(SKILL_VOCABULARY, key=len, reverse=True)
