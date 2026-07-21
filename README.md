# FastAPI + PostgreSQL JWT Authentication

A JWT authentication service built with FastAPI, PostgreSQL, and bcrypt. Provides registration, login, and refresh-token rotation behind a layered (route → service → repository) architecture.

## Features

- Register / login with bcrypt-hashed passwords
- Short-lived JWT access tokens + rotating opaque refresh tokens (hashed at rest, never stored in plaintext)
- Uniform JSON response envelope for every endpoint, success or failure
- Async SQLAlchemy 2.x + Alembic migrations
- `/health` endpoint reporting live database connectivity

## Tech Stack

| Concern | Choice |
|---|---|
| Web framework | FastAPI |
| Database | PostgreSQL (via Docker Compose) |
| ORM | SQLAlchemy 2.x (async, `asyncpg` driver) |
| Migrations | Alembic |
| Password hashing | `bcrypt` (direct, no `passlib`) |
| Tokens | `PyJWT` (access) + `secrets`/`hashlib` (refresh) |
| Dependency management | `uv` |

## Architecture

The `app/` package is organized in three layers, each with a single responsibility:

```
Route (app/routers/)       HTTP only: parse request, call a service, wrap the result in APIResponse.
      │
      ▼
Service (app/services/)    Business rules: duplicate-email checks, credential verification,
      │                    refresh-token rotation. Raises HTTPException on business failures.
      ▼                    Owns the transaction boundary (one db.commit() per operation).
Repository (app/repositories/)  Data access only: SQLAlchemy queries/mutations. No business
                                 logic, no commits.
```

**Why this split:** routes stay thin and easy to read, business logic is centralized and can be unit-tested without spinning up HTTP, and repositories can be swapped or mocked without touching business rules. `/health` is intentionally excluded from this layering — it's a single infrastructure check, not a business flow, so it talks to the database directly in its router.

**Transaction rule:** repositories only `add()`/query/mutate; the *service* calls `db.commit()` once per logical operation. This keeps multi-step flows (e.g. revoking an old refresh token and inserting a new one during `/auth/refresh`) atomic — both succeed or both roll back together.

## Folder Structure

```
app/
├── main.py                        FastAPI app: registers routers + global exception handlers
├── config.py                      Settings loaded from .env (pydantic-settings)
├── database.py                    Async engine, session factory, declarative Base
├── dependencies.py                FastAPI dependency providers (get_db, get_auth_service)
│
├── routers/                        ── Route layer ──
│   ├── auth.py                    POST /auth/register, /auth/login, /auth/refresh
│   └── health.py                  GET /health (DB connectivity check)
│
├── services/                       ── Service layer ──
│   └── auth_service.py            AuthService: register / login / refresh_token business logic
│
├── repositories/                   ── Repository layer ──
│   ├── user_repository.py         User queries (get_by_email, get_by_id, create)
│   └── refresh_token_repository.py RefreshToken queries (get_by_token_hash, create, revoke)
│
├── models/                        SQLAlchemy ORM models (User, RefreshToken)
├── schemas/                       Pydantic request/response models
│   ├── user.py                   UserCreate, UserOut
│   ├── auth.py                   LoginRequest, RefreshRequest, TokenResponse
│   ├── health.py                 HealthResponse
│   └── response.py               APIResponse[T] — the shared envelope
│
└── core/                          Cross-cutting building blocks, used by any layer
    ├── security.py                bcrypt hashing, JWT create/decode, refresh-token generation/hashing
    ├── enums.py                   ResponseType (RESULT / ERROR)
    ├── messages.py                All user-facing success/error message strings
    └── errors.py                  Global exception handlers (HTTPException, validation, 500)

alembic/                          Migration environment + versioned migration scripts
docker-compose.yml                Local PostgreSQL service
```

## Response Envelope

Every endpoint — success, expected error (409/401/503), validation error (422), or unhandled crash (500) — returns the same shape, via `app.schemas.response.APIResponse` and the global handlers in `app/core/errors.py`:

```json
{
  "type": "RESULT",
  "message": "Login successful",
  "result": { "access_token": "...", "refresh_token": "...", "token_type": "bearer" },
  "error": null,
  "code": 200
}
```

On failure, `type` is `"ERROR"`, `result` is `null`, and `error` carries the detail (a string for expected errors, a list of `{field, message}` objects for validation errors).

## Data Model

- **`users`** — `id` (UUID), `email` (unique), `hashed_password`, `is_active`, `created_at`
- **`refresh_tokens`** — `id` (UUID), `user_id` (FK → users, cascade delete), `token_hash` (sha256 of the raw token — the raw value is never persisted), `expires_at`, `created_at`, `revoked`

Refresh tokens rotate: each successful `/auth/refresh` call revokes the token it was given and issues a brand-new one, limiting the damage window if a refresh token is ever leaked.

## Getting Started

**Prerequisites:** [uv](https://github.com/astral-sh/uv), Docker.

```bash
# 1. Install dependencies
uv sync

# 2. Configure environment
cp .env.example .env   # adjust JWT_SECRET_KEY etc. as needed

# 3. Start PostgreSQL
docker compose up -d

# 4. Apply migrations
uv run alembic upgrade head

# 5. Run the API
uv run uvicorn app.main:app --reload
```

The API is now available at `http://127.0.0.1:8000`, with interactive docs at `http://127.0.0.1:8000/docs`.

## API Reference

| Method | Path | Description |
|---|---|---|
| POST | `/auth/register` | Create a user. `{email, password}` → `201` |
| POST | `/auth/login` | Authenticate. `{email, password}` → `200` with access + refresh tokens |
| POST | `/auth/refresh` | Rotate tokens. `{refresh_token}` → `200` with a new access + refresh token pair |
| GET | `/health` | Reports API + database status |

## Configuration

Environment variables (see `.env.example`):

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | Async SQLAlchemy connection string (`postgresql+asyncpg://...`) |
| `JWT_SECRET_KEY` | Secret used to sign access tokens — keep this out of version control |
| `JWT_ALGORITHM` | JWT signing algorithm (default `HS256`) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Access token lifetime |
| `REFRESH_TOKEN_EXPIRE_DAYS` | Refresh token lifetime |

## Migrations

```bash
uv run alembic revision --autogenerate -m "description"   # create a new migration
uv run alembic upgrade head                                 # apply pending migrations
uv run alembic downgrade -1                                  # roll back one migration
```

## Out of Scope (for now)

No email verification, password reset, rate limiting, or protected/authenticated routes yet — `decode_access_token` in `app/core/security.py` is already in place for when a protected route is added.