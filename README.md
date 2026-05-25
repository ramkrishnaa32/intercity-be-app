# InterCity Backend (MVP)

FastAPI + PostgreSQL/PostGIS backend for the InterCity shared-travel platform.

This commit is the **scaffold only** — directory layout, models, DB wiring,
Alembic, Docker, and a `/health` endpoint. No business endpoints yet.

## Stack

- Python 3.12
- FastAPI + Uvicorn
- SQLAlchemy 2.x + Alembic
- PostgreSQL 15 + PostGIS 3.4 (`postgis/postgis:15-3.4`)
- GeoAlchemy2 (spatial columns)
- Pydantic v2 + `pydantic-settings`

## Layout

```
app/
  api/         FastAPI routers (auth, users, trips, bookings) — stubs
  config/      Settings (pydantic-settings, reads .env)
  db/          SQLAlchemy engine, session, Base
  middleware/  (placeholder)
  models/      ORM models: User, Trip (PostGIS), Booking
  schemas/     Pydantic request/response models (stubs)
  services/    Business logic (stubs)
  utils/       (placeholder)
  main.py      App factory + /health
alembic/       Migrations (0001 enables PostGIS extension)
tests/         Pytest + FastAPI TestClient
```

## Quick start (local)

### 1. Start Postgres + PostGIS

```bash
docker compose up -d postgres
```

This pulls `postgis/postgis:15-3.4` and exposes it on `localhost:5433`
(host port 5433 → container 5432; user/password/db all `intercity`). Port
5433 is used because 5432 is commonly already taken by a system Postgres.

### 2. Python env + deps

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

### 3. Migrate

```bash
alembic upgrade head
```

The bundled `0001_enable_postgis` migration installs the PostGIS extension.
Once you start adding models / fields, generate a new revision:

```bash
alembic revision --autogenerate -m "create core tables"
alembic upgrade head
```

> Note: GeoAlchemy2 ships its own Alembic helpers. If autogenerate emits
> noisy `spatial_ref_sys` diffs, the `include_object` hook in `alembic/env.py`
> already filters it out.

### 4. Run the API

```bash
uvicorn app.main:app --reload
```

- Docs: <http://localhost:8000/docs>
- Health: <http://localhost:8000/health>

### 5. Run everything in Docker

```bash
docker compose --profile full up --build
```

This starts both `postgres` and `api` (with hot reload via mounted volumes).

## Tests

```bash
pytest
```

The bundled tests only smoke-check the app factory and OpenAPI — no DB needed.

## Lint

```bash
ruff check .
ruff format .
```

## Conventions

- All primary keys are UUIDs (`app/models/_mixins.py`).
- All tables get `created_at` / `updated_at` from `TimestampMixin`.
- Spatial columns use `Geography(POINT, srid=4326)` so distance queries are
  in metres without per-call casts. Each trip stores both denormalised
  `lat/lng` and a `geography` point — keep them in sync in the service layer.
- Migrations live in `alembic/versions/` and are sequenced as
  `NNNN_short_slug.py`.

## Roadmap (next milestones)

1. Auth: OTP request/verify, JWT issuance, `get_current_user` dependency.
2. Users: profile read/update.
3. Trips: create, search (PostGIS `ST_DWithin` on source + destination), detail.
4. Bookings: seat reservation with transactional seat-count decrement.
5. Notifications: FCM push on booking events.
