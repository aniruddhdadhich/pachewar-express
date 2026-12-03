# Chromium is the whole reason this image is not tiny — but it is also the
# reason Devanagari shapes correctly, so it stays. Measured footprint at
# runtime is ~250MB, which fits a 512MB free tier.

FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

WORKDIR /srv

# Exact versions from uv.lock, exported to requirements.txt (regenerate with
# `uv export --frozen --no-dev --no-hashes --no-emit-project -o requirements.txt`).
# Installing from pyproject's ranges instead pulled whatever Playwright was newest
# on each deploy — and on 2026-12-03 that one broke the build.
COPY --from=ghcr.io/astral-sh/uv:0.6.10 /uv /usr/local/bin/uv
COPY requirements.txt ./
RUN uv pip install --system -r requirements.txt

# Browser + its system libraries. Kept in its own layer so application edits
# don't trigger a 200MB re-download on every deploy. libatomic1 is for
# Playwright's bundled Node, which `--with-deps` doesn't cover: without it the
# installer itself can't start ("libatomic.so.1: cannot open shared object").
RUN apt-get update \
    && apt-get install -y --no-install-recommends libatomic1 \
    && playwright install --with-deps chromium \
    && rm -rf /var/lib/apt/lists/*

COPY app ./app
COPY asset ./asset

# Render/Railway inject PORT; 8000 is the local default.
ENV PORT=8000
EXPOSE 8000

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
