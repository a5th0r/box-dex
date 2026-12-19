# BoxDex container image - for self-hosting anywhere (VPS, NAS, home server).
# See README "Self-hosting with Docker".
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    # SQLite lives on a volume by default; point DATABASE_URL at Postgres instead if you prefer.
    DATABASE_URL=sqlite:////data/boxdex.db \
    PORT=8000

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app ./app
COPY cli.py .

RUN useradd --create-home --uid 1000 boxdex \
    && mkdir -p /data \
    && chown boxdex:boxdex /data
USER boxdex
VOLUME ["/data"]

EXPOSE 8000

# --proxy-headers: trust X-Forwarded-For from the IPs in FORWARDED_ALLOW_IPS
# (uvicorn reads that env var; default 127.0.0.1). Set it to your reverse
# proxy's address so the login rate limiter sees real client IPs.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers"]
