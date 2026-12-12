from fastapi import APIRouter

from app.api.routes import (
    anomalies,
    assistant,
    dashboard,
    forecast,
    health,
    meta,
    prices,
    solar,
    sources,
)
from app.schemas.common import ErrorResponse

_ERROR_RESPONSES = {
    422: {"model": ErrorResponse, "description": "Invalid request or insufficient data"},
    503: {"model": ErrorResponse, "description": "Dataset files unavailable"},
}

api_router = APIRouter(responses=_ERROR_RESPONSES)
for module in (health, meta, dashboard, prices, anomalies, forecast, solar, assistant, sources):
    api_router.include_router(module.router)
