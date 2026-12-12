FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Set INSTALL_DEV=true to include test/lint tooling (docker-compose.local.yml does this for local work).
ARG INSTALL_DEV=false
COPY requirements.txt requirements-dev.txt ./
RUN if [ "$INSTALL_DEV" = "true" ]; then pip install -r requirements-dev.txt; \
    else pip install -r requirements.txt; fi

# Dataset. The SolarMagix files are not in the public repository (no redistribution licence is
# stated), so the image downloads the three FINKI Energy Time Series files at build time from the
# commit pinned in scripts/prepare_finki_data.py and checks them against the sha256 checksums
# recorded in data/finki/SOURCE.json. Values are copied unchanged; the app cleans them in memory
# at startup. This layer is cached, so it only runs again when the script changes.
COPY scripts/ ./scripts/
RUN set -e; \
    for attempt in 1 2 3; do \
      python -m scripts.prepare_finki_data --download --raw-dir /tmp/finki-raw \
        --out-dir /opt/wattwise/data/finki && break; \
      echo "Dataset download failed (attempt $attempt of 3)"; sleep 10; \
    done; \
    printf '%s  %s\n' \
      74a03cf7e57c4eca0d226cef401dffed5309564c38ce7f1c855f3c15dd27cd3f /tmp/finki-raw/day_ahead_prices_hourly.csv \
      99172f47851fc07a81d582f497d498b878b0f4c29065b754daf94d153019e772 /tmp/finki-raw/plants_hourly_energy_per_kwp.csv \
      7477ad4d47ca82a9a0814620cd9947d7bd0efbcde01f358cb43c2a06b63f8a70 /tmp/finki-raw/plants_meta.csv \
      | sha256sum -c -; \
    rm -rf /tmp/finki-raw
ENV DATA_DIR=/opt/wattwise/data/finki

COPY . .

RUN useradd --create-home --uid 1000 wattwise && chown -R wattwise /app
USER wattwise

EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s --start-period=20s --retries=5 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4).status == 200 else 1)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
