FROM python:3.12-slim AS base
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    UV_PROJECT_ENVIRONMENT=/opt/venv UV_COMPILE_BYTECODE=1 PATH="/opt/venv/bin:$PATH"
RUN pip install --no-cache-dir uv==0.14.0 && useradd --create-home app
WORKDIR /srv
RUN mkdir /media-files /outbox && chown app /media-files /outbox
COPY pyproject.toml uv.lock ./

FROM base AS dev
RUN uv sync --locked
COPY . .
USER app
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]

FROM base AS prod
RUN uv sync --locked --no-dev
COPY . .
USER app
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
