import json
import threading
import time

import httpx
import pytest

from app.core.config import Settings
from app.data.markets import MARKETS
from app.data.store import DataStore
from app.services.ai_agent.agent import EnergyAssistant
from app.services.ai_agent.context import build_context, context_payload
from app.services.ai_agent.intents import (
    Intent,
    classify_intent,
    detect_language,
    detect_markets,
    primary_market,
)
from app.services.ai_agent.providers import (
    OpenAICompatibleProvider,
    build_provider,
    clean_completion,
)

SECRET = "sk-test-secret-value"


@pytest.mark.parametrize(
    ("question", "intent"),
    [
        ("What happened on the latest day?", Intent.LATEST),
        ("Which hours are the cheapest?", Intent.PATTERNS),
        ("When is electricity most expensive?", Intent.PATTERNS),
        ("Compare North Macedonia with Hungary", Intent.COMPARISON),
        ("Serbia vs Greece last month", Intent.COMPARISON),
        ("Were there any unusual spikes?", Intent.ANOMALIES),
        ("What is the forecast for next week?", Intent.FORECAST),
        ("How much did the solar plants produce?", Intent.SOLAR),
        ("Where does the data come from?", Intent.DATA),
        ("Која е најевтината цена?", Intent.PATTERNS),
        ("Kolku e cenata na struja vchera vo Srbija?", Intent.LATEST),
        ("Koja e prognozata za sledniot den?", Intent.FORECAST),
        ("Tell me something", Intent.OVERVIEW),
    ],
)
def test_intent_classification(question: str, intent: Intent) -> None:
    assert classify_intent(question) == intent


# The "Try asking" examples on the AI Energy Assistant page (frontend/src/pages/AssistantPage.tsx),
# with the topic whose facts answer each one and the language of the question.
EXAMPLE_QUESTIONS = [
    ("Колкаво беше производството на соларните централи во последниот период?", Intent.SOLAR, "mk"),
    (
        "Колкава беше проценетата пазарна вредност на произведената соларна енергија?",
        Intent.SOLAR,
        "mk",
    ),
    ("Дали имаше невообичаени скокови на цените на електричната енергија?", Intent.ANOMALIES, "mk"),
    (
        "Како се споредуваат цените на електричната енергија во Северна Македонија со соседните "
        "земји?",
        Intent.COMPARISON,
        "mk",
    ),
    ("What does the price forecast say for the next days?", Intent.FORECAST, "en"),
]

# Earlier example questions, still checked so that their routing does not regress.
EARLIER_EXAMPLE_QUESTIONS = [
    ("How much did the solar plants produce recently?", Intent.SOLAR),
    ("What was solar output worth at day-ahead prices?", Intent.SOLAR),
    ("Were there any unusual price spikes recently?", Intent.ANOMALIES),
    ("What does the price forecast say for the next days?", Intent.FORECAST),
    ("How does North Macedonia compare with its neighbours?", Intent.COMPARISON),
    ("Where does the data come from?", Intent.DATA),
    ("Кога е струјата најевтина во денот?", Intent.PATTERNS),
]


def _has_cyrillic(text: str) -> bool:
    return any("\u0400" <= char <= "\u04ff" for char in text)


@pytest.mark.parametrize(
    ("question", "intent"),
    [(q, intent) for q, intent, _ in EXAMPLE_QUESTIONS] + EARLIER_EXAMPLE_QUESTIONS,
)
def test_example_questions_are_answered_from_their_topic(
    store: DataStore, question: str, intent: Intent
) -> None:
    assert classify_intent(question) == intent
    answer = EnergyAssistant(None).answer(store, question, "MK")
    assert answer.mode == "fallback" and answer.answer.strip()
    assert answer.facts, question


@pytest.mark.parametrize(("question", "intent", "language"), EXAMPLE_QUESTIONS)
def test_example_fallback_answers_are_in_the_language_of_the_question(
    store: DataStore, question: str, intent: Intent, language: str
) -> None:
    assert detect_language(question) == language
    answer = EnergyAssistant(None).answer(store, question, "MK")
    assert answer.intent == intent.value and answer.market == "MK"
    if language == "mk":
        # Macedonian prose; only codes, units and plant ids stay in Latin script.
        letters = [c for c in answer.answer if c.isalpha()]
        cyrillic = sum(1 for c in letters if _has_cyrillic(c))
        assert cyrillic / len(letters) > 0.6, answer.answer
    else:
        assert not _has_cyrillic(answer.answer), answer.answer


