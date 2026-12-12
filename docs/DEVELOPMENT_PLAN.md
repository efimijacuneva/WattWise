# Limitations and next steps

## Status

**Complete for the hackathon demo:**
- Dashboard
- Price Analysis: overview, patterns, comparison and unusual events
- Forecasting, including the backtest view
- AI Energy Assistant: LLM via VEZILKA LiteLLM, or the deterministic fallback
- Data Sources

The backend tests, lint, type check and production build all pass.

## Known limitations

### Data

- **Historical only.** Prices end on 26 Nov 2026 and the last complete solar day is 6 Dec 2026.
  Nothing is live, and the app says so on every page.
- **The SolarMagix licence is not explicit.** No licence or redistribution terms are stated,
  so the public repository does not contain the SolarMagix files; they are downloaded from the
  FINKI repository with `backend/scripts/prepare_finki_data.py`. A public deployment of the app
  still shows values derived from them (daily yields, capture price): confirm the terms with the
  organisers first.
- **Plant locations are masked.** The night-time rule uses one approximate position for North
  Macedonia (41.6° N, 21.7° E), with a −0.5° elevation margin.
- **MK prices start in May 2023,** so MK has a shorter history than its neighbours.

### Analysis

- **The forecast only sees past prices.** It has no weather, demand, fuel, hydro, outages or
  holidays, so it cannot anticipate spikes. Its typical error (MAE) for MK is about 50 EUR/MWh.
  That is around 10–15% better than repeating last week.
- **Unusual events are statistical.** They mark distance from the recent weekday-hour pattern,
  not market failures. The data does not show causes.
- **The capture price is not revenue.** It ignores contracts, feed-in tariffs and balancing
  costs.

### AI assistant

- Topic routing uses keyword rules. Without an LLM, an off-topic question gets the market
  overview.
- Without an LLM, questions in Cyrillic get Macedonian answers for the solar, unusual-events and
  market-comparison topics; the other topics are answered in English.
- With an LLM, the answer depends on the configured model. Numbers come only from the supplied
  facts, but wording quality varies by model.

### Deployment

- There is no authentication in the app. This is a single-user demo, and all endpoints are
  read-only except `POST /assistant/ask`. On FINKI RepoRun, `stack.yml` sets team access, so
  only signed-in team members can open the app; it is not public.
- The whole dataset is held in memory. The backend container uses about 200 MB, and about
  325 MB with 8 simultaneous users (limit 1 GB).
- The LLM gateway serves one request at a time. Simultaneous questions queue, and after 30 s in
  the queue an answer uses the deterministic fallback.

## Next steps, in priority order

1. Add an Open-Meteo weather forecast and a solar production forecast. The FINKI repository
   already has the weather data.
2. Add holiday and weather features to the price forecast, and compare against a gradient-boosting
   baseline using the same backtest.
3. Add MEPSO imbalance prices to estimate the cost of solar forecast errors.
4. Add a scheduled refresh of the bundle from new FINKI commits, with the checksums recorded.
