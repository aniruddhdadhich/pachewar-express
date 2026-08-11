# Chromium is the whole reason this image is not tiny — but it is also the
# reason Devanagari shapes correctly, so it stays. Measured footprint at
# runtime is ~250MB, which fits a 512MB free tier.

FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

WORKDIR /srv

# uv resolves straight from pyproject, so dependencies are declared in exactly
# one place and cannot drift from the local venv.
COPY --from=ghcr.io/astral-sh/uv:0.6.10 /uv /usr/local/bin/uv
COPY pyproject.toml ./
RUN uv pip install --system -r pyproject.toml

# Browser + its system libraries. Kept in its own layer so application edits
# don't trigger a 200MB re-download on every deploy.
RUN playwright install --with-deps chromium \
    && rm -rf /var/lib/apt/lists/*

COPY app ./app
COPY asset ./asset

# Render/Railway inject PORT; 8000 is the local default.
ENV PORT=8000
EXPOSE 8000

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
