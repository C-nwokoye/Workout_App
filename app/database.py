import os
from contextlib import contextmanager
from typing import Iterator
import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from app.models import (
    CompletedExercise, CompletedSet, CompletedWorkout, TrainingGoal, Workout, WorkoutExercise, WorkoutType,
    utc_now_iso,
)
from app.exercises import EXERCISES
from itertools import groupby

# matches docker-compose.yml; deployments set DATABASE_URL to the Neon connection string
DEFAULT_DATABASE_URL = "postgresql://workout:workout@localhost:5432/workout"

def get_database_url() -> str:
    # read on every call (not at import) so tests and deployments can point at a different database
    return os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL)

# one pool per database url; opening a connection (especially to Neon, over TLS) is slow, so they are reused
_pools: dict[str, ConnectionPool] = {}

def _get_pool(db_url: str) -> ConnectionPool:
    if db_url not in _pools:
        _pools[db_url] = ConnectionPool(
            db_url,
            min_size=1,
            max_size=5,
            # rows come back as dicts, so columns are read by name: row["id"]
            # prepare_threshold=None turns off server-side prepared statements, which Neon's pooler doesn't support
            kwargs={"row_factory": dict_row, "prepare_threshold": None},
            # Neon suspends idle databases and drops their connections; check each one before handing it out
            check=ConnectionPool.check_connection,
            open=True,
        )
    return _pools[db_url]

def close_pools() -> None:
    for pool in _pools.values():
        pool.close()
    _pools.clear()

@contextmanager
def get_connection(db_url: str | None = None) -> Iterator[psycopg.Connection]:
    # commits when the block ends normally, rolls back if it raises, then returns the connection to the pool
    with _get_pool(db_url or get_database_url()).connection() as conn:
        yield conn

def initialize_full_schema(db_url: str | None = None) -> None:
    with get_connection(db_url) as conn:
        cur = conn.cursor()
        # accounts are created with python -m app.accounts; usernames are stored lowercase
        cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
        id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        username TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        created_at TEXT NOT NULL
        )
        """)
        # one row per logged-in browser; the token is the value of the session cookie
        cur.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
        token TEXT PRIMARY KEY,
        user_id INTEGER NOT NULL,
        created_at TEXT NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
        """)

        # one profile per user; the set fields live in their own tables, one row per value
        cur.execute("""
        CREATE TABLE IF NOT EXISTS user_profiles (
        user_id INTEGER PRIMARY KEY,
        goal TEXT NOT NULL,
        experience TEXT NOT NULL,
        days_per_week INTEGER NOT NULL,
        max_workout_minutes INTEGER NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users(id)
        )
        """)
        cur.execute("""
        CREATE TABLE IF NOT EXISTS user_profile_equipment (
        user_id INTEGER NOT NULL,
        equipment TEXT NOT NULL,
        PRIMARY KEY (user_id, equipment),
        FOREIGN KEY (user_id) REFERENCES user_profiles(user_id) ON DELETE CASCADE
        )
        """)
        cur.execute("""
        CREATE TABLE IF NOT EXISTS user_profile_exercises (
        user_id INTEGER NOT NULL,
        exercise_id TEXT NOT NULL,
        preference TEXT NOT NULL CHECK (preference IN ('excluded', 'avoided', 'preferred')),
        PRIMARY KEY (user_id, exercise_id, preference),
        FOREIGN KEY (user_id) REFERENCES user_profiles(user_id) ON DELETE CASCADE
        )
        """)

        # a saved weekly program: programs -> program_days -> program_exercises
        # identity sequences never hand out an id twice, so a deleted (regenerated) program's ids aren't reused
        cur.execute("""
        CREATE TABLE IF NOT EXISTS programs (
        id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        user_id INTEGER NOT NULL,
        week_start TEXT NOT NULL,
        week_end TEXT NOT NULL,
        generated_at TEXT NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users(id)
        )
        """)
        cur.execute("""
        CREATE TABLE IF NOT EXISTS program_days (
        id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        program_id INTEGER NOT NULL,
        position INTEGER NOT NULL,
        workout_type TEXT NOT NULL,
        FOREIGN KEY (program_id) REFERENCES programs(id) ON DELETE CASCADE
        )
        """)
        cur.execute("""
        CREATE TABLE IF NOT EXISTS program_exercises (
        id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        program_day_id INTEGER NOT NULL,
        position INTEGER NOT NULL,
        exercise_id TEXT NOT NULL,
        emphasis TEXT NOT NULL,
        sets INTEGER NOT NULL,
        min_reps INTEGER NOT NULL,
        max_reps INTEGER NOT NULL,
        rest_seconds INTEGER NOT NULL,
        recommended_weight DOUBLE PRECISION,
        FOREIGN KEY (program_day_id) REFERENCES program_days(id) ON DELETE CASCADE
        )
        """)

        cur.execute("""
        CREATE TABLE IF NOT EXISTS completed_workouts (
        id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        user_id INTEGER NOT NULL,
        program_day_id INTEGER,
        workout_type TEXT NOT NULL,
        completed_at TEXT NOT NULL,
        created_at TEXT NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users(id),
        FOREIGN KEY (program_day_id) REFERENCES program_days(id)
        )
        """)
        cur.execute("""
        CREATE TABLE IF NOT EXISTS completed_exercises (
        id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        completed_workout_id INTEGER NOT NULL,
        exercise_id TEXT NOT NULL,
        emphasis TEXT NOT NULL,
        sets INTEGER NOT NULL,
        min_reps INTEGER NOT NULL,
        max_reps INTEGER NOT NULL,
        rest_seconds INTEGER NOT NULL,
        recommended_weight DOUBLE PRECISION,
        FOREIGN KEY (completed_workout_id) REFERENCES completed_workouts(id)
        )
        """) # foreign keys reference data in a separate table; similar to a pointer in python
        cur.execute("""
        CREATE TABLE IF NOT EXISTS completed_sets (
        id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        completed_exercise_id INTEGER NOT NULL,
        reps INTEGER NOT NULL,
        weight DOUBLE PRECISION NOT NULL,
        FOREIGN KEY (completed_exercise_id) REFERENCES completed_exercises(id)
        )
        """)
        # a program day can be logged at most once (NULLs, i.e. workouts not tied to a program, don't clash)
        cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS completed_workouts_program_day ON completed_workouts(program_day_id)")

