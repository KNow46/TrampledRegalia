# Trampled Regalia

FastAPI + SQLModel backend and Vue 3 frontend, with e-mail and Google sign-in.

## Requirements

- [uv](https://docs.astral.sh/uv/) (Python 3.12)
- Node.js 22.18+ or 24.12+

## Run locally

Backend, on http://localhost:8000 (API docs at `/docs`):

```bash
cd backend
uv sync --dev
cp .env.example .env      # set BACKEND_SECRET_KEY: openssl rand -hex 32
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --timeout-graceful-shutdown 3   # open live streams would block a reload
```

Frontend, on http://localhost:5173, in a second terminal:

```bash
cd frontend
npm install
cp .env.example .env      # set VITE_GOOGLE_CLIENT_ID, or leave it empty
npm run dev
```

To see confirmation e-mails locally, run Mailpit and open http://localhost:8025:

```bash
docker run --rm -p 1025:1025 -p 8025:8025 axllent/mailpit
```

## Checks

```bash
cd backend && uv run pre-commit run --all-files && uv run pytest
cd frontend && npm run check && npm run build
```

## Languages

English and Polish. The choice is stored on the account (`users.language`) and used for the interface and e-mails.
To add a language: a locale file and flag in `frontend/src/i18n/`, and the name and e-mail texts in the backend
(`app/core/language.py`, `app/services/auth.py`).

## Install as an app

The "Install app" button appears where the browser allows it, which needs HTTPS or `localhost`. Name and colors
are in `frontend/public/manifest.webmanifest`; replace the placeholder icons next to it with your own.

## Database

- New migration after changing models (in `backend/`): `uv run alembic revision --autogenerate -m "describe-change"`
- Apply migrations: `uv run alembic upgrade head`
- Delete all local data, keep the schema: `make clean-db`
- Create a development world (30x30, four players (to the admin one is an enemy, one an ally, one neutral), an army each for the admin and the enemy, admin account, gold territories): `make seed-world`. The passwords are printed once.

## Admin panel

http://localhost:8000/admin, for users with `is_admin`. Log in with e-mail and password (not Google).

## Branches

Work on `dev` (or branches from it) and merge into `main` through a pull request.

## CI/CD: GitHub Actions

`.github/workflows/ci-cd.yaml` checks backend and frontend on pull requests and pushes to `dev` and `main`.
A push to `main` also deploys, once deployment is switched on. The server runs the app with Docker Compose:
Caddy serves the frontend and forwards `/api` to the backend; SQLite lives in the volume `trampled-regalia_data`.

### Set up the server (Linux)

1. Install Docker, and add your user to the group: `sudo usermod -aG docker $USER`, then log in again.
2. Create `~/env/trampled-regalia.env` from `deploy/.env.example` and fill it in.
3. In the repository, open **Settings → Actions → Runners → New self-hosted runner** and follow the steps,
   in its own directory, as the same user. Give it the label `trampled-regalia`:
   `./config.sh --url <repo> --token <token> --labels trampled-regalia`
4. Run it as a service: `sudo ./svc.sh install $USER && sudo ./svc.sh start`
5. In **Settings → Secrets and variables → Actions → Variables**, add `DEPLOY_ENABLED` = `true`.
6. Push to `main`, or re-run the last workflow run.

### Make it public

The app listens on `127.0.0.1:8080` (`WEB_PORT`). The easiest way to get HTTPS on your own domain without
opening ports is a [Cloudflare Tunnel](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/)
pointing at `http://localhost:8080`. Set `PUBLIC_URL` to that address and re-run the deployment.
For Google sign-in, add it to the authorized JavaScript origins of your OAuth client.

### Good to know

- Whoever can push to the repository can run code on the server. Keep it private.
- Migrations run on every deployment. A failed deployment is not rolled back: revert the commit and push.
- Back up the database, on the server:
  `docker compose -p trampled-regalia cp backend:/data/app.db ~/trampled-regalia-backup.db`
