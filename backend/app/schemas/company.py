from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class CompanyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    normalized_name: str
    created_at: datetime
    updated_at: datetime


class CompanyListResponse(BaseModel):
    total: int
    skip: int
    limit: int
    items: list[CompanyResponse]
