# WattWise

**Solar energy and electricity-market intelligence for North Macedonia and its neighbours.**

WattWise connects real hourly production of solar plants in North Macedonia with real
day-ahead electricity prices. It shows what the plants produced, what that energy was worth at
market prices and how prices behave: trends, daily and weekly patterns, market comparison,
unusual price events and a short-term price forecast. An AI Energy Assistant answers questions
about all of it in English or Macedonian, using only numbers the backend has calculated.

Built for the **VEZILKA AJ HACK 2026** hackathon on the
[FINKI Energy Time Series](https://github.com/eftim-magix/finki-time-series-datasets).

> **Highlights**
> - **Real data only:** Ember / ENTSO-E day-ahead prices for six markets and SolarMagix PV
>   production. There is no synthetic data in the app.
> - **Every number is computed by the backend** and labelled *measured*, *calculated* or
>   *estimated*.
> - **Grounded AI:** a Qwen model on the VEZILKA LiteLLM gateway phrases answers from the
>   backend's facts. Without it, the assistant answers deterministically from the same facts.
> - **Historical, not live:** prices end on 26 Nov 2026; the last complete solar day is
>   6 Dec 2026. The app says so on every page.

## Contents

- [Problem and motivation](#problem-and-motivation)
- [Main features](#main-features)
- [Screenshots](#screenshots)
- [Technology stack](#technology-stack)
- [Architecture overview](#architecture-overview)
- [How the AI assistant works](#how-the-ai-assistant-works)
- [VEZILKA Qwen integration](#vezilka-qwen-integration)
- [Data sources and their limitations](#data-sources-and-their-limitations)
- [Forecasting methodology and backtest results](#forecasting-methodology-and-backtest-results)
- [Installation](#installation)
- [Environment variables](#environment-variables)
- [Running with Docker Compose](#running-with-docker-compose)
- [Running the tests](#running-the-tests)
- [Deploying on FINKI RepoRun](#deploying-on-finki-reporun)
- [Project structure](#project-structure)
- [API overview](#api-overview)
- [Known limitations](#known-limitations)
- [Future improvements](#future-improvements)
- [Data attribution and licences](#data-attribution-and-licences)

## Problem and motivation

Solar capacity in North Macedonia and the wider region is growing, and day-ahead prices
typically dip at midday, when solar output is high, and peak in the evening. A solar plant owner or energy
analyst therefore needs more than a production chart:

- How much did the plants produce, and what was that energy worth at the market price?
- When during the day is electricity cheap or expensive, and how does North Macedonia compare
  with Serbia, Bulgaria, Greece, Hungary and Romania?
- Was a price spike unusual, and was it local or regional?
- What do prices look like for the next few days?

The answers are spread across different datasets, units and time zones. WattWise brings them
together in one place, and every answer can be checked: each number states its basis and its
source, and the AI assistant may only use numbers the backend has computed.

## Main features

| Page | What it shows |
|---|---|
| **Dashboard** | The latest day's prices: average, change vs the previous day and the previous 7 days, cheapest and most expensive hour, the hourly curve and the regional prices for the same day. Also a 90-day trend, the typical daily profile, recent unusual events, solar indicators (daily yield, capacity factor, estimated capture price) and a short AI briefing. |
| **Price Analysis** | Four tabs, for any period from 7 days to the full history. **Overview:** average, median, min and max, peak vs off-peak, volatility, negative and missing hours, trend, highest- and lowest-price hours and days. **Patterns:** price by hour of day, weekday vs weekend, day of week. **Compare markets:** markets compared on identical hours, with differences, share of cheaper hours and correlation. **Unusual events:** what happened, when, how far from the usual price and whether neighbouring markets moved too. |
| **Forecasting** | An hourly price forecast for 1–7 days after the data ends, with an empirical 80% range, the model's backtest accuracy against a "same hour last week" benchmark and its error by day ahead. "Check a past week" puts a forecast next to the prices that were actually published. |
| **AI Energy Assistant** | Questions about prices, patterns, unusual events, the forecast, solar production or the data, in English or Macedonian (Cyrillic or Latin script). Clickable example questions. Each answer shows the facts it is based on, with their basis, its limitations and follow-up questions. |
| **Data Sources** | For every dataset: provider, licence, attribution and citation, coverage per series, every cleaning rule with the number of affected hours, the datasets considered but not used, and the exact data commit. |

Every chart has a table view. Loading, empty and error states are handled, and the layout works
on mobile.

## Screenshots

No screenshots are included in the repository yet.

<!-- TODO: add real screenshots of the running app, e.g. docs/screenshots/dashboard.png, and
reference them here: ![Dashboard](docs/screenshots/dashboard.png) -->

## Technology stack

| Layer | Technologies |
|---|---|
| Backend | Python 3.12, FastAPI, Pydantic v2, pydantic-settings, pandas, NumPy, httpx, Uvicorn |
| Frontend | React 18, TypeScript, Vite 6, Tailwind CSS v4, Recharts, TanStack Query, React Router, lucide-react |
| AI | VEZILKA LiteLLM gateway (OpenAI-compatible Chat Completions API), Qwen model `qwen4-7`, called with `httpx`; no AI framework |
| Serving | nginx (static frontend and `/api` reverse proxy), Docker Compose |
| Quality | pytest, Ruff (lint and format), TypeScript compiler (`tsc --noEmit`) |

There is no database: the dataset is a few MB and is held in memory.

## Architecture overview

```mermaid
flowchart LR
    browser[Browser] --> nginx["nginx<br/>built React app"]
    nginx -- "/api (same origin)" --> api["FastAPI backend"]
    files[("FINKI dataset files<br/>(in the backend image)")] -- "loaded and cleaned once at startup" --> store["In-memory DataStore<br/>(pandas)"]
    api --> store
    api -. "optional: facts only, never raw data" .-> llm["VEZILKA LiteLLM gateway<br/>Qwen qwen4-7"]
```

- **Two containers.** The browser only talks to nginx. nginx serves the built React app and
  proxies `/api` to the backend, so the browser never needs CORS or any credentials.
- **Data in the image.** The backend image downloads the FINKI dataset files at build time from a
  pinned commit and verifies their sha256 checksums (`backend/Dockerfile`). Nothing is written at
  runtime, so the app needs no database and no persistent volume.
- **Backend.** Routes are thin. All logic is in `backend/app/services/` as plain functions of
  the in-memory store: price statistics, market comparison, unusual-event detection,
  forecasting, solar analytics, the dashboard and the data-sources page. Expensive results are
  memoised per store.
- **Cleaning at load time.** Cleaning rules run once when the data loads, and each rule reports
  how many hours it affected; the Data Sources page lists them. Missing values are never
  interpolated.
- **Time.** Data is stored in UTC. Analysis uses local time in North Macedonia
  (Europe/Skopje), including daylight-saving days with 23 or 25 hours.
- **Errors.** One envelope, `{"error": {"code", "message", "details"}}`, with clear 4xx/5xx
  codes and no internals leaked.

More detail: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## How the AI assistant works

```mermaid
flowchart LR
    q[Question] --> intent["Topic routing<br/>(keyword rules, EN/MK)"]
    intent --> facts["Facts from the analytics services<br/>label · value · basis · source"]
    facts --> llm{"LLM configured<br/>and reachable?"}
    llm -- yes --> phrase["Qwen phrases the answer<br/>from the facts only"]
    llm -- no --> fallback["Deterministic answer<br/>from the same facts"]
    phrase --> answer["Answer + facts + limitations<br/>+ follow-up questions"]
    fallback --> answer
```

1. **Routing.** `intents.py` assigns the question to one topic with transparent keyword rules:
   data, solar, anomalies, forecast, comparison, patterns, latest day or overview. It
   understands English and Macedonian (Cyrillic and Latin script) and detects the markets that
   are mentioned.
2. **Facts.** `context.py` computes facts with the same services the pages use. Each fact has a
   label, a value, a basis (*measured*, *calculated* or *estimated*) and its source.
3. **Phrasing.** With an LLM configured, the model receives the facts as JSON, plus the date
   range of each data source. The system prompt tells it to use no other numbers, to say that
   the data is historical, to give solar yields in kWh per kW of configured inverter capacity,
   not to call unusual prices problems, and to answer in the language of the question.
4. **Fallback.** Without an LLM, or when the gateway fails or times out, `fallback.py` composes
   the answer from the same facts. For questions written in Cyrillic it answers in Macedonian on
   the solar, unusual-events and comparison topics, and in English on the others.
5. **Checkable answers.** Every response includes the facts it is based on, its limitations
   and follow-up questions, so any number can be verified.

The assistant page offers five example questions, each answered from an implemented
calculation:

- Колкаво беше производството на соларните централи во последниот период?
- Колкава беше проценетата пазарна вредност на произведената соларна енергија?
- Дали имаше невообичаени скокови на цените на електричната енергија?
- Како се споредуваат цените на електричната енергија во Северна Македонија со соседните земји?
- What does the price forecast say for the next days?

## VEZILKA Qwen integration

The VEZILKA LiteLLM gateway exposes an OpenAI-compatible API. WattWise calls it directly:

- **Endpoint:** `POST {LITELLM_BASE_URL}/chat/completions` with `Authorization: Bearer
  <LITELLM_API_KEY>` and `"model": QWEN_MODEL` (the hackathon demo used `qwen4-7`).
- **Settings:** temperature 0.2, up to 900 output tokens, a configurable timeout
  (`LLM_TIMEOUT_SECONDS`, default 45 s). `<think>` reasoning blocks are removed from the reply.
- **One request at a time:** the gateway serves each model one request at a time and answers a
  concurrent request with HTTP 429. The backend therefore queues its LLM calls (a call waits up
  to 30 s for its turn) and retries a 429 after 2 s and 5 s.
- **Failure handling:** any other error (network, timeout, HTTP error, an empty reply), a 429
  after the retries, or no turn within 30 s falls back to the deterministic answer, and the
  reason is shown under "Limitations". The app starts and works without the gateway.
- **Secret handling:** the key is read from the environment into a `SecretStr` in the backend
  only. It is sent only to `LITELLM_BASE_URL`, never logged, never returned by the API and never
  sent to the browser. A backend test checks that it does not leak.
- **Data sent:** the question and the computed facts. Raw datasets are never sent.
- **Dashboard briefing:** the short AI briefing on the Dashboard uses the same path. It is
  cached per market, and a fallback briefing is retried after 5 minutes.

To enable it, set `LITELLM_API_KEY` and `QWEN_MODEL` in `.env`
(see [Environment variables](#environment-variables)). When it is active, the top bar shows the
model name and answers say "Phrased by" the model.

## Data sources and their limitations

All data comes from the [FINKI Energy Time Series](https://github.com/eftim-magix/finki-time-series-datasets)
(Faculty of Computer Science and Engineering, Ss. Cyril and Methodius University in Skopje, with
Magix.AI), pinned to commit `c342d2c58b69b3c5d37bdcd140ac62e548e7e19d`.

| Dataset | Content | Coverage | Licence | In this repository |
|---|---|---|---|---|
| Day-ahead prices | Hourly EUR/MWh for MK (MEMO), RS (SEEPEX), BG (IBEX), GR (HEnEx), HU (HUPX), RO (OPCOM); from [Ember](https://ember-energy.org/data/european-wholesale-electricity-price-data/), based on the ENTSO-E Transparency Platform | MK from 11 May 2023 (first MEMO auction); the other markets longer; all to 26 Nov 2026 | **CC BY 4.0** (Ember) | Yes: `data/finki/day_ahead_prices_hourly.csv.gz` |
| SolarMagix PV production | Hourly kWh per kW of configured inverter capacity for 5 plants in North Macedonia (names and locations masked), plus plant metadata | Up to 6 Dec 2026 (last complete day); 4 plants have enough data to analyse | **No licence stated** | **No:** download it (see [Get the data](#2-get-the-data)) |

**Limitations**

- **Historical only.** Nothing is live. Relative periods count back from the last day in the
  data, not from today.
- **Prices are market prices,** not solar-specific. The capture price combines them with solar
  production: it is the production-weighted day-ahead price, an *estimate* of what solar
  output was worth, not a plant's revenue (contracts, feed-in tariffs and balancing costs are
  not in the data).
- **Solar yields are per kW of configured inverter capacity** (inverter count × rating); the DC
  panel rating is not published. Only the production columns (`pv_*`) are used, not grid
  export (which differs at the two plants with batteries).
- **Cleaning,** applied at load time and listed in the app: RS values before 2017 (a repeated
  placeholder), 4 MK days published as exactly 0 EUR/MWh, solar meter artefacts above
  1.2 kWh/kW per hour (e.g. 12 hours of plant_01), daylight hours with a meter gap over
  6 minutes, and blank night hours set to 0 using the computed sun position.
- **Masked plant locations.** The night rule uses one approximate position for North Macedonia
  (41.6° N, 21.7° E).
- **plant_04** has fewer than 28 complete days, so it is listed but not analysed.
- **Upstream gap filling.** WattWise never interpolates, but Ember states that it interpolates
  some missing values in its hourly data.

Details: [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md) and
[docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md).

## Forecasting methodology and backtest results

**Model: blended seasonal profile** (`backend/app/services/forecasting.py`).

- (a) The weekday × hour median of the last 4 weeks, shifted to the price level of the last
  7 days.
- (b) The hour-of-day median of the last 7 days.
- The forecast is the average of (a) and (b), for 1–7 days after the data ends.
- **80% range:** the 10th–90th percentile of the backtest errors for each day ahead.
- **Accuracy:** a rolling-origin backtest over the 8 weeks before the forecast start. Each fold
  uses only data available at that time, and the model is compared with the seasonal-naive
  benchmark "same hour last week".

**Backtest results** for the forecast from 27 Nov 2026 (7-day horizon, as computed by the app):

| Market | Hours evaluated | MAE (EUR/MWh) | RMSE (EUR/MWh) | "Same hour last week" MAE | Improvement |
|---|---:|---:|---:|---:|---:|
| MK (MEMO) | 1,345 | 52.27 | 68.92 | 59.74 | 12.5% |
| RS (SEEPEX) | 1,345 | 56.01 | 72.21 | 62.78 | 10.8% |
| BG (IBEX) | 1,345 | 52.14 | 68.06 | 58.57 | 11.0% |
| GR (HEnEx) | 1,321 | 57.09 | 76.62 | 66.02 | 13.5% |
| HU (HUPX) | 1,321 | 52.85 | 68.42 | 58.51 | 9.7% |
| RO (OPCOM) | 1,321 | 51.99 | 68.12 | 57.67 | 9.8% |

For MK the MAE by day ahead is 47.5, 44.0, 41.1, 55.2, 60.4, 61.3 and 56.5 EUR/MWh (days 1–7).

The model only sees past prices: no weather, demand, fuel, hydro, outages or holidays. It cannot
anticipate spikes, so the app always presents it as an estimate with a range.

## Installation

### Prerequisites

- **Docker** with Docker Compose (recommended). Nothing else is needed.
- For development without Docker: **Python 3.11+** and **Node.js 20+**.

### 1. Clone the repository

```bash
git clone https://github.com/efimijacuneva/WattWise.git
cd WattWise
```

### 2. Get the data

The repository contains the day-ahead price data, but **not the SolarMagix solar files**,
because no redistribution licence is stated for them. They are downloaded from the public FINKI
repository at a pinned commit by `backend/scripts/prepare_finki_data.py`, which copies the files
unchanged and records sha256 checksums.

- **With Docker (local or RepoRun): nothing to do.** The backend image runs the script at build
  time and checks the checksums, so the build needs internet access to `raw.githubusercontent.com`.
- **Without Docker** (Python 3.11+, standard library only), download them once into
  `data/finki/`:

  ```bash
  cd backend
  python -m scripts.prepare_finki_data --download
  ```

  The script downloads about 13 MB to `data/raw/finki/` (git-ignored) and writes the three files
  the app reads to `data/finki/`. The price file is rebuilt byte for byte; only the
  `prepared_at` time in `SOURCE.json` changes. The SolarMagix files are git-ignored, so they
  cannot be committed by accident.

Without the dataset files the backend still starts, but `/api/health` reports the missing files
and the data endpoints return a clear `503 data_unavailable` error.

### 3. Configure (optional)

```bash
cp .env.example .env
```

The app runs without `.env`. Add the VEZILKA key and model to enable the LLM (next section).
The copied `.env` also sets `COMPOSE_FILE`, so a plain `docker compose` command uses the local
configuration with host ports (see [Running with Docker Compose](#running-with-docker-compose)).

## Environment variables

All settings are read by the backend from the environment or from `.env` in the repository
root. `.env` is git-ignored; `.env.example` contains placeholders only.

| Variable | Default | Purpose |
|---|---|---|
| `LITELLM_BASE_URL` | `https://litellm.vezilka.ai/v1` | VEZILKA LiteLLM gateway (OpenAI-compatible) |
| `LITELLM_API_KEY` | empty | Your gateway key from the hackathon organisers. **Secret: keep it in `.env` only.** |
| `QWEN_MODEL` | empty | Model id on the gateway, e.g. `qwen4-7` |
| `LLM_TIMEOUT_SECONDS` | `45` | Timeout of one LLM call |
| `CORS_ORIGINS` | `http://localhost:5173,http://localhost:3000` | Browser origins allowed to call the API directly (Vite dev server) |
| `DATA_DIR` | `data/finki/` | Folder with the dataset files (the Docker image sets `/opt/wattwise/data/finki`) |
| `COMPOSE_FILE`, `COMPOSE_PATH_SEPARATOR` | set in `.env.example` | **Local only:** make `docker compose` also load `docker-compose.local.yml`. Never set them on RepoRun. |
| `FRONTEND_PORT` | `3000` | **Local only:** host port of the app |
| `BACKEND_PORT` | `8010` | **Local only:** host port for direct API access |

The LLM is used only when both `LITELLM_API_KEY` and `QWEN_MODEL` are set. To configure the
VEZILKA gateway:

```dotenv
LITELLM_BASE_URL=https://litellm.vezilka.ai/v1
LITELLM_API_KEY=<your key>
QWEN_MODEL=qwen4-7
```

Never commit `.env` and never put the key in code, documentation or the frontend. Only the
backend reads it; the browser bundle contains no configuration and no secrets.

## Running with Docker Compose

There are two Compose files:

- `docker-compose.yml` is the **deployment** configuration used by RepoRun. It follows RepoRun's
  policy, so it declares CPU and memory limits and publishes **no ports**.
- `docker-compose.local.yml` adds what local work needs: host ports and the test tools in the
  backend image.

Locally, with the `.env` copied from `.env.example` (it sets `COMPOSE_FILE` to both files):

```bash
docker compose up --build -d
```

Without that `.env`, name both files explicitly:

```bash
docker compose -f docker-compose.yml -f docker-compose.local.yml up --build -d
```

- App: <http://localhost:3000>
- API documentation (Swagger UI): <http://localhost:8010/api/docs>
- Health check: <http://localhost:8010/api/health>

The first build takes a few minutes; afterwards the backend starts in a few seconds. If port
3000 or 8010 is taken, set `FRONTEND_PORT` or `BACKEND_PORT` in `.env`. The frontend reaches
the backend over the Docker network, so `BACKEND_PORT` only affects direct API access.

After changing `.env`, recreate the backend with `docker compose up -d backend`. Check that the
LLM is active with `/api/health` (`"llm_configured": true`) or in the app's top bar.

Running `docker-compose.yml` on its own (`docker compose -f docker-compose.yml up --build -d`)
reproduces the RepoRun deployment exactly; the app is then reachable only inside the Docker
network, as on RepoRun.

To stop the app: `docker compose down`.

### Development without Docker

```bash
# Backend (from backend/)
python -m venv .venv
source .venv/bin/activate                    # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8010    # http://localhost:8010/api/docs

# Frontend (from frontend/, in a second terminal)
npm ci
npm run dev                                  # http://localhost:5173, proxies /api to localhost:8010
```

The backend reads `data/finki/` by default; set `DATA_DIR` to use another folder. Set
`VITE_API_PROXY_TARGET` to point the dev server's proxy at another backend.

## Running the tests

The backend has **89 tests**:

- 85 unit and API tests on small synthetic fixtures defined in `backend/tests/conftest.py`
  (test inputs only, never shown in the app). They make no network calls and never call a real
  LLM; the LLM client is tested with a mocked HTTP transport.
- 4 tests in `tests/test_bundle.py` on the real data. They run in Docker (the image contains
  the data) and are skipped elsewhere when the dataset files are not present.

The frontend has no unit tests; it is checked by the TypeScript compiler and the production
build.

With Docker (local configuration, after `docker compose up --build`, or `docker compose build
backend` after a code change):

```bash
# Backend: tests, lint and format check (add -f docker-compose.yml -f docker-compose.local.yml
# after "docker compose" if your .env does not set COMPOSE_FILE)
docker compose run --rm --no-deps backend sh -c "python -m pytest -q && ruff check . && ruff format --check ."

# Frontend: type check and production build (macOS / Linux; in PowerShell use "${PWD}/frontend:/app")
docker run --rm -v "$PWD/frontend:/app" -w /app node:20-alpine sh -c "npm ci && npm run typecheck && npm run build"
```

Locally:

```bash
cd backend && python -m pytest -q && ruff check . && ruff format --check .
cd frontend && npm ci && npm run typecheck && npm run build
```

## Deploying on FINKI RepoRun

The hackathon's [RepoRun](https://reporun.finki.net.mk) platform builds and runs the stack
directly from this repository, which is already set up for it:

- `docker-compose.yml` follows RepoRun's Compose policy. Every service declares `cpus` and
  `mem_limit`, and the file has no `ports`, `env_file`, labels, restart policies, user-defined
  networks, privileged containers or absolute host paths.
- `stack.yml` exposes one endpoint, the primary one: the `frontend` service on port 80, with
  `access.type: team`. nginx forwards `/api` to the backend inside the stack.
- The backend image downloads the dataset at build time and checks its checksums, so the
  deployment needs no files outside the repository and no persistent `.stack-data/` folder.
  The build therefore needs internet access to `raw.githubusercontent.com`.

**Services and limits.** The team stack has 2 CPUs, 2 GB of memory and 4 GB of disk.

| Service | What runs | Port | CPUs | Memory | Health check |
|---|---|---|---|---|---|
| `frontend` | nginx 1.27 with the React build; forwards `/api` to the backend | 80 (ingress) | 0.25 | 128 MB | `GET /` |
| `backend` | Python 3.12, FastAPI and uvicorn; dataset inside the image | 8000 (internal) | 1.5 | 1 GB | `GET /api/health` |
| **Total** | | | **1.75** | **1.125 GB** | |

Measured locally under these limits with 8 simultaneous users: the backend peaked at about
325 MB and the frontend at 16 MB, with no failed requests. The images are about 300 MB
(backend) and 50 MB (frontend).

**Environment variables.** Set them in RepoRun under the stack's *Environment* page:

| Key | Value | Needed |
|---|---|---|
| `LITELLM_API_KEY` | your team's VEZILKA LiteLLM key | for the LLM |
| `QWEN_MODEL` | `qwen4-7` | for the LLM |
| `LITELLM_BASE_URL` | default `https://litellm.vezilka.ai/v1` | no |
| `LLM_TIMEOUT_SECONDS` | default `45` | no |

Without the key and model, the app runs with the deterministic assistant. Do not set
`COMPOSE_FILE`, `FRONTEND_PORT` or `BACKEND_PORT` on RepoRun.

**Steps**

1. Push the branch you want to deploy to GitHub. RepoRun builds only what is pushed.
2. Sign in at [reporun.finki.net.mk](https://reporun.finki.net.mk) through aai.mk and open your
   team's stack in the `ajhak` workspace.
3. Set the repository URL in SSH form, `git@github.com:efimijacuneva/WattWise.git`, and the
   branch, for example `main`.
4. Copy the stack's deploy key and add it on GitHub under the repository's *Settings → Deploy
   keys*, without write access. Then click *Test access* in RepoRun.
5. Add the environment variables above.
6. Click *Validate*, then *Deploy*. Both run in the background; wait for each to finish.
7. Open *Runtime logs*. The backend logs `Loaded 104351 price hours (MK, RS, BG, GR, HU, RO)
   and 5 PV plant(s)`. A deploy succeeds even if a container is unhealthy, so check the logs.
8. Open the primary URL shown on the stack page (of the form
   `https://team<N>--ajhak.reporun.finki.net.mk`). `/api/health` should report
   `"status": "ok"`, and `"llm_configured": true` when the LLM variables are set.

**Who can open it.** With `access.type: team`, only signed-in members of the team can open the
app. It is **not public**. Check with the organisers before assuming that anyone outside the
team, such as the jury, can open it.

**Auto-sleep.** After 2 days without traffic RepoRun puts the stack to sleep. The next visit
wakes it, and the URL shows "Stack is starting" (HTTP 503) until it is up again.

To run exactly the deployment configuration locally, with no host ports:
`docker compose -f docker-compose.yml up --build -d`.

## Project structure

```
WattWise/
├── backend/
│   ├── app/
│   │   ├── api/routes/          thin HTTP layer (one module per endpoint group)
│   │   ├── core/                settings from environment variables, error envelope
│   │   ├── data/                markets, cleaning rules, in-memory data store
│   │   ├── schemas/             Pydantic response models
│   │   ├── services/            prices, anomalies, forecasting, solar, dashboard, sources
│   │   │   └── ai_agent/        intents, grounded context, prompts, LiteLLM provider, fallback answers
│   │   └── main.py              FastAPI application
│   ├── scripts/
│   │   └── prepare_finki_data.py   downloads the data and builds data/finki/
│   ├── tests/                   pytest suite (synthetic fixtures + real-data checks)
│   ├── Dockerfile
│   ├── pyproject.toml           Ruff and pytest configuration
│   └── requirements*.txt
├── frontend/
│   ├── src/
│   │   ├── pages/               Dashboard, Price Analysis, Forecasting, AI Energy Assistant, Data Sources
│   │   ├── components/          charts (Recharts) and UI primitives
│   │   ├── hooks/ services/ types/ utils/ layouts/
│   │   └── main.tsx
│   ├── Dockerfile               multi-stage: Node build, nginx runtime
│   └── nginx.conf               static files and the /api proxy
├── data/
│   ├── finki/
│   │   ├── day_ahead_prices_hourly.csv.gz   committed (CC BY 4.0)
│   │   ├── SOURCE.json                      commit, source paths, sha256 checksums
│   │   ├── README.md
│   │   └── solarmagix_*                     downloaded, git-ignored
│   └── raw/                     raw downloads, git-ignored
├── docs/                        architecture, data sources, data dictionary, limitations
├── docker-compose.yml           deployment configuration (RepoRun policy: limits, no ports)
├── docker-compose.local.yml     local additions: host ports, test tools
├── stack.yml                    RepoRun ingress: frontend, port 80, team access
├── .env.example                 configuration template (placeholders only)
└── README.md
```

## API overview

All endpoints are under `/api`; interactive documentation is at `/api/docs`.

| Endpoint | Purpose |
|---|---|
| `GET /health` | Status, whether the data is loaded, whether an LLM is configured |
| `GET /meta` | Markets with coverage, solar plants, time zone, AI mode |
| `GET /dashboard?market=MK` | Everything the Dashboard shows |
| `GET /insight?market=MK` | Short AI briefing (cached) |
| `GET /prices/analysis?market=&start=&end=` | Statistics, trend, profiles, extremes |
| `GET /prices/compare?markets=MK,RS&reference=MK&start=&end=` | Market comparison on common hours |
| `GET /anomalies?market=&start=&end=` | Unusual price events, with explanations |
| `GET /forecast?market=&horizon_days=7[&as_of=YYYY-MM-DD]` | Forecast, backtest accuracy, limitations |
| `GET /solar?plant=&start=&end=` | Solar yields, monthly profile, capture price (estimate) |
| `POST /assistant/ask` `{"question", "market"}` | Grounded answer, with facts and limitations |
| `GET /sources` | Sources, licences, coverage, cleaning log, provenance |

Dates are local calendar days in North Macedonia (Europe/Skopje); timestamps carry the offset.

## Known limitations

- **Historical data only:** prices end on 26 Nov 2026 and solar data on 6 Dec 2026.
- **SolarMagix licence:** no licence is stated, so the files are not in this repository. A
  public deployment would still show values derived from them; confirm the terms with the data
  owners first.
- **Forecast:** price history only (no weather, demand or outages); typical error for MK about
  52 EUR/MWh, around 12% better than "same hour last week".
- **Unusual events are statistical:** they measure distance from the recent weekday-hour
  pattern. The data does not show causes, and an unusual price is not necessarily a problem.
- **Assistant routing** uses keyword rules; an off-topic question gets the market overview.
  The Macedonian fallback covers the solar, unusual-events and comparison topics only.
- **LLM wording:** the model receives only computed facts, but it can still misstate or mix up
  numbers (for example, attribute one event's usual price to another). Every answer lists its
  facts so the numbers can be checked. Long answers can occasionally be cut off by the output
  token limit.
- **One LLM request at a time:** the gateway serves the model one request at a time, so when
  several people ask at once their questions queue; after 30 s in the queue an answer uses the
  deterministic fallback.
- **No authentication in the app:** WattWise is a single-user demo. All endpoints are read-only
  except `POST /assistant/ask`. On RepoRun, access is limited to the team by the platform.
- **In-memory data:** the whole dataset is held in memory (the backend container uses about
  190 MB).

## Future improvements

These are ideas, not current features:

- A solar production forecast using weather forecasts (Open-Meteo; the FINKI repository already
  has weather data).
- Battery-aware analysis using the grid-export data of the two plants with batteries.
- Capture price per plant and per market.
- The cost of solar forecast errors, using MEPSO imbalance prices.
- Holiday and weather features for the price forecast, compared with a gradient-boosting
  baseline on the same backtest.
- Recommendations on when to store or sell solar energy.
- A scheduled refresh of the data from new FINKI commits, with checksums recorded.

## Data attribution and licences

- **Day-ahead prices:** Ember, *European wholesale electricity price data*, licensed under
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), based on data from the ENTSO-E
  Transparency Platform. Prepared by the FINKI Energy Time Series project. WattWise keeps six
  market columns, leaves the values unchanged and compresses the file.
- **PV production:** SolarMagix (FINKI, Magix.AI), from the SolarMagix plant database export in
  the FINKI Energy Time Series. No licence is stated, so the files are not redistributed here.
  Please cite the related publication: Daskalov, A., Dimitrova, M., Atanasovska, T., Lameski,
  P., Risteska Stojkoska, B., & Zdravevski, E. (2026). *SolarMagix: An integrated multi-station
  photovoltaic and weather dataset for solar energy forecasting, fault detection, and anomaly
  analysis.* Data in Brief, 67, 112830. https://doi.org/10.1016/j.dib.2026.112830
- **Source code:** no open-source licence has been chosen yet.

## Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): design, methods and conventions
- [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md): sources, licences, cleaning and provenance
- [docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md): dataset files and the main API fields
- [docs/DEVELOPMENT_PLAN.md](docs/DEVELOPMENT_PLAN.md): known limitations and next steps
