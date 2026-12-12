from datetime import date

from fastapi import APIRouter, Query

from app.api.deps import Store
from app.data.markets import DEFAULT_MARKET
from app.schemas.forecast import PriceForecast
from app.services.forecasting import MAX_HORIZON_DAYS, forecast_prices

router = APIRouter(tags=["forecast"])


@router.get("/forecast", response_model=PriceForecast, summary="Day-ahead price forecast")
def forecast(
    store: Store,
    market: str = Query(DEFAULT_MARKET),
    as_of: date | None = Query(
        None,
        description="First forecast day. Default: the day after the data ends. An earlier day "
        "shows the forecast next to the published prices (backtest view).",
    ),
    horizon_days: int = Query(MAX_HORIZON_DAYS, ge=1, le=MAX_HORIZON_DAYS),
) -> PriceForecast:
    return forecast_prices(store, market, as_of, horizon_days)
