FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt \
    && groupadd --system stockflow \
    && useradd --system --gid stockflow --no-create-home stockflow

COPY --chown=stockflow:stockflow app/ ./app/
COPY --chown=stockflow:stockflow tests/ ./tests/
COPY --chown=stockflow:stockflow alembic.ini .
COPY --chown=stockflow:stockflow alembic/ ./alembic/

USER stockflow
EXPOSE 8000

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
