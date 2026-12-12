from datetime import date, datetime

from pydantic import BaseModel, Field

from app.schemas.common import PeriodInfo


class PlantSummary(BaseModel):
    plant_id: str
    capacity_kw: float
    first_hour: datetime
    last_hour: datetime
    complete_days: int
    analysed: bool


class SolarDay(BaseModel):
    date: date
    yield_kwh_per_kwp: float = Field(
        description="Energy produced that day per kW of configured inverter capacity (kWh/kW)."
    )
    capacity_factor: float = Field(
        description="Average output / configured inverter capacity (0–1)."
    )


class SolarMonth(BaseModel):
    month: date
    average_daily_yield: float
    complete_days: int


class SolarHourPoint(BaseModel):
    hour: int
    average_kwh_per_kwp: float


class CapturePrice(BaseModel):
    market: str
    hours: int
    first_day: date = Field(description="First local day used (production and prices complete).")
    last_day: date = Field(description="Last local day used.")
    days: int = Field(description="Number of local days used.")
    baseload_average: float = Field(description="Plain average day-ahead price, same days.")
    capture_price: float = Field(description="Production-weighted average price.")
    capture_rate: float = Field(description="capture_price / baseload_average.")
    note: str


class SolarAnalysis(BaseModel):
    plant: PlantSummary
    period: PeriodInfo
    complete_days: int
    average_daily_yield: float | None
    capacity_factor: float | None
    total_kwh_per_kwp: float | None
    best_day: SolarDay | None
    worst_day: SolarDay | None
    same_period_last_year_average: float | None
    days: list[SolarDay]
    monthly: list[SolarMonth]
    hourly_profile: list[SolarHourPoint]
    capture: CapturePrice | None
    notes: list[str]


class PlantLatest(BaseModel):
    plant_id: str
    capacity_kw: float
    date: date | None
    yield_kwh_per_kwp: float | None


class SolarSnapshot(BaseModel):
    plant: PlantSummary
    latest_day: SolarDay | None
    last_7_days_average: float | None
    last_30_days_average: float | None
    same_30_days_last_year_average: float | None
    days: list[SolarDay]
    plants_latest: list[PlantLatest]
