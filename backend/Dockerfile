FROM ghcr.io/astral-sh/uv:0.13.13 AS uv
FROM python:3.11-slim-bookworm
COPY --from=uv /uv /uvx /usr/local/bin/
ENV UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 \
    PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    PATH="/app/backend/.venv/bin:$PATH" HOME=/tmp
WORKDIR /app/backend
COPY pyproject.toml uv.lock requirements.txt ./
RUN uv sync --locked --no-dev --no-install-project --python /usr/local/bin/python --no-cache
COPY app ./app
COPY prompts ./prompts
RUN mkdir -p /app/data && chown 1000:1000 /app/data
USER 1000:1000
EXPOSE 8000
CMD ["uvicorn", "app.presentation.api.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--timeout-graceful-shutdown", "10", "--no-access-log"]
