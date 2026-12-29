FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /usr/local/bin/
WORKDIR /srv
ENV PATH="/srv/.venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
COPY pyproject.toml uv.lock ./
RUN --mount=type=secret,id=ca,target=/etc/ca-bundle.pem if test -f /etc/ca-bundle.pem; then export SSL_CERT_FILE=/etc/ca-bundle.pem; fi; uv sync --frozen --no-dev
COPY . .
USER 10001
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8100","--no-access-log"]
