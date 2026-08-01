FROM python:3.11-slim

WORKDIR /app

# 의존성 설치
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 소스 복사 (캐시 무효화용 ARG)
ARG CACHEBUST=1
COPY app/ app/
COPY data/ data/
COPY alembic/ alembic/
COPY alembic.ini .

RUN addgroup --system app && adduser --system --ingroup app app
USER app

EXPOSE 8000

CMD uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}
