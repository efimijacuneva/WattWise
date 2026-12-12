from datetime import date

from fastapi import APIRouter, Query

from app.api.deps import Store
from app.data.markets import DEFAULT_MARKET, get_market
from app.schemas.anomalies import AnomalyReport
from app.services.anomalies import anomaly_report
from app.services.periods import resolve_period

router = APIRouter(tags=["anomalies"])


@router.get("/anomalies", response_model=AnomalyReport, summary="Unusual price events")
def anomalies(
    store: Store,
    market: str = Query(DEFAULT_MARKET),
    start: date | None = Query(None),
    end: date | None = Query(None),
) -> AnomalyReport:
    code = get_market(market).code
    coverage = store.market_coverage(code)
    period = resolve_period(coverage.first, coverage.last, start, end)
    return anomaly_report(store, code, period)