# each insert returns the auto assigned id of the row it added (RETURNING id)
def _insert_completed_workout(conn: psycopg.Connection, user_id: int, program_day_id: int | None, workout_type: str, completed_at: str, created_at: str) -> int:
    return conn.execute("INSERT INTO completed_workouts (user_id, program_day_id, workout_type, completed_at, created_at) VALUES (%s, %s, %s, %s, %s) RETURNING id",
                        (user_id, program_day_id, workout_type, completed_at, created_at)).fetchone()["id"]

def _insert_completed_exercise(conn: psycopg.Connection, completed_workout_id: int, exercise_id: str, emphasis: str, sets: int, min_reps: int, max_reps: int, rest_seconds: int, recommended_weight: float | None) -> int:
    # want to keep the function "dumb" such that it only needs values and does not need to know the structure of our python objects
    return conn.execute("INSERT INTO completed_exercises (completed_workout_id, exercise_id, emphasis, sets, min_reps, max_reps, rest_seconds, recommended_weight) VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
                        (completed_workout_id, exercise_id, emphasis, sets, min_reps, max_reps, rest_seconds, recommended_weight)).fetchone()["id"]

def _insert_completed_set(conn: psycopg.Connection, completed_exercise_id: int, reps: int, weight: float) -> int:
    return conn.execute("INSERT INTO completed_sets (completed_exercise_id, reps, weight) VALUES (%s, %s, %s) RETURNING id",
                        (completed_exercise_id, reps, weight)).fetchone()["id"]

