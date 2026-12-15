FROM python:3.13-slim

ARG APP_VERSION=1.0
ENV APP_VERSION=${APP_VERSION} \
    APP_MODE=server \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .

RUN useradd --create-home appuser
USER appuser

EXPOSE 5000

CMD ["python", "app.py"]