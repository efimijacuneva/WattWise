from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import MarketInfo, PeriodInfo, PriceAt


class PriceSummary(BaseModel):
    hours: int = Field(description="Hours with a price in the period.")
    missing_hours: int = Field(description="Hours in the period without a published price.")
    average: float
    median: float
    std: float
    p10: float
    p90: float
    min: PriceAt
    max: PriceAt
    peak_average: float | None = Field(
        description="Average of Mon–Fri 08:00–20:00 (the usual 'peak' product)."
    )
    offpeak_average: float | None
    negative_hours: int
    zero_hours: int


class TrendPoint(BaseModel):
    period_start: date  # the day, or the first day of the month
    average: float
    min: float
    max: float
    hours: int


class HourlyProfilePoint(BaseModel):
    hour: int  # local wall-clock hour 0–23
    average: float
    p10: float
    p90: float
    weekday_average: float | None
    weekend_average: float | None


class WeekdayProfilePoint(BaseModel):
    weekday: int  # 0 = Monday
    name: str
    average: float
    hours: int


class DayExtreme(BaseModel):
    date: date
    average: float
    min: float
    max: float


class PriceAnalysis(BaseModel):
    market: MarketInfo
    period: PeriodInfo
    summary: PriceSummary
    trend_resolution: Literal["day", "month"]
    trend: list[TrendPoint]
    hourly_profile: list[HourlyProfilePoint]
    weekday_profile: list[WeekdayProfilePoint]
    most_expensive_hours: list[PriceAt]
    cheapest_hours: list[PriceAt]
    most_expensive_days: list[DayExtreme]
    cheapest_days: list[DayExtreme]
    notes: list[str]


class MarketStats(BaseModel):
    code: str
    label: str
    average: float
    min: float
    max: float
    std: float
    negative_hours: int
    difference_vs_reference: float | None = Field(
        description="Average of (this market − reference market) over the common hours."
    )
    share_hours_below_reference: float | None = Field(
        description="Share of common hours in which this market was cheaper than the reference."
    )


class Correlation(BaseModel):
    a: str
    b: str
    r: float


class ComparisonTrendPoint(BaseModel):
    period_start: date
    values: dict[str, float | None]


class ComparisonProfilePoint(BaseModel):
    hour: int
    values: dict[str, float | None]


class MarketComparison(BaseModel):
    markets: list[MarketInfo]
    reference: str
    period: PeriodInfo
    common_hours: int = Field(description="Hours in which every selected market has a price.")
    stats: list[MarketStats]
    correlations: list[Correlation]
    trend_resolution: Literal["day", "month"]
    trend: list[ComparisonTrendPoint]
    hourly_profile: list[ComparisonProfilePoint]
    notes: list[str]


class LatestDay(BaseModel):
    date: date
    hours: int
    average: float
    min: PriceAt
    max: PriceAt
    previous_day_average: float | None
    change_vs_previous_day_pct: float | None
    previous_7_days_average: float | None
    change_vs_previous_7_days_pct: float | None
    hourly: list[PriceAt]


class MarketDayAverage(BaseModel):
    code: str
    label: str
    average: float | None
