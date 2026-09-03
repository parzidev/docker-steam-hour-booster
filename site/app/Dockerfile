FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

RUN groupadd --gid 10002 steamsite \
    && useradd --uid 10002 --gid 10002 --no-create-home --shell /usr/sbin/nologin steamsite

WORKDIR /app

COPY requirements.txt ./
RUN python -m pip install --requirement requirements.txt

COPY steamsite/ ./steamsite/
COPY static/ ./static/
COPY tests/ ./tests/
COPY healthcheck.py ./healthcheck.py

RUN python -m compileall -q steamsite healthcheck.py \
    && python -m unittest discover -s tests -v

USER 10002:10002

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD ["python", "/app/healthcheck.py"]

ENTRYPOINT ["python", "-m", "steamsite.main"]
