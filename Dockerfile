# syntax=docker/dockerfile:1

FROM python:3.14-slim AS builder

COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0

WORKDIR /app

RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --locked --no-install-project --no-dev --group migrations

COPY pyproject.toml uv.lock README.md ./
COPY src/ src/

RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-editable --no-dev --group migrations

FROM builder AS test

RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-editable --group dev

COPY config.py alembic.ini ./
COPY migrations/ migrations/

ENV PATH="/app/.venv/bin:${PATH}" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

CMD ["pytest", "-q"]

FROM python:3.14-slim AS runtime

RUN useradd --system --user-group --no-create-home noti

WORKDIR /app

COPY --from=builder /app/.venv /app/.venv
COPY config.py alembic.ini ./
COPY migrations/ migrations/

ENV PATH="/app/.venv/bin:${PATH}" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

USER noti

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "noti_api.main:app", "--host", "0.0.0.0", "--port", "8000"]
