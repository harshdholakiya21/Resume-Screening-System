"""
Load structured resume benchmark dataset from CSV files.

Expected layout (54k resume dataset):
  app/datasets/resumes/structured/
    people.csv
    education.csv
    experience.csv
    person_skills.csv
    skills.csv
    abilities.csv

Column names are resolved flexibly (common variants supported).
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

from app.evaluation.types import GroundTruthProfile

logger = logging.getLogger(__name__)

# Column alias resolution — first match wins
_ID_ALIASES = ("person_id", "people_id", "id", "personid", "resume_id")
_NAME_ALIASES = ("name", "full_name", "person_name", "candidate_name")
_EMAIL_ALIASES = ("email", "email_address")
_SKILL_ID_ALIASES = ("skill_id", "skills_id", "id")
_SKILL_NAME_ALIASES = ("skill", "skill_name", "name", "title")
_ABILITY_ALIASES = ("ability", "ability_name", "name", "title")
_INST_ALIASES = ("institution", "school", "university", "college", "organization")
_DEGREE_ALIASES = ("degree", "qualification", "education_level")
_COMPANY_ALIASES = ("company", "company_name", "employer", "organization")
_ROLE_ALIASES = ("title", "role", "job_title", "position", "occupation")
_DOMAIN_ALIASES = ("domain", "industry", "field", "sector")


def _resolve_col(df: pd.DataFrame, aliases: tuple[str, ...]) -> Optional[str]:
    lower_map = {c.lower(): c for c in df.columns}
    for alias in aliases:
        if alias in lower_map:
            return lower_map[alias]
    return None


def _safe_str(value: Any) -> Optional[str]:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    s = str(value).strip()
    return s if s and s.lower() != "nan" else None


class StructuredResumeDataset:
    """In-memory index of ground-truth profiles keyed by person_id."""

    def __init__(self, root: Path) -> None:
        self.root = Path(root)
        self.profiles: Dict[str, GroundTruthProfile] = {}
        self._loaded = False

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def load(self, max_people: Optional[int] = None) -> int:
        """Load and join CSV tables. Returns profile count."""
        required = ["people.csv", "skills.csv", "person_skills.csv"]
        for fname in required:
            if not (self.root / fname).is_file():
                raise FileNotFoundError(
                    f"Missing {fname} under {self.root}. "
                    "Place structured dataset CSVs in app/datasets/resumes/structured/"
                )

        people_df = pd.read_csv(self.root / "people.csv", low_memory=False)
        skills_df = pd.read_csv(self.root / "skills.csv", low_memory=False)
        ps_df = pd.read_csv(self.root / "person_skills.csv", low_memory=False)

        edu_df = self._read_optional("education.csv")
        exp_df = self._read_optional("experience.csv")
        ab_df = self._read_optional("abilities.csv")

        pid_col = _resolve_col(people_df, _ID_ALIASES)
        if not pid_col:
            raise ValueError("people.csv: no person id column found")

        skill_id_col = _resolve_col(skills_df, _SKILL_ID_ALIASES) or skills_df.columns[0]
        skill_name_col = _resolve_col(skills_df, _SKILL_NAME_ALIASES) or skills_df.columns[-1]

        skill_lookup: Dict[str, str] = {}
        for _, row in skills_df.iterrows():
            sid = _safe_str(row.get(skill_id_col))
            sname = _safe_str(row.get(skill_name_col))
            if sid and sname:
                skill_lookup[sid] = sname

        ps_pid = _resolve_col(ps_df, _ID_ALIASES) or _resolve_col(ps_df, ("person_id",))
        ps_sid = _resolve_col(ps_df, _SKILL_ID_ALIASES) or _resolve_col(ps_df, ("skill_id",))
        if not ps_pid or not ps_sid:
            raise ValueError("person_skills.csv: missing person_id or skill_id columns")

        person_skills: Dict[str, List[str]] = {}
        for _, row in ps_df.iterrows():
            pid = _safe_str(row.get(ps_pid))
            sid = _safe_str(row.get(ps_sid))
            if not pid or not sid:
                continue
            name = skill_lookup.get(sid, sid)
            person_skills.setdefault(pid, []).append(name)

        name_col = _resolve_col(people_df, _NAME_ALIASES)
        email_col = _resolve_col(people_df, _EMAIL_ALIASES)

        count = 0
        for _, row in people_df.iterrows():
            pid = _safe_str(row.get(pid_col))
            if not pid:
                continue
            profile = GroundTruthProfile(
                person_id=pid,
                full_name=_safe_str(row.get(name_col)) if name_col else None,
                email=_safe_str(row.get(email_col)) if email_col else None,
                skills=list(dict.fromkeys(person_skills.get(pid, []))),
            )
            self.profiles[pid] = profile
            count += 1
            if max_people and count >= max_people:
                break

        if edu_df is not None:
            self._attach_education(edu_df)
        if exp_df is not None:
            self._attach_experience(exp_df)
        if ab_df is not None:
            self._attach_abilities(ab_df)

        self._loaded = True
        logger.info("Loaded %d structured resume profiles from %s", len(self.profiles), self.root)
        return len(self.profiles)

    def _read_optional(self, filename: str) -> Optional[pd.DataFrame]:
        path = self.root / filename
        if path.is_file():
            return pd.read_csv(path, low_memory=False)
        return None

    def _attach_education(self, df: pd.DataFrame) -> None:
        pid_col = _resolve_col(df, _ID_ALIASES)
        if not pid_col:
            return
        inst = _resolve_col(df, _INST_ALIASES)
        degree = _resolve_col(df, _DEGREE_ALIASES)
        for _, row in df.iterrows():
            pid = _safe_str(row.get(pid_col))
            if not pid or pid not in self.profiles:
                continue
            entry = {
                k: v
                for k, v in {
                    "institution": _safe_str(row.get(inst)) if inst else None,
                    "degree": _safe_str(row.get(degree)) if degree else None,
                }.items()
                if v
            }
            if entry:
                self.profiles[pid].education.append(entry)

    def _attach_experience(self, df: pd.DataFrame) -> None:
        pid_col = _resolve_col(df, _ID_ALIASES)
        if not pid_col:
            return
        company = _resolve_col(df, _COMPANY_ALIASES)
        role = _resolve_col(df, _ROLE_ALIASES)
        for _, row in df.iterrows():
            pid = _safe_str(row.get(pid_col))
            if not pid or pid not in self.profiles:
                continue
            entry = {
                k: v
                for k, v in {
                    "company": _safe_str(row.get(company)) if company else None,
                    "role": _safe_str(row.get(role)) if role else None,
                }.items()
                if v
            }
            if entry:
                self.profiles[pid].experience.append(entry)

    def _attach_abilities(self, df: pd.DataFrame) -> None:
        pid_col = _resolve_col(df, _ID_ALIASES)
        ab_col = _resolve_col(df, _ABILITY_ALIASES) or df.columns[-1]
        if not pid_col:
            return
        for _, row in df.iterrows():
            pid = _safe_str(row.get(pid_col))
            ab = _safe_str(row.get(ab_col))
            if pid and ab and pid in self.profiles:
                self.profiles[pid].abilities.append(ab)

    def iter_profiles(self, limit: Optional[int] = None) -> List[GroundTruthProfile]:
        profiles = list(self.profiles.values())
        if limit:
            return profiles[:limit]
        return profiles

    def get(self, person_id: str) -> Optional[GroundTruthProfile]:
        return self.profiles.get(person_id)
