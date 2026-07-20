FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

RUN groupadd --gid 10001 steamhour \
    && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin steamhour

WORKDIR /app

COPY requirements.txt ./
RUN python -m pip install --requirement requirements.txt

COPY steamhour/ ./steamhour/
COPY tests/ ./tests/
COPY healthcheck.py ./healthcheck.py

RUN python -m compileall -q steamhour healthcheck.py \
    && python -m unittest discover -s tests -v

USER 10001:10001

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD ["python", "/app/healthcheck.py"]

ENTRYPOINT ["python", "-m", "steamhour.web"]
