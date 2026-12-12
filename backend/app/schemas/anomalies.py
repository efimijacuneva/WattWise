from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import MarketInfo, PeriodInfo


class RegionalMove(BaseModel):
    code: str
    label: str
    deviation_pct: float | None = Field(
        description="Average deviation of that market from ITS OWN usual level in the same hours."
    )


class AnomalyEvent(BaseModel):
    id: str
    market: str
    start: datetime = Field(description="Local start of the first unusual hour.")
    end: datetime = Field(description="Local END of the last unusual hour.")
    hours: int = Field(description="Number of unusual hours in the event.")
    direction: Literal["spike", "drop"]
    severity: Literal["low", "medium", "high"]
    peak_timestamp: datetime
    peak_price: float
    expected_price: float = Field(description="Usual price for the peak hour (baseline).")
    deviation: float = Field(description="Peak price minus usual price, EUR/MWh.")
    deviation_pct: float | None
    z_score: float = Field(description="Peak deviation in units of the typical recent variation.")
    scope: Literal["regional", "local", "unknown"]
    regional_moves: list[RegionalMove]
    explanation: str


class AnomalyPoint(BaseModel):
    timestamp: datetime
    price: float
    expected: float | None
    flagged: bool


class AnomalyReport(BaseModel):
    market: MarketInfo
    period: PeriodInfo
    evaluated_hours: int
    unusual_hours: int
    events: list[AnomalyEvent]
    series: list[AnomalyPoint] | None = Field(
        description="Hourly prices with the baseline, for periods of up to 62 days."
    )
    methodology: str
    disclaimer: str
