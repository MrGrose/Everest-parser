FROM python:3.12-slim

ENV POETRY_VERSION=1.8.3 \
    POETRY_VIRTUALENVS_CREATE=false \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    xauth \
    xvfb \
    && pip install --no-cache-dir "poetry==${POETRY_VERSION}" \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml poetry.lock* /app/
RUN poetry install --no-root --only main --no-interaction --no-ansi

COPY src /app/src
RUN poetry run playwright install --with-deps chromium

CMD ["sh", "-lc", "xvfb-run -a poetry run python -m src.main"]

