import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.router import api_router
from app.core.config import get_settings
from app.core.errors import WattWiseError, register_exception_handlers
from app.data.store import get_store

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # Load the dataset bundle at startup, so the first page view is fast. A missing bundle
    # does not stop the API: /api/health reports it and data endpoints return a clear 503.
    try:
        get_store()
    except WattWiseError as exc:
        logger.error("Dataset bundle not loaded: %s", exc.message)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="WattWise API",
        version=__version__,
        description=(
            "Energy market intelligence for North Macedonia and its neighbours: day-ahead price "
            "analytics, market comparison, unusual-event detection, price forecasts, solar "
            "production indicators and a grounded AI assistant. Data: FINKI Energy Time Series "
            "(Ember / ENTSO-E day-ahead prices, SolarMagix PV). Every statistic is computed by "
            "the backend; the optional LLM only phrases answers from those results."
        ),
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)
    app.include_router(api_router, prefix="/api")
    return app


app = create_app()
