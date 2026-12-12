# Architecture

WattWise is two containers. The browser only talks to nginx (same origin):

```
browser ──► nginx (frontend container: built React app, proxies /api) ──► FastAPI (backend container)
                                                                              │
                                                     data/finki/*.csv.gz ─────┘  read once into memory
```

- **Data in the image.** Locally without Docker the backend reads `data/finki/`. The Docker image
  instead downloads the dataset at build time from the pinned FINKI commit, checks the sha256
  checksums and reads it from `/opt/wattwise/data/finki`. Nothing is written at runtime.
- **Deployment.** `docker-compose.yml` follows the FINKI RepoRun Compose policy (CPU and memory
  limits, no published ports); `docker-compose.local.yml` adds host ports and test tools for
  local work; `stack.yml` routes RepoRun's primary endpoint to nginx on port 80 with team
  access.
- **No database.** The prepared FINKI bundle is about 1.8 MB compressed and read-only. It is
  loaded into pandas when the backend starts (`app/data/store.py`), cleaned once, and kept in
  memory. Results of expensive calculations are memoised per store (`DataStore.memo`).
- **Backend:** FastAPI, Pydantic v2, pandas and numpy. Routes are thin. All logic lives in
  `app/services/`, as plain functions of the store that are easy to test.
- **Frontend:** React 18, TypeScript, Vite, Tailwind v4, Recharts and TanStack Query. The
  dataset is static, so query results never go stale while the page is open.
- **LLM:** optional. The VEZILKA LiteLLM gateway is called over its OpenAI-compatible Chat
  Completions API with `httpx`. No AI framework is used.

## Backend layout

| Module | Responsibility |
|---|---|
| `core/config.py` | Settings from environment variables. The API key is a `SecretStr`. |
| `core/errors.py` | Error types and the `{"error": {code, message, details}}` envelope |
| `data/markets.py` | The six markets (code, country, exchange) |
| `data/cleaning.py` | Cleaning rules for prices and PV, each reporting the hours it affected |
| `data/store.py` | Loading the bundle, hourly local-time series, coverage, the plant list |
| `services/periods.py` | Turning `start` / `end` into a period clipped to the data |
| `services/prices.py` | Summary statistics, trend, hourly and weekday profiles, extremes, comparison, latest day |
| `services/anomalies.py` | Unusual-price detection, events, regional context, explanations |
| `services/forecasting.py` | Forecast model, rolling backtest, empirical range |
| `services/solar.py` | Daily yields, monthly profile, snapshot, capture price |
| `services/dashboard.py` | Assembles the dashboard from the services above |
| `services/sources.py` | Data Sources page content: licences, coverage, cleaning log, provenance |
| `services/ai_agent/` | Intents, grounded context, prompts, provider, deterministic fallback |

## Conventions

- **Time.** Timestamps are stored in UTC, at the start of the interval. Analysis runs on an
  hourly index in Europe/Skopje local time. Markets are aligned by UTC instant, including the EET
  markets (BG, GR, RO). Local days have 23 or 25 hours on daylight-saving days. The API returns
  ISO timestamps with the offset. The frontend displays their wall-clock part, whatever the
  viewer's own time zone. Charts place points by true instant, so DST days are not distorted.
- **Missing is not zero.** Missing hours stay `NaN`. They are never interpolated, and they are
  counted and reported. The one exception: a blank solar hour with the sun below the horizon
  (computed solar elevation) is set to 0; missing daylight hours stay unknown.
- **Measured, calculated, estimated.** Every KPI, and every fact the assistant uses, carries one
  of these labels.
- **Relative periods count back from the last day in the data, not from today**, because the
  data is historical.
- **Errors.** `invalid_request` (422), `insufficient_data` (422, shown as guidance in the UI),
  `not_found` (404), `data_unavailable` (503) and `internal_error` (500, no internals leaked).

## Methods

### Price statistics

- Average, median, standard deviation, and 10th / 90th percentiles over the hours with a price.
- Peak is Mon–Fri 08:00–20:00 local time; everything else is off-peak.
- Trend resolution: daily up to 400 days, monthly beyond that. Each point carries the min and max
  hour.
- Extremes are the five most expensive and cheapest hours and days.
- Market comparison uses only the hours in which every selected market has a price (at least 24
  are required). It reports differences against the reference market, the share of hours in
  which each market is cheaper, and Pearson correlation of hourly prices.

### Unusual price events (`services/anomalies.py`)

- **Usual price:** the median of the same weekday and hour over the previous 4 weeks (at least 2
  of them present).
- **Scale:** the rolling 14-day standard deviation of the difference from the usual price,
  lagged by one hour. Its floor is the larger of 10% of the usual price and 5 EUR/MWh.
- **An hour is unusual** when |z| ≥ 3.5 **and** |deviation| ≥ max(30 EUR/MWh, 30% of the usual
  price).
