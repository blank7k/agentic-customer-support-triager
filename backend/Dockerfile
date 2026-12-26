# Use official uv image to copy binary
FROM ghcr.io/astral-sh/uv:0.11.26 AS uv_setup

# Base Python build
FROM python:3.14-slim

WORKDIR /app

# Set env configurations
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_PYTHON_DOWNLOADS=never

# Copy uv binaries
COPY --from=uv_setup /uv /uvx /bin/

# Copy dependencies metadata
COPY pyproject.toml uv.lock .python-version ./

RUN uv sync --locked --no-install-project --no-dev --no-cache
ENV PATH="/app/.venv/bin:$PATH"

# Copy project files
COPY . .

# Expose backend API port
EXPOSE 8000

CMD ["python", "-m", "uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]