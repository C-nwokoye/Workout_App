# Workout App

Generates a weekly strength/hypertrophy program from a user's profile (equipment, preferences) and recommends
weights using their logged workout history (progressive overload). Back end is FastAPI + SQLite; front end is
React + TypeScript (Vite) in `web/`.

## Setup

Requires Python 3.12+.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run

```bash
uvicorn api.routes:app --reload
```

Interactive API docs: http://127.0.0.1:8000/docs

The database file defaults to `workout_history.db` in the working directory. Set `WORKOUT_DB_PATH` to use a
different file. Tables are created (and older databases migrated) when the server starts.

### Front end

Requires Node 20+. With the API running, in a second terminal:

```bash
cd web
npm install
npm run dev
```

Open http://localhost:5173. The Vite dev server forwards `/api/...` requests to the API at
`http://127.0.0.1:8000` (see `web/vite.config.ts`), so the API needs no CORS setup.

## Test

```bash
pytest
```

Tests use a temporary database per test and never touch `workout_history.db`.

## Layout

| Path | What it holds |
|---|---|
| `app/` | Plain-Python domain layer: models, exercise catalog, templates, generator, storage, and the program service. Must not import pydantic, fastapi, or `api/` (enforced by `tests/test_architecture.py`). |
| `api/` | FastAPI routes and Pydantic schemas. Converts requests into domain objects and domain objects into responses. |
| `tests/` | pytest suite. |
| `web/` | React + TypeScript front end. `src/api/` holds the typed API client (types mirror `api/schemas.py`); `src/components/` holds the screens. |

## Using the API

There is no login yet. A default user with id `1` is created automatically; create more with `POST /users`.

1. `GET /options` and `GET /exercises`: values for building the profile form.
2. `PUT /users/1/profile`: save the profile.
3. `GET /users/1/program/current`: this week's program. A new one is generated when the previous week ends.
   Weeks run back to back; after a gap longer than a week, the new week starts from now. Changing the profile
   regenerates the current week only if none of its days have been logged yet.
4. `POST /users/1/program/days/{day_id}/log`: log a day. Send the sets performed for each
   `program_exercise_id` (the exercise `id` in the program), plus an optional `completed_at` with a timezone
   offset. Leaving out an exercise counts as skipping it. Each day can be logged once.
5. `GET /users/1/history`: logged workouts, oldest first.
