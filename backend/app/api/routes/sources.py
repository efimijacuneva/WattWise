from fastapi import APIRouter

from app.api.deps import Store
from app.schemas.sources import SourcesResponse
from app.services.sources import describe_sources

router = APIRouter(tags=["sources"])


@router.get("/sources", response_model=SourcesResponse, summary="Data sources and cleaning")
def sources(store: Store) -> SourcesResponse:
    return describe_sources(store)
