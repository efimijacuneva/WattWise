from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class CoverageRow(BaseModel):
    series: str
    label: str
    first_hour: datetime
    last_hour: datetime
    hours_with_value: int
    missing_hours: int
    note: str | None = None


class CleaningRule(BaseModel):
    dataset: str
    series: str
    rule: str
    affected_hours: int


class DataSource(BaseModel):
    id: str
    name: str
    data_type: Literal["real", "synthetic", "estimated"]
    provider: str
    distributed_by: str
    dataset_url: str
    original_source_url: str
    license: str
    attribution: str
    citation: str | None
    unit: str
    resolution: str
    time_zone: str
    used_for: list[str]
    files: list[str]
    coverage: list[CoverageRow]
    notes: list[str]


class UnusedSource(BaseModel):
    name: str
    url: str
    reason: str


class Provenance(BaseModel):
    repository: str | None
    commit: str | None
    prepared_at: str | None


class SourcesResponse(BaseModel):
    sources: list[DataSource]
    not_used: list[UnusedSource]
    cleaning: list[CleaningRule]
    provenance: Provenance
    conventions: list[str]
    derived_values: list[str]
