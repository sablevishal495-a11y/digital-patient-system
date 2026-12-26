FROM python:3.14-slim AS base
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 UV_LINK_MODE=copy UV_PROJECT_ENVIRONMENT=/opt/venv PATH=/opt/venv/bin:$PATH
RUN pip install --no-cache-dir uv
WORKDIR /app
COPY pyproject.toml uv.lock ./

FROM base AS deps
RUN uv sync --frozen --no-dev

FROM base AS test-deps
RUN uv sync --frozen

FROM python:3.14-slim AS runtime
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PATH=/opt/venv/bin:$PATH
RUN useradd --uid 1000 --no-create-home --shell /usr/sbin/nologin app && mkdir -p /app/.local && chown app /app/.local
WORKDIR /app
COPY --from=deps /opt/venv /opt/venv
COPY alembic.ini ./
COPY migrations ./migrations
COPY app ./app
USER app
# The access log is off because it would print full addresses; the app logs route patterns instead.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--no-server-header", "--workers", "2"]

FROM base AS test
RUN useradd --uid 1000 --create-home app
COPY --from=test-deps /opt/venv /opt/venv
RUN chown app /app
COPY --chown=app . .
USER app
CMD ["sh", "-c", "ruff check . && ruff format --check . && mypy && pytest"]
