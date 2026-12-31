FROM python:3.12-slim-bookworm AS api-base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /srv/app

RUN groupadd --gid 10001 meeps && \
    useradd --uid 10001 --gid 10001 \
    --no-create-home --shell /usr/sbin/nologin meeps

# Shared dependency builder
FROM api-base AS poetry-base

ENV POETRY_VIRTUALENVS_IN_PROJECT=true \
    POETRY_NO_INTERACTION=1

RUN --mount=type=cache,target=/root/.cache/pip \
    python -m pip install \
    --timeout 90 \
    --retries 8 \
    poetry==2.3.1

# Keep pip in the builder, outside the virtual environments copied into runtime images.
ENV POETRY_VIRTUALENVS_OPTIONS_NO_PIP=true

# Auth dependencies
FROM poetry-base AS auth-deps

COPY services/auth/pyproject.toml \
     services/auth/poetry.lock \
     services/auth/README.md ./

RUN poetry install --only main --no-root

# Notification dependencies
FROM poetry-base AS notification-deps

COPY services/notification/pyproject.toml \
     services/notification/poetry.lock \
     services/notification/README.md ./

RUN poetry install --only main --no-root

# Auth runtime
FROM api-base AS auth

ENV PATH="/srv/app/.venv/bin:${PATH}"

COPY --from=auth-deps /srv/app/.venv /srv/app/.venv
COPY services/auth/app ./app
COPY certificates/rds-eu-west-1-bundle.pem /etc/ssl/certs/rds-eu-west-1-bundle.pem

USER 10001:10001
EXPOSE 8001

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]

# Notification runtime
FROM api-base AS notification

ENV PATH="/srv/app/.venv/bin:${PATH}"

COPY --from=notification-deps /srv/app/.venv /srv/app/.venv
COPY services/notification/app ./app

USER 10001:10001
EXPOSE 8002

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8002"]

# Frontend runtime
FROM nginx:1.28-alpine AS frontend

COPY frontend/*.html frontend/config.js /usr/share/nginx/html/
