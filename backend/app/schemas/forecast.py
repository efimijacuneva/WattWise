from datetime import date, datetime

from pydantic import BaseModel, Field

from app.schemas.common import MarketInfo


class ForecastPoint(BaseModel):
    timestamp: datetime = Field(description="Local start of the hour.")
    forecast: float
    lower: float | None
    upper: float | None
    actual: float | None = Field(
        description="Published price for the hour, when the dataset has it (backtest view)."
    )


class HistoryPoint(BaseModel):
    timestamp: datetime
    price: float


class ForecastAccuracy(BaseModel):
    folds: int = Field(description="Number of past weeks the model was re-run on.")
    evaluated_hours: int
    mae: float
    rmse: float
    naive_mae: float = Field(description="MAE of 'same hour last week' on the same hours.")
    skill_vs_naive: float = Field(description="1 − MAE/naive MAE; positive = better than naive.")
    mae_by_day_ahead: list[float] = Field(description="MAE for day 1, 2, … of the horizon.")


class ForecastActualCheck(BaseModel):
    hours: int
    mae: float
    naive_mae: float | None


class PriceForecast(BaseModel):
    market: MarketInfo
    issued_at: datetime = Field(
        description="Local end of the last hour the model saw (the forecast origin)."
    )
    as_of: date = Field(description="First forecast day.")
    horizon_hours: int
    is_backtest: bool = Field(description="True when the forecast days have published prices.")
    model: str
    method: str
    interval_level: float | None
    history: list[HistoryPoint]
    points: list[ForecastPoint]
    accuracy: ForecastAccuracy | None
    actual_check: ForecastActualCheck | None
    limitations: list[str]
