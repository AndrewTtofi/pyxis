# Tameio

Built for BoC Fintech Hackathon 7.0 (Nicosia, 27–29 Nov 2026).

| Folder | What |
| --- | --- |
| `web/` | Next.js (App Router, TypeScript), Tailwind, shadcn/ui, Recharts |
| `api/` | Python 3.12, FastAPI, SQLAlchemy + Postgres, Alembic |
| `deploy/` | Production compose (Caddy + web + api + Postgres) for a single VM |
| `docs/` | API notes and deploy instructions |

## Quick start (everything in Docker)

```bash
cp .env.example .env          # MOCK_MODE=true works with no keys
docker compose up --build
```

- Web: http://localhost:3000 (shows API and database status)
- API: http://localhost:8000/health · docs at http://localhost:8000/docs

## Native dev (faster reloads)

Prereqs: Docker, Node 26+, pnpm, [uv](https://docs.astral.sh/uv/) (`brew install uv`).

```bash
docker compose up -d db                       # Postgres on :5432

cd api
uv sync                                       # installs Python 3.12 + deps
uv run alembic upgrade head
uv run uvicorn app.main:app --reload          # http://localhost:8000

cd ../web
pnpm install
pnpm dev                                      # http://localhost:3000
```

## Checks

```bash
cd api && uv run ruff check . && uv run ruff format --check . && uv run pytest
cd web && pnpm lint && pnpm typecheck && pnpm build
```

## Database migrations

```bash
cd api
uv run alembic revision --autogenerate -m "describe change"   # after editing models
uv run alembic upgrade head
```

The API container runs `alembic upgrade head` on start.

## Deploy

Single VM (AWS Lightsail) with Docker and automatic HTTPS: see [`docs/deploy.md`](docs/deploy.md).

```bash
DEPLOY_HOST=ubuntu@<static-ip> DEPLOY_KEY=~/.ssh/lightsail.pem deploy/deploy.sh
```

## Configuration

All settings come from environment variables; see [`.env.example`](.env.example).
`MOCK_MODE=true` switches every external integration to local fixtures.
Never commit `.env`.

## Licence

This project is licensed under [CC BY-SA 4.0](LICENSE), as the hackathon rules require.
Third-party dependencies keep their own licences (e.g. shadcn/ui components and Next.js are MIT).
