from pydantic import BaseModel


class DatabaseStatsResponse(BaseModel):
    companies: int
    job_roles: int
    skill_trends: int
    jobs: int
    resumes: int
    excel_rows_ingested_note: str