def test_macedonian_fallback_uses_the_same_numbers_as_the_facts(store: DataStore) -> None:
    solar = EnergyAssistant(None).answer(store, EXAMPLE_QUESTIONS[1][0], "MK")
    capture = next(f for f in solar.facts if f.label.startswith("Solar capture price"))
    capture_price = capture.value.split(" vs ")[0]
    assert capture_price in solar.answer
    comparison = EnergyAssistant(None).answer(store, EXAMPLE_QUESTIONS[3][0], "MK")
    reference = comparison.facts[0].value
    assert reference in comparison.answer
    assert "Северна Македонија (MK)" in comparison.answer


def test_language_detection() -> None:
    assert detect_language("Која е најевтината цена?") == "mk"
    assert detect_language("Which hours are the cheapest?") == "en"
    assert detect_language("Kolku e cenata vchera?") == "en"


def test_market_detection() -> None:
    assert detect_markets("How did HUPX compare with Serbia?") == ["HU", "RS"]
    assert detect_markets("Prices in Macedonia") == ["MK"]
    assert detect_markets("Cenata vo Srbija i Bugarija") == ["RS", "BG"]
    assert detect_markets("Цената во Грција") == ["GR"]
    assert primary_market("Prices in Greece?", "MK") == "GR"
    assert primary_market("Cheapest hours?", None) == "MK"
    assert primary_market("Cheapest hours?", "ro") == "RO"


def test_fallback_answer_is_grounded_in_the_facts(store: DataStore) -> None:
    answer = EnergyAssistant(None).answer(store, "Which hours are the cheapest?", None)
    assert answer.mode == "fallback" and answer.model is None
    assert answer.intent == "patterns" and answer.market == "MK"
    assert answer.facts and all(f.source for f in answer.facts)
    cheapest_fact = next(f for f in answer.facts if f.label.startswith("Cheapest hours"))
    first_hour = cheapest_fact.value.split(" ")[0]
    assert first_hour in answer.answer
    assert any("Historical data" in note for note in answer.limitations)
    assert answer.suggestions


def test_fallback_answers_for_every_intent(store: DataStore) -> None:
    assistant = EnergyAssistant(None)
    for question in (
        "latest day?",
        "cheapest hours?",
        "compare with Hungary",
        "unusual spikes?",
        "forecast?",
        "solar production?",
        "data source?",
        "hello there",
    ):
        answer = assistant.answer(store, question, "MK")
        assert answer.answer.strip(), question


def _provider(handler, **kwargs) -> OpenAICompatibleProvider:
    return OpenAICompatibleProvider(
        base_url="https://gateway.example/v1",
        model="qwen-test",
        api_key=SECRET,
        transport=httpx.MockTransport(handler),
        **kwargs,
    )


def test_llm_answer_uses_context_and_bearer_token(store: DataStore) -> None:
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers.get("authorization")
        seen["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "<think>draft</think>Prices were 1.0."}}]},
        )

    answer = EnergyAssistant(_provider(handler)).answer(store, "What was the latest price?", None)

    assert seen["url"] == "https://gateway.example/v1/chat/completions"
    assert seen["auth"] == f"Bearer {SECRET}"
    assert seen["body"]["model"] == "qwen-test"
    user_prompt = seen["body"]["messages"][1]["content"]
    assert "Context (JSON)" in user_prompt and "latest" in user_prompt
    assert answer.mode == "llm" and answer.model == "qwen-test"
    assert answer.answer == "Prices were 1.0."
    assert SECRET not in answer.model_dump_json()


def test_llm_failure_falls_back_without_leaking_the_key(store: DataStore) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "bad key"})

    answer = EnergyAssistant(_provider(handler)).answer(store, "forecast?", None)
    assert answer.mode == "fallback"
    assert "HTTP 401" in answer.limitations[0]
    assert SECRET not in answer.model_dump_json()


def test_rate_limited_request_is_retried(store: DataStore) -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(429, json={"error": "model busy"})
        return httpx.Response(200, json={"choices": [{"message": {"content": "Retried."}}]})

    provider = _provider(handler, retry_delays=(0.0, 0.0))
    answer = EnergyAssistant(provider).answer(store, "forecast?", None)
    assert answer.mode == "llm" and answer.answer == "Retried."
    assert calls["n"] == 2


def test_persistent_rate_limit_falls_back(store: DataStore) -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(429, json={"error": "model busy"})

    provider = _provider(handler, retry_delays=(0.0, 0.0))
    answer = EnergyAssistant(provider).answer(store, "forecast?", None)
    assert answer.mode == "fallback" and answer.answer.strip()
    assert "HTTP 429" in answer.limitations[0]
    assert calls["n"] == 3  # the first try and two retries


