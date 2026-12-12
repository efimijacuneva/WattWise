from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.anomalies import AnomalyEvent
from app.schemas.common import MarketInfo, PeriodInfo
from app.schemas.prices import (
    HourlyProfilePoint,
    LatestDay,
    MarketDayAverage,
    PriceSummary,
    TrendPoint,
)
from app.schemas.solar import SolarSnapshot


class Dashboard(BaseModel):
    market: MarketInfo
    prices_end: datetime = Field(description="Local end of the last priced hour.")
    latest_day: LatestDay
    markets_latest_day: list[MarketDayAverage]
    recent_period: PeriodInfo
    recent_summary: PriceSummary
    recent_hourly_profile: list[HourlyProfilePoint]
    trend_period: PeriodInfo
    trend: list[TrendPoint]
    recent_events: list[AnomalyEvent]
    recent_event_count: int
    solar: SolarSnapshot | None


class MetaPlant(BaseModel):
    plant_id: str
    capacity_kw: float
    first_hour: datetime
    last_hour: datetime
    complete_days: int


class Meta(BaseModel):
    timezone: str
    default_market: str
    markets: list[MarketInfo]
    plants: list[MetaPlant]
    default_plant: str | None
    llm_configured: bool
    llm_model: str | None
