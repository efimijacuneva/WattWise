from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel

from app import __version__
from app.core.config import get_settings
from app.core.errors import WattWiseError
from app.data.store import get_store

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    version: str
    data: Literal["loaded", "unavailable"]
    data_message: str | None
    llm_configured: bool


@router.get("/health", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    message = None
    # Resolve the store like the data endpoints do (tests override the dependency).
    load_store = request.app.dependency_overrides.get(get_store, get_store)
    try:
        load_store()
        data: Literal["loaded", "unavailable"] = "loaded"
    except WattWiseError as exc:
        data, message = "unavailable", exc.message
    return HealthResponse(
        status="ok" if data == "loaded" else "degraded",
        version=__version__,
        data=data,
        data_message=message,
        llm_configured=get_settings().llm_configured,
    )
