from fastapi import APIRouter, Query

from app.api.deps import Assistant, Store
from app.data.markets import DEFAULT_MARKET, get_market
from app.schemas.assistant import Insight
from app.schemas.dashboard import Dashboard
from app.services.dashboard import build_dashboard

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard", response_model=Dashboard, summary="Dashboard data for one market")
def dashboard(store: Store, market: str = Query(DEFAULT_MARKET)) -> Dashboard:
    return build_dashboard(store, market)


@router.get("/insight", response_model=Insight, summary="Short AI market briefing")
def insight(store: Store, assistant: Assistant, market: str = Query(DEFAULT_MARKET)) -> Insight:
    return assistant.insight(store, get_market(market).code)
