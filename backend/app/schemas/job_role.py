from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class JobRoleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    company_id: int
    company_name: Optional[str] = None
    title: str
    employment_type: str
    source_sheet: str
    location: Optional[str] = None
    experience: Optional[str] = None
    required_skills: List[str] = []
    job_link: Optional[str] = None
    posted_date: Optional[date] = None
    status: Optional[str] = None
    is_active: bool
    created_at: datetime


class JobRoleListResponse(BaseModel):
    total: int
    skip: int
    limit: int
    items: list[JobRoleResponse]
