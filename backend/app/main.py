import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.database import check_database_connection, dispose_engine, init_database
from app.ontology import init_ontology
from app.routes import api_router
from app.services.ontology_seed import seed_master_skills_if_empty

settings = get_settings()

logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
# Reduce SQL echo noise unless explicitly debugging SQL
logging.getLogger("sqlalchemy.engine").setLevel(logging.INFO if settings.debug else logging.WARNING)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting %s [%s]", settings.app_name, settings.app_env)
    try:
        init_database()
        init_ontology()
        if settings.ontology_auto_seed:
            seed_master_skills_if_empty()
    except RuntimeError as exc:
        logger.critical("Database startup failed: %s", exc)
        raise
    except Exception as exc:
        logger.critical("Ontology startup failed: %s", exc)
        raise
    yield
    dispose_engine()
    logger.info("Application shutdown complete")


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        debug=settings.debug,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_origin_regex=settings.cors_origin_regex or None,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router, prefix=settings.api_v1_prefix)

    @app.get("/health")
    async def health_check():
        db_ok = check_database_connection()
        from app.ai_engine.llm_client import is_llm_configured

        payload = {
            "status": "ok" if db_ok else "degraded",
            "service": settings.app_name,
            "database": "connected" if db_ok else "disconnected",
            "openai_configured": is_llm_configured(),
            "openai_grounded_only": settings.llm_grounded_only,
            "llm_extraction_enabled": settings.llm_extraction_enabled,
            "semantic_matching": settings.use_semantic_matching,
            "build_rev": "2026-05-23-domain-routing-v1",
        }
        if not db_ok:
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content=payload,
            )
        return payload

    return app


app = create_app()
