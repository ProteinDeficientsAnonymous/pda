# Stage 1: Build Vite React frontend
FROM node:22-alpine AS vite-build
RUN corepack enable
WORKDIR /app/frontend

COPY frontend/package.json frontend/pnpm-lock.yaml frontend/pnpm-workspace.yaml frontend/.pnpmfile.cjs ./
RUN pnpm install --frozen-lockfile

COPY frontend/ ./
RUN pnpm build:docker

# Stage 2: Python/Django + nginx runtime
FROM python:3.15-slim AS runtime

RUN apt-get update && apt-get install -y --no-install-recommends nginx gettext-base procps && rm -rf /var/lib/apt/lists/*
# Debian's "auto" forks one worker per host CPU (48 on Railway), ~1 MB each, for a handful of connections.
RUN sed -i 's/^worker_processes .*/worker_processes 2;/' /etc/nginx/nginx.conf \
    && grep -qx 'worker_processes 2;' /etc/nginx/nginx.conf

# Caps glibc malloc arenas so freed memory is returned to the OS instead of held by the allocator.
ENV MALLOC_ARENA_MAX=2

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

COPY backend/ ./backend/
COPY static/ ./static/
COPY scripts/ ./scripts/

COPY --from=vite-build /app/frontend/dist/ /usr/share/nginx/html/

COPY nginx.conf.template /app/nginx.conf.template

COPY entrypoint.sh /app/entrypoint.sh
RUN chmod +x /app/entrypoint.sh

RUN DJANGO_SETTINGS_MODULE=config.settings \
    SECRET_KEY=$(python3 -c "import secrets; print(secrets.token_urlsafe(32))") \
    uv run --no-dev python backend/manage.py collectstatic --noinput

EXPOSE 8080

CMD ["/app/entrypoint.sh"]
