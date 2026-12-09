# Auth Service

Owns users and identity for socialapp.

| | |
|---|---|
| Port | `8001` |
| Storage | PostgreSQL (`social_auth`) |
| Docs | http://localhost:8001/docs |

## Endpoints

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/v1/auth/signup` | Create an account, return JWT, trigger welcome email |
| `POST` | `/api/v1/auth/login` | Exchange email/username + password for a JWT |
| `GET` | `/api/v1/auth/me` | Current user (Bearer token) |
| `GET` | `/health` | Liveness |
| `GET` | `/health/ready` | Readiness (checks Postgres) |

## Run

```bash
poetry install
poetry run uvicorn app.main:app --reload --port 8001
```

## Test

```bash
poetry run pytest -v
```

Tests use an in-memory SQLite database and a fake notification client — no
Postgres and no network required.
