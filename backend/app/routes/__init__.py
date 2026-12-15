from fastapi import APIRouter

from app.routes.analytics import router as analytics_router
from app.routes.companies import router as companies_router
from app.routes.evaluation import router as evaluation_router
from app.routes.job_roles import router as job_roles_router
from app.routes.jobs import router as jobs_router
from app.routes.matching import router as matching_router
from app.routes.resumes import router as resumes_router
from app.routes.screening import router as screening_router
from app.routes.screening_templates import router as screening_templates_router

api_router = APIRouter()
api_router.include_router(analytics_router, prefix="/analytics", tags=["Analytics"])
api_router.include_router(evaluation_router, prefix="/evaluation", tags=["Evaluation"])
api_router.include_router(matching_router, prefix="/matching", tags=["Matching"])
api_router.include_router(companies_router, prefix="/companies", tags=["Companies"])
api_router.include_router(job_roles_router, prefix="/job-roles", tags=["Job Roles"])
api_router.include_router(resumes_router, prefix="/resumes", tags=["Resumes"])
api_router.include_router(jobs_router, prefix="/jobs", tags=["Jobs"])
api_router.include_router(
    screening_templates_router,
    prefix="/screening-templates",
    tags=["Screening Templates"],
)
api_router.include_router(screening_router, prefix="/screening", tags=["Screening"])