# program_day_id links the log to the program day it was prescribed by, if any
def save_completed_workout(completed_workout: CompletedWorkout, user_id: int, program_day_id: int | None = None, db_url: str | None = None) -> int:
    with get_connection(db_url) as conn: # one transaction: a failure part way through saves nothing
        workout_id = _insert_completed_workout(conn, user_id, program_day_id, completed_workout.workout.workout_type.value, completed_workout.completed_at, utc_now_iso())
        for ce in completed_workout.completed_exercises:
            task = ce.workout_exercise
            exercise_id = _insert_completed_exercise(conn, workout_id, task.exercise.id, task.emphasis.value, task.sets, task.min_reps, task.max_reps, task.rest_seconds, task.recommended_weight)
            for cs in ce.completed_sets:
                _insert_completed_set(conn, exercise_id, cs.reps, cs.weight)
    return workout_id

def _load_workout(conn, workout_id):
    cur = conn.cursor()
    cur.execute("""
    SELECT
    completed_workouts.id AS workout_id,
    completed_workouts.program_day_id,
    completed_workouts.workout_type,
    completed_workouts.completed_at,
    completed_exercises.id AS exercise_row_id,
    completed_exercises.exercise_id,
    completed_exercises.emphasis,
    completed_exercises.sets,
    completed_exercises.min_reps,
    completed_exercises.max_reps,
    completed_exercises.rest_seconds,
    completed_exercises.recommended_weight,
    completed_sets.reps,
    completed_sets.weight
    FROM completed_workouts
    LEFT JOIN completed_exercises ON completed_exercises.completed_workout_id = completed_workouts.id
    LEFT JOIN completed_sets ON completed_sets.completed_exercise_id = completed_exercises.id
    WHERE completed_workouts.id = %s
    ORDER BY completed_exercises.id, completed_sets.id
    """, (workout_id,))
    return cur.fetchall()

def _reconstruct_completed_workout(rows):
    if not rows:
        return None

    first = rows[0]
    workout_type = WorkoutType(first["workout_type"])
    completed_at = first["completed_at"]

    completed_exercises = []

    # LEFT JOINs keep workouts with no exercises (one row with exercise columns NULL)
    # and exercises with no sets (one row with set columns NULL) instead of silently dropping them
    exercise_rows = [row for row in rows if row["exercise_row_id"] is not None]

    for exercise_row_id, group in groupby(exercise_rows, key=lambda r: r["exercise_row_id"]):
        group = list(group)  # groupby gives you a one-time-use iterator; materialize it into a list
        first_row_in_group = group[0]
        set_rows = [row for row in group if row["reps"] is not None]

        workout_exercise = WorkoutExercise(
            exercise=EXERCISES[first_row_in_group["exercise_id"]],
            emphasis=TrainingGoal(first_row_in_group["emphasis"]),
            # rows saved before the sets column existed have NULL; fall back to the number of sets performed
            sets=first_row_in_group["sets"] if first_row_in_group["sets"] is not None else len(set_rows),
            min_reps=first_row_in_group["min_reps"],
            max_reps=first_row_in_group["max_reps"],
            rest_seconds=first_row_in_group["rest_seconds"],
            recommended_weight=first_row_in_group["recommended_weight"],
        )

        completed_sets = [
            CompletedSet(reps=row["reps"], weight=row["weight"])
            for row in set_rows
        ]

        completed_exercises.append(
            CompletedExercise(
                workout_exercise=workout_exercise,
                completed_sets=completed_sets,
            )
        )

    workout = Workout(
        workout_type=workout_type,
        exercises=[ce.workout_exercise for ce in completed_exercises],
    )

    return CompletedWorkout(
        workout=workout,
        completed_exercises=completed_exercises,
        completed_at=completed_at,
        id=first["workout_id"],
        program_day_id=first["program_day_id"],
    )


def load_full_history(user_id: int, db_url: str | None = None) -> list[CompletedWorkout]:
    workout_history = []
    with get_connection(db_url) as conn:
        cur = conn.cursor()
        # oldest first: the generator walks the history in reverse to find the most recent instance of an exercise
        cur.execute("SELECT id FROM completed_workouts WHERE user_id = %s ORDER BY completed_at, id", (user_id,))
        cw_ids = [item["id"] for item in cur.fetchall()]
        for cw_id in cw_ids:
            rows = _load_workout(conn, cw_id) # loads a single completed_workout object
            cw = _reconstruct_completed_workout(rows)
            workout_history.append(cw)
    return workout_history
