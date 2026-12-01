FROM node:22-alpine AS frontend-build
WORKDIR /frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1 \
    OMP_THREAD_LIMIT=1
WORKDIR /code

# OCR pentru documente scanate/fotografiate generate de mașină: Tesseract cu limba română + engleză + detectarea orientării.
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-ron tesseract-ocr-eng tesseract-ocr-osd \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
COPY --from=frontend-build /static/dist ./static/dist
RUN DJANGO_DEBUG=0 python manage.py collectstatic --noinput

EXPOSE 8000
# UN worker + fire: SQLite pe volum. Concurența vine din --threads.
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--worker-class", "gthread", "--workers", "1", "--threads", "8", "--timeout", "120"]
