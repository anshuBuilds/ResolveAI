FROM ghcr.io/astral-sh/uv:0.13.9 AS uv
FROM python:3.12-slim
ENV PATH="/srv/.venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
RUN --mount=from=uv,source=/uv,target=/bin/uv --mount=type=bind,target=/src --mount=type=secret,id=ca,target=/etc/ca-bundle.pem \
    set -e; if test -f /etc/ca-bundle.pem; then export SSL_CERT_FILE=/etc/ca-bundle.pem; fi; \
    mkdir -p /srv && cp -R /src/. /srv/ && cd /srv && chmod -R a+rX . && \
    uv sync --frozen --no-dev --no-cache && mkdir -p evaluations/reports && chown 10001 evaluations/reports
WORKDIR /srv
USER 10001
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8100","--no-access-log"]
