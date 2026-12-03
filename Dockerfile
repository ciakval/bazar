# Stage 1: build the static site (validation + photo processing + HTML)
FROM python:3.13-slim AS build
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
ENV UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PATH="/app/.venv/bin:$PATH"
WORKDIR /app
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev
COPY . .
ARG VERSION=dev
ARG BUILD_ID=unknown
RUN VERSION="$VERSION" BUILD_ID="$BUILD_ID" python -m bazar.build --out /app/public

# Stage 2: serve it
FROM caddy:2-alpine
ARG VERSION=dev
ARG BUILD_ID=unknown
ENV VERSION=${VERSION} \
    BUILD_ID=${BUILD_ID} \
    XDG_CONFIG_HOME=/tmp/caddy-config \
    XDG_DATA_HOME=/tmp/caddy-data
COPY Caddyfile /etc/caddy/Caddyfile
COPY --from=build /app/public /srv
USER 65534:65534
EXPOSE 8080
