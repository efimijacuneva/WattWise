from fastapi.testclient import TestClient


def test_health(client: TestClient) -> None:
    body = client.get("/api/health").json()
    assert body["status"] == "ok" and body["data"] == "loaded"
    assert body["llm_configured"] is False


def test_meta(client: TestClient) -> None:
    body = client.get("/api/meta").json()
    assert [m["code"] for m in body["markets"]] == ["MK", "RS", "BG", "GR", "HU", "RO"]
    assert body["default_market"] == "MK"
    assert [p["plant_id"] for p in body["plants"]] == ["plant_a"]
    assert body["llm_model"] is None


def test_dashboard(client: TestClient) -> None:
    response = client.get("/api/dashboard", params={"market": "mk"})
    assert response.status_code == 200
    body = response.json()
    assert body["market"]["code"] == "MK"
    assert body["latest_day"]["date"] == "2026-04-30"
    # The last UTC hour (2026-04-30 23:00Z) ends at 02:00 local time on 1 May.
    assert body["prices_end"].startswith("2026-05-01T02:00")
    assert len(body["markets_latest_day"]) == 6
    assert body["recent_period"]["days"] == 30
    assert body["recent_event_count"] >= 2
    assert body["solar"]["plant"]["plant_id"] == "plant_a"


def test_price_analysis_and_comparison(client: TestClient) -> None:
    analysis = client.get(
        "/api/prices/analysis", params={"market": "HU", "start": "2026-03-01", "end": "2026-03-31"}
    )
    assert analysis.status_code == 200
    body = analysis.json()
    assert body["period"]["days"] == 31
    assert body["summary"]["missing_hours"] == 6

    comparison = client.get("/api/prices/compare", params={"markets": "MK,HU,RS"})
    assert comparison.status_code == 200
    assert {s["code"] for s in comparison.json()["stats"]} == {"MK", "HU", "RS"}


def test_anomalies_forecast_solar_sources(client: TestClient) -> None:
    anomalies = client.get("/api/anomalies", params={"market": "MK"}).json()
    assert anomalies["events"] and anomalies["series"]

    forecast = client.get("/api/forecast", params={"market": "MK", "horizon_days": 2}).json()
    assert forecast["horizon_hours"] == 48 and forecast["accuracy"]["folds"] >= 4

    solar = client.get("/api/solar").json()
    assert solar["plant"]["plant_id"] == "plant_a" and solar["days"]

    sources = client.get("/api/sources").json()
    assert {s["id"] for s in sources["sources"]} == {"day-ahead-prices", "solarmagix"}
    assert all(s["data_type"] == "real" for s in sources["sources"])
    assert any("London" in s["name"] for s in sources["not_used"])
    assert sources["cleaning"]


def test_assistant_and_insight(client: TestClient) -> None:
    answer = client.post("/api/assistant/ask", json={"question": "Compare MK with Hungary"})
    assert answer.status_code == 200
    body = answer.json()
    assert body["intent"] == "comparison" and body["mode"] == "fallback" and body["facts"]

    insight = client.get("/api/insight", params={"market": "RS"}).json()
    assert insight["market"] == "RS" and insight["text"]


def test_errors_use_the_envelope(client: TestClient) -> None:
    unknown = client.get("/api/prices/analysis", params={"market": "XX"})
    assert unknown.status_code == 422 and unknown.json()["error"]["code"] == "invalid_request"

    empty = client.get(
        "/api/prices/analysis", params={"market": "MK", "start": "2020-01-01", "end": "2020-01-31"}
    )
    assert empty.status_code == 422 and empty.json()["error"]["code"] == "insufficient_data"

    bad_date = client.get("/api/prices/analysis", params={"start": "yesterday"})
    assert bad_date.json()["error"]["code"] == "request_validation_error"

    too_short = client.post("/api/assistant/ask", json={"question": "?"})
    assert too_short.status_code == 422

    missing = client.get("/api/does-not-exist")
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "not_found"