def test_gateway_calls_are_serialised() -> None:
    # The gateway serves a model one request at a time, so concurrent questions must queue.
    state = {"active": 0, "max": 0}
    guard = threading.Lock()

    def handler(request: httpx.Request) -> httpx.Response:
        with guard:
            state["active"] += 1
            state["max"] = max(state["max"], state["active"])
        time.sleep(0.05)
        with guard:
            state["active"] -= 1
        return httpx.Response(200, json={"choices": [{"message": {"content": "Ok."}}]})

    provider = _provider(handler)
    threads = [threading.Thread(target=provider.complete, args=("s", "u")) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert state["max"] == 1


def test_insight_is_cached(store: DataStore) -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(200, json={"choices": [{"message": {"content": "Briefing."}}]})

    assistant = EnergyAssistant(_provider(handler))
    first = assistant.insight(store, "MK")
    second = assistant.insight(store, "MK")
    assert first.text == second.text == "Briefing."
    assert calls["n"] == 1


def test_context_has_a_date_range_per_data_source(store: DataStore) -> None:
    ctx = build_context(store, "MK")
    payload = context_payload(ctx)
    assert "data_ends" not in payload
    coverage = payload["data_coverage"]
    assert set(coverage) == {"day_ahead_prices", "solar_production"}
    assert "2026-04-30" in coverage["solar_production"]  # last complete solar day
    assert "2026-05-01" in coverage["day_ahead_prices"]  # last price hour, local time
    assert all(MARKETS[code].label in coverage["day_ahead_prices"] for code in store.prices)
    limitation = next(n for n in ctx.limitations if n.startswith("Historical data"))
    assert "day-ahead prices end on" in limitation and "solar production on" in limitation


def test_solar_facts_use_accurate_terms_and_basis(store: DataStore) -> None:
    payload = context_payload(build_context(store, "MK"))
    solar = payload["facts"]["solar"]
    text = json.dumps(solar)
    assert "kWp" not in text and "installed" not in text
    yields = [f for f in solar if "daily yield" in f["label"]]
    assert yields and all(f["basis"] == "calculated" for f in yields)
    assert all("calculated from measured hourly production" in f["label"] for f in yields)
    assert all(f["value"].endswith("kWh/kW") for f in yields)
    capacity = next(f for f in solar if "configured inverter capacity" in f["label"])
    assert capacity["value"].startswith("1,000 kW")
    data_text = json.dumps(payload["facts"]["data"])
    assert "database export" in data_text and "not used" in data_text
    fallback = EnergyAssistant(None).answer(store, "solar production?", "MK").answer
    assert "kWp" not in fallback and "kWh per kW" in fallback


def test_comparison_facts_include_the_reference_average(store: DataStore) -> None:
    ctx = build_context(store, "MK")
    comparison = ctx.numbers["comparison"]
    reference = next(s for s in comparison.stats if s.code == "MK")
    first = ctx.topics[Intent.COMPARISON][0]
    assert f"{comparison.common_hours} hours common to all markets" in first.label
    assert first.value == f"{reference.average:,.2f} EUR/MWh"


def test_insight_gets_no_solar_facts(store: DataStore) -> None:
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["prompt"] = json.loads(request.content)["messages"][1]["content"]
        return httpx.Response(200, json={"choices": [{"message": {"content": "Briefing."}}]})

    insight = EnergyAssistant(_provider(handler)).insight(store, "MK")
    context = json.loads(seen["prompt"].split("Context (JSON):\n", 1)[1])
    assert "solar" not in context["facts"]
    assert "solar" not in seen["prompt"].split("Context (JSON):", 1)[0].lower()
    assert not any("yield" in f.label for f in insight.facts)
    # The shared, memoised context is not changed by the briefing.
    assert build_context(store, "MK").topics[Intent.SOLAR]


def test_clean_completion_strips_reasoning() -> None:
    assert clean_completion("<think>\nsteps\n</think>\n\nAnswer") == "Answer"
    assert clean_completion("steps</think>Answer") == "Answer"
    assert clean_completion("Plain") == "Plain"


def test_provider_needs_key_and_model() -> None:
    assert build_provider(Settings(litellm_api_key="", qwen_model="")) is None
    assert build_provider(Settings(litellm_api_key="k", qwen_model="")) is None
    provider = build_provider(Settings(litellm_api_key="k", qwen_model="qwen"))
    assert provider is not None and provider.model == "qwen"
