from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import Basis


class AssistantQuestion(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    market: str | None = Field(
        default=None, description="Market to focus on when the question names none (default MK)."
    )


class AssistantFact(BaseModel):
    label: str
    value: str
    basis: Basis
    source: str = Field(description="Backend service that produced the fact.")


class AssistantAnswer(BaseModel):
    question: str
    intent: str
    market: str
    mode: Literal["llm", "fallback"]
    model: str | None = Field(description="Model that phrased the answer, if any.")
    answer: str
    facts: list[AssistantFact]
    limitations: list[str]
    suggestions: list[str]


class Insight(BaseModel):
    market: str
    mode: Literal["llm", "fallback"]
    model: str | None
    text: str
    facts: list[AssistantFact]
    generated_at: datetime
