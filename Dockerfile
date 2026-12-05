# syntax=docker/dockerfile:1

ARG PYTHON_VERSION=3.14

# Зависимости — отдельным слоем, чтобы правки bot/ не инвалидировали venv.
# build-base не нужен: aiohttp и pydantic-core публикуют musllinux-колёса для cp314.
FROM python:${PYTHON_VERSION}-alpine AS builder

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN pip install --no-cache-dir uv

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

FROM python:${PYTHON_VERSION}-alpine AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/app/.venv/bin:$PATH"

RUN addgroup -S app && adduser -S -G app -h /app app

WORKDIR /app

COPY --from=builder --chown=app:app /app/.venv /app/.venv
COPY --chown=app:app bot ./bot

USER app

CMD ["python", "-m", "bot"]
