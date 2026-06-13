# ADX User System

This project is the standalone user-facing reporting system extracted from the original combined workspace.

## Purpose

`adx-user-system` is responsible for:

- user login and session handling
- user, account, node, and site visibility management
- syncing already-available report data from the mid-platform
- rendering permission-filtered reports for end users

It does not fetch raw Google Ad Manager data directly. That work remains on the mid-platform / node side.

## Layout

- `backend/`: FastAPI backend, SQLite models, migrations, auth, sync, reports, and permissions
- `frontend/`: React + Vite frontend for login, permissions, sync jobs, and report pages
- `deploy/`: VPS deployment notes and sample service / nginx / env files
- `docs/`: user-system handoff and design notes

## Local Run

Backend:

```powershell
cd backend
python -m alembic upgrade head
python -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

Frontend:

```powershell
cd frontend
npm install
npm run dev
```

Default local URLs:

- frontend: `http://127.0.0.1:4173`
- backend: `http://127.0.0.1:8001`

## Important Boundary

If reports look empty, first confirm the mid-platform actually has data for the requested business date. `adx-user-system` only syncs and displays data that already exists upstream.
