FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /bin/uv

WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --locked --no-dev --no-cache

COPY app/ ./app/
COPY data/ ./data/
RUN useradd --create-home idol && install -d -o idol -g idol /storage

ARG GIT_SHA=unknown
ENV GIT_SHA=${GIT_SHA}
USER idol
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
