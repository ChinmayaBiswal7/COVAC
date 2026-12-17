FROM python:3.15-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

WORKDIR /app

# Create unprivileged non-root user
RUN addgroup --system covach && adduser --system --ingroup covach covach

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

COPY . .
RUN mkdir -p /app/app/data/raw /app/app/data/uploads && \
    chown -R covach:covach /app

USER covach
EXPOSE 8080

# Run Alembic DB migrations on startup if alembic is present, then launch Uvicorn
CMD ["sh", "-c", "alembic upgrade head || true; exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080} --workers 1"]
