from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

# measured   – a value from the dataset (FINKI files), unchanged apart from documented cleaning
# calculated – deterministic aggregate of measured values (averages, extremes, shares)
# estimated  – model output or a value that depends on an assumption (forecasts, capture price)
Basis = Literal["measured", "calculated", "estimated"]


class MarketInfo(BaseModel):
    code: str
    country: str
    exchange: str
    label: str
    unit: str = "EUR/MWh"
    first_hour: datetime = Field(description="Local start of the first hour with a price.")
    last_hour: datetime = Field(description="Local start of the last hour with a price.")
    hours_with_price: int
    missing_hours: int


class PeriodInfo(BaseModel):
    start: date  # first local day, inclusive
    end: date  # last local day, inclusive
    days: int
    is_full_history: bool = False


class PriceAt(BaseModel):
    timestamp: datetime = Field(description="Local start of the hour.")
    price: float


class ErrorBody(BaseModel):
    code: str
    message: str
    details: list[dict[str, Any]]


class ErrorResponse(BaseModel):
    error: ErrorBody
