from datetime import date

from fastapi import APIRouter, Query

from app.api.deps import Store
from app.data.markets import DEFAULT_MARKET, get_market
from app.schemas.prices import MarketComparison, PriceAnalysis
from app.services.periods import resolve_period
from app.services.prices import analyse_market, compare_markets

router = APIRouter(prefix="/prices", tags=["prices"])


@router.get("/analysis", response_model=PriceAnalysis, summary="Price statistics for a period")
def analysis(
    store: Store,
    market: str = Query(DEFAULT_MARKET),
    start: date | None = Query(None, description="First local day (default: 30 days back)."),
    end: date | None = Query(None, description="Last local day (default: end of data)."),
) -> PriceAnalysis:
    code = get_market(market).code
    coverage = store.market_coverage(code)
    period = resolve_period(coverage.first, coverage.last, start, end)
    return analyse_market(store, code, period)


@router.get("/compare", response_model=MarketComparison, summary="Compare markets")
def compare(
    store: Store,
    markets: str = Query("MK,RS,BG,GR,HU,RO", description="Comma-separated market codes."),
    reference: str = Query(DEFAULT_MARKET),
    start: date | None = Query(None),
    end: date | None = Query(None),
) -> MarketComparison:
    codes = [get_market(code.strip()).code for code in markets.split(",") if code.strip()]
    ref = get_market(reference).code
    coverage = store.market_coverage(ref)
    period = resolve_period(coverage.first, coverage.last, start, end)
    return compare_markets(store, codes, ref, period)
