FROM python:3.12-slim-bookworm AS api-base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1
WORKDIR /srv/app
RUN groupadd --system meeps && useradd --system --gid meeps meeps

FROM api-base AS auth
COPY services/auth/pyproject.toml services/auth/README.md ./
COPY services/auth/app ./app
RUN python -m pip install --no-cache-dir .
USER meeps
EXPOSE 8001
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]

FROM api-base AS notification
COPY services/notification/pyproject.toml services/notification/README.md ./
COPY services/notification/app ./app
RUN python -m pip install --no-cache-dir .
USER meeps
EXPOSE 8002
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8002"]

FROM nginx:1.28-alpine AS frontend
COPY frontend/*.html frontend/config.js /usr/share/nginx/html/
