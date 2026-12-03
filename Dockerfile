FROM python:3.9-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt \
    && useradd --uid 10001 --no-create-home appuser

COPY service/ ./service/
USER 10001
EXPOSE 8080

CMD ["gunicorn", "--bind=0.0.0.0:8080", "--access-logfile=-", "service:app"]
