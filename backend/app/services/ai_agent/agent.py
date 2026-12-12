"""The AI Energy Assistant: grounded answers about the market data.

Flow: classify the question → pick the market → collect facts from the deterministic context →
either ask the LLM (VEZILKA LiteLLM) to phrase an answer from those facts, or compose a
deterministic answer. The facts returned are always the deterministic ones, so the user can
check what an answer is based on.
"""

import logging
import time
from dataclasses import replace
from datetime import UTC, datetime

from app.data.store import DataStore
from app.schemas.assistant import AssistantAnswer, AssistantFact, Insight
from app.services.ai_agent.context import AssistantContext, Fact, build_context, context_payload
from app.services.ai_agent.fallback import compose_answer
from app.services.ai_agent.intents import (
    Intent,
    classify_intent,
    detect_language,
    primary_market,
)
from app.services.ai_agent.prompts import INSIGHT_QUESTION, SYSTEM_PROMPT, build_user_prompt
from app.services.ai_agent.providers import LLMProvider, LLMProviderError

logger = logging.getLogger(__name__)

# A failed LLM insight is retried after this many seconds; a successful one is kept.
INSIGHT_RETRY_SECONDS = 300

SUGGESTIONS: dict[Intent, list[str]] = {
    Intent.LATEST: [
        "Which hours are usually the cheapest?",
        "How does North Macedonia compare with its neighbours?",
    ],
    Intent.PATTERNS: [
        "Were there any unusual price spikes recently?",
        "What does the forecast say for the next days?",
    ],
    Intent.COMPARISON: [
        "Which hours are usually the cheapest?",
        "What was the latest day's price?",
    ],
    Intent.ANOMALIES: [
        "How does North Macedonia compare with its neighbours?",
        "What does the forecast say for the next days?",
    ],
    Intent.FORECAST: [
        "How reliable is the forecast?",
        "Were there any unusual price spikes recently?",
    ],
    Intent.SOLAR: [
        "When are prices lowest during the day?",
        "Where does the data come from?",
    ],
    Intent.DATA: [
        "What was the latest day's price?",
        "How much did the solar plants produce recently?",
    ],
    Intent.OVERVIEW: [
        "Which hours are usually the cheapest?",
        "Were there any unusual price spikes recently?",
    ],
}


def _facts(facts: list[Fact]) -> list[AssistantFact]:
    return [
        AssistantFact(label=f.label, value=f.value, basis=f.basis, source=f.source) for f in facts
    ]


class EnergyAssistant:
    def __init__(self, provider: LLMProvider | None) -> None:
        self._provider = provider

    def answer(self, store: DataStore, question: str, market: str | None) -> AssistantAnswer:
        intent = classify_intent(question)
        market_code = primary_market(question, market)
        ctx = build_context(store, market_code)
        text, mode, limitations = self._phrase(question, intent, ctx, detect_language(question))
        facts = ctx.facts_for(intent)
        return AssistantAnswer(
            question=question,
            intent=intent.value,
            market=ctx.market,
            mode=mode,
            model=self._provider.model if (self._provider and mode == "llm") else None,
            answer=text,
            facts=_facts(facts),
            limitations=limitations,
            suggestions=SUGGESTIONS[intent],
        )

    def insight(self, store: DataStore, market: str) -> Insight:
        key = ("insight", market)
        cached = store.cached(key)
        if cached is not None:
            created, insight = cached
            retry = insight.mode == "fallback" and self._provider is not None
            if not retry or time.monotonic() - created < INSIGHT_RETRY_SECONDS:
                return insight
        ctx = build_context(store, market)
        # The briefing's supporting facts (the overview facts) contain no solar facts, so the
        # model gets none to cite; the Dashboard shows the solar figures in their own section.
        briefing = replace(
            ctx, topics={intent: f for intent, f in ctx.topics.items() if intent != Intent.SOLAR}
        )
        text, mode, _ = self._phrase(INSIGHT_QUESTION, Intent.OVERVIEW, briefing)
        insight = Insight(
            market=ctx.market,
            mode=mode,
            model=self._provider.model if (self._provider and mode == "llm") else None,
            text=text,
            facts=_facts(ctx.facts_for(Intent.OVERVIEW)),
            generated_at=datetime.now(UTC),
        )
        store.cache(key, (time.monotonic(), insight))
        return insight

    def _phrase(
        self, question: str, intent: Intent, ctx: AssistantContext, language: str = "en"
    ) -> tuple[str, str, list[str]]:
        draft = compose_answer(intent, ctx, language)
        if self._provider is None:
            return (
                draft,
                "fallback",
                [
                    "No language model is configured, so this answer was composed "
                    "deterministically from the analytics results.",
                    *ctx.limitations,
                ],
            )
        try:
            text = self._provider.complete(
                SYSTEM_PROMPT, build_user_prompt(question, intent.value, context_payload(ctx))
            )
        except LLMProviderError as exc:
            logger.warning("LLM unavailable, using the deterministic answer: %s", exc)
            return (
                draft,
                "fallback",
                [
                    f"The language model could not be used ({exc}); this answer was composed "
                    "deterministically from the analytics results.",
                    *ctx.limitations,
                ],
            )
        return (
            text,
            "llm",
            [
                "Phrased by a language model from the facts listed below; check important "
                "numbers against them.",
                *ctx.limitations,
            ],
        )
