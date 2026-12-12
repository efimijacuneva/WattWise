from datetime import date

import pandas as pd
from fastapi import APIRouter, Query

from app.api.deps import Store
from app.core.config import MARKET_TIMEZONE
from app.core.errors import InsufficientDataError
from app.schemas.solar import SolarAnalysis
from app.services.periods import resolve_period
from app.services.solar import analyse_plant, plant_daily

router = APIRouter(tags=["solar"])


@router.get("/solar", response_model=SolarAnalysis, summary="PV production of one plant")
def solar(
    store: Store,
    plant: str | None = Query(None, description="Plant id (default: the longest series)."),
    start: date | None = Query(None),
    end: date | None = Query(None),
) -> SolarAnalysis:
    plant_id = plant or store.default_plant
    if plant_id is None:
        raise InsufficientDataError("No solar plant has enough data.")
    days = plant_daily(store, plant_id)
    if days.empty:
        raise InsufficientDataError(f"{plant_id} has no complete day of data.")
    first = pd.Timestamp(days.index[0], tz=MARKET_TIMEZONE)
    last = pd.Timestamp(days.index[-1], tz=MARKET_TIMEZONE)
    period = resolve_period(first, last, start, end)
    return analyse_plant(store, plant_id, period)
