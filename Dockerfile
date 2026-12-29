# Built by deploy/compose.yaml. Base images are pinned by digest; update tag and digest together.

FROM node:24-trixie-slim@sha256:fc3d17e5f2086c620cceb5410af6a7b1e44e6e3079865fbd991101784c896fe6 AS web
WORKDIR /src/frontend
COPY frontend/package.json frontend/package-lock.json frontend/.npmrc ./
COPY frontend/stubs stubs
RUN npm ci --ignore-scripts --no-audit --no-fund
COPY frontend ./
RUN npm run build

FROM ghcr.io/astral-sh/uv:0.12.16@sha256:adc68cd785ca65ea25c0611043b0a00b4ea3a22e1b54102fc084406d888082ee AS uv

FROM python:3.12-slim-trixie@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76 AS python
WORKDIR /app/backend

FROM python AS packages
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --locked --no-dev --no-cache --compile-bytecode

FROM python AS app
# The files belong to root, so a break-in cannot rewrite the program. Only /data is writable.
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin anueron \
  && install --directory --owner=anueron --group=anueron --mode=700 /data
COPY --from=packages /app/backend/.venv .venv
COPY backend ./
COPY playbooks /app/playbooks
COPY eval /app/eval
COPY --from=web /src/frontend/dist /app/frontend/dist
ENV DATA_DIR=/data PATH=/app/backend/.venv/bin:$PATH PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 10001:10001
# One process: the login limits are counted in its memory. What a live call may send is
# limited too, far above what our screens send.
CMD ["uvicorn", "--factory", "app.main:create_app", "--host", "0.0.0.0", "--port", "8000", \
  "--ws-max-size", "256000", "--ws-per-message-deflate", "false", \
  "--no-access-log", "--no-server-header", "--timeout-graceful-shutdown", "20"]

FROM caddy:2-alpine@sha256:003a97808e781aa9f7e75cc2f43d34d461099031faf5e20faefb9f61126836f0 AS proxy
RUN chown -R 10001:10001 /config /data
COPY deploy/Caddyfile /etc/caddy/Caddyfile
USER 10001:10001