- **Events:** unusual hours of the same local day and direction form one event. Severity follows
  the peak |z|: ≥ 6 high, ≥ 4.5 medium, otherwise low.
- **Regional context:** each other market's deviation from its own usual price over the same
  hours. The event counts as *regional* when at least half of them moved the same way by at
  least 15%.
- **Wording:** every explanation says that unusual does not mean wrong, and that the data does
  not show the cause.

### Forecast (`services/forecasting.py`)

**Model: "blended seasonal profile".**
- (a) The weekday × hour median over the last 4 weeks, shifted to the level of the last 7 days.
- (b) The hour-of-day median over the last 7 days.
- The forecast is the average of the two.

The model was chosen because it beat the seasonal-naive benchmark ("same hour last week") on 26
past weeks of MEMO, HUPX and SEEPEX prices.

**Accuracy and range.**
- Accuracy comes from a rolling-origin backtest over 8 weekly folds before the forecast start.
  Each fold uses only the data available at that time.
- The result is the MAE (overall and by day ahead), RMSE, the benchmark MAE and the skill score.
- The 80% range is the 10th–90th percentile of the backtest errors, per day ahead. When a day has
  fewer than 100 errors, all days are pooled.

**Horizon and start day.**
- The horizon is 1–7 days.
- By default the forecast starts on the first whole local day after the data ends.
- With `as_of` it starts on an earlier day and shows the published prices next to the forecast.

### Solar (`services/solar.py`)

- **Daily yield** is the sum of the measured hourly kWh/kW (kWh per kW of configured inverter
  capacity) over *complete* local days only.
- **Plants** need at least 28 complete days to be analysed. `plant_04` is listed but not
  analysed.
- **Capture price (estimated):**
  - the MK day-ahead price weighted by the plant's hourly production
  - computed over whole days on which both datasets are complete
  - compared with the plain average price of those days
  - the response reports the days actually used (`first_day`, `last_day`, `days`, `hours`);
    the Dashboard shows them, because the price data ends before the solar data
  - It is not revenue: contracts, feed-in tariffs and balancing costs are not in the data.

### AI Energy Assistant (`services/ai_agent/`)

1. `intents.py` sends the question to one topic using transparent keyword rules: data, solar,
   anomalies, forecast, comparison, patterns, latest or overview. It works in English and in
   Macedonian, in Cyrillic or Latin script. It also detects the markets that are mentioned.
2. `context.py` computes the facts for that topic with the deterministic services. Each fact has
   a label, value, basis and source.
3. With an LLM configured, `prompts.py` sends the facts as JSON (labels, values and basis, no
   raw data), with the date range of each data source (`data_coverage`): prices and solar
   production end on different dates. The system prompt tells the model:
   - use no other numbers
   - say that the data is historical, with each source's own end date
   - give solar yields in kWh per kW of configured inverter capacity, never kWp
   - do not call unusual prices problems
   - answer in the language of the question, in under ~170 words
4. `providers.py` makes the call: Bearer authentication, a timeout, and stripping of `<think>`
   blocks. The gateway serves a model one request at a time and answers a concurrent request
   with HTTP 429, so calls are queued (each waits up to 30 s for its turn) and a 429 is retried
   after 2 s and 5 s. Any failure falls back to `fallback.py`, which composes the answer from the same facts.
   For a question written in Cyrillic, the fallback answers in Macedonian (`fallback_mk.py`) for
   the solar, anomalies and comparison topics, and in English for the others.
5. The response always includes the deterministic facts, the limitations and follow-up
   questions, so every answer can be checked.

The dashboard briefing uses the same path, without the solar facts: its supporting facts are
the overview facts, which contain none, and the Dashboard shows solar in its own section. It is
cached per market, and a fallback briefing is retried after 5 minutes.

## Frontend

- `layouts/AppLayout.tsx` holds:
  - the sidebar, with exactly 5 pages
  - the market selector, persisted in `localStorage`
  - the "Historical data · … prices to …" status
  - the API status and AI mode
- Pages: `DashboardPage`, `PriceAnalysisPage` (tabs `?tab=overview|patterns|compare|events`;
  `&day=YYYY-MM-DD` opens an event), `ForecastPage`, `AssistantPage`, `SourcesPage`.
- Charts follow one set of rules:
  - a legend for every series
  - a table view for every chart
  - 2 px lines and light bands
  - one y-axis, never dual axes
  - fixed colours per market
  - reserved status colours for severity, always with an icon and a label

## Testing

- `backend/tests/` uses small synthetic fixtures, built in `conftest.py` as test inputs only.
  They cover:
  - cleaning
  - statistics, comparison and the latest day
  - anomalies, forecast and solar
  - the assistant, with a mocked HTTP transport, including a check that the API key never leaks
  - every API route
- `test_bundle.py` checks the real data: coverage and expected cleaning counts. It is skipped
  unless all three dataset files are present (the SolarMagix files are downloaded separately;
  the Docker image contains them).
- Tests make no network calls and never call a live LLM.
