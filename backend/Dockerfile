FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py config.py auth.py database.py schemas.py ai_service.py create_user.py prompt.md schema.sql ./
COPY routers/ ./routers/

EXPOSE 8000

# Single worker to stay comfortably within a 1 GB RAM EC2 instance
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
