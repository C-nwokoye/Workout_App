import os
import sqlite3
from datetime import datetime
from app.models import (
    CompletedExercise, CompletedSet, CompletedWorkout, TrainingGoal, Workout, WorkoutExercise, WorkoutType,
    to_utc_iso, utc_now_iso,
)
from app.exercises import EXERCISES
from itertools import groupby

DEFAULT_DB_PATH = "workout_history.db"
DEFAULT_USER_ID = 1 # seeded so the app works before accounts/login exist

def get_db_path() -> str:
    # read on every call (not at import) so tests and deployments can point at a different database
    return os.environ.get("WORKOUT_DB_PATH", DEFAULT_DB_PATH)

def get_connection(db_path: str | None = None) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path or get_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON") # ensures that foreign keys reference a record that actually exists
    return conn

def initialize_full_schema(db_path: str | None = None) -> None:
    conn = get_connection(db_path)
    with conn:
        cur = conn.cursor()
        cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        created_at TEXT NOT NULL
        )
        """)
        cur.execute("INSERT OR IGNORE INTO users (id, name, created_at) VALUES (?, ?, ?)",
                    (DEFAULT_USER_ID, "default", utc_now_iso()))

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
        # AUTOINCREMENT so ids of a deleted (regenerated) program are never reused for a different one
        cur.execute("""
        CREATE TABLE IF NOT EXISTS programs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        week_start TEXT NOT NULL,
        week_end TEXT NOT NULL,
        generated_at TEXT NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users(id)
        )
        """)
        cur.execute("""
        CREATE TABLE IF NOT EXISTS program_days (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        program_id INTEGER NOT NULL,
        position INTEGER NOT NULL,
        workout_type TEXT NOT NULL,
        FOREIGN KEY (program_id) REFERENCES programs(id) ON DELETE CASCADE
        )
        """)
        cur.execute("""
        CREATE TABLE IF NOT EXISTS program_exercises (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        program_day_id INTEGER NOT NULL,
        position INTEGER NOT NULL,
        exercise_id TEXT NOT NULL,
        emphasis TEXT NOT NULL,
        sets INTEGER NOT NULL,
        min_reps INTEGER NOT NULL,
        max_reps INTEGER NOT NULL,
        rest_seconds INTEGER NOT NULL,
        recommended_weight REAL,
        FOREIGN KEY (program_day_id) REFERENCES program_days(id) ON DELETE CASCADE
        )
        """)

        cur.execute("""
        CREATE TABLE IF NOT EXISTS completed_workouts (
        id INTEGER PRIMARY KEY,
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
        id INTEGER PRIMARY KEY,
        completed_workout_id INTEGER NOT NULL,
        exercise_id TEXT NOT NULL,
        emphasis TEXT NOT NULL,
        sets INTEGER NOT NULL,
        min_reps INTEGER NOT NULL,
        max_reps INTEGER NOT NULL,
        rest_seconds INTEGER NOT NULL,
        recommended_weight REAL,
        FOREIGN KEY (completed_workout_id) REFERENCES completed_workouts(id)
        )
        """) # foreign keys reference data in a separate table; similar to a pointer in python
        cur.execute("""
        CREATE TABLE IF NOT EXISTS completed_sets (
        id INTEGER PRIMARY KEY,
        completed_exercise_id INTEGER NOT NULL,
        reps INTEGER NOT NULL,
        weight REAL NOT NULL,
        FOREIGN KEY (completed_exercise_id) REFERENCES completed_exercises(id)
        )
        """)
        _migrate_older_databases(cur)
        # a program day can be logged at most once (NULLs, i.e. workouts not tied to a program, don't clash)
        cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS completed_workouts_program_day ON completed_workouts(program_day_id)")
    conn.close()

def _add_column_if_missing(cur: sqlite3.Cursor, table: str, column: str, definition: str) -> bool:
    columns = {row["name"] for row in cur.execute(f"PRAGMA table_info({table})")}
    if column in columns:
        return False
    cur.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
    return True

def _migrate_older_databases(cur: sqlite3.Cursor) -> None:
    # CREATE TABLE IF NOT EXISTS leaves existing tables alone, so columns added later are patched in here.
    # SQLite can't add NOT NULL columns without a default, so these are nullable and backfilled instead

    # old rows are left NULL; loading falls back to the number of sets performed
    _add_column_if_missing(cur, "completed_exercises", "sets", "INTEGER")

    # history from before users existed belongs to the default user
    if _add_column_if_missing(cur, "completed_workouts", "user_id", "INTEGER REFERENCES users(id)"):
        cur.execute("UPDATE completed_workouts SET user_id = ?", (DEFAULT_USER_ID,))
    _add_column_if_missing(cur, "completed_workouts", "program_day_id", "INTEGER REFERENCES program_days(id)")

    # completed_at is when the workout was performed (may be client supplied);
    # created_at is when the server saved it. older databases only have completed_at
    if _add_column_if_missing(cur, "completed_workouts", "created_at", "TEXT"):
        cur.execute("UPDATE completed_workouts SET created_at = completed_at")

    # older rows were stamped with naive local time; convert them to the UTC format so ordering stays correct
    # (a naive datetime's astimezone() assumes this machine's local timezone, which is how they were created)
    for row in cur.execute("SELECT id, completed_at, created_at FROM completed_workouts").fetchall():
        completed_at, created_at = (datetime.fromisoformat(row["completed_at"]), datetime.fromisoformat(row["created_at"]))
        if completed_at.tzinfo is None or created_at.tzinfo is None:
            cur.execute("UPDATE completed_workouts SET completed_at = ?, created_at = ? WHERE id = ?",
                        (to_utc_iso(completed_at), to_utc_iso(created_at), row["id"]))

def _insert_completed_workout(conn: sqlite3.Connection, user_id: int, program_day_id: int | None, workout_type: str, completed_at: str, created_at: str) -> int:
    cur = conn.cursor()
    cur.execute("INSERT INTO completed_workouts (user_id, program_day_id, workout_type, completed_at, created_at) VALUES (?, ?, ?, ?, ?)",
                (user_id, program_day_id, workout_type, completed_at, created_at))
    return cur.lastrowid # contians the auto assigned id of the row we just added. only for INSERT
    

def _insert_completed_exercise(conn: sqlite3.Connection, completed_workout_id: int, exercise_id: str, emphasis: str, sets: int, min_reps: int, max_reps: int, rest_seconds: int, recommended_weight: float | None) -> int:
    # want to keep the function "dumb" such that it only needs values and does not need to know the structure of our python objects
    cur = conn.cursor()
    cur.execute("INSERT INTO completed_exercises (completed_workout_id, exercise_id, emphasis, sets, min_reps, max_reps, rest_seconds, recommended_weight) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (completed_workout_id, exercise_id, emphasis, sets, min_reps, max_reps, rest_seconds, recommended_weight))
    return cur.lastrowid

def _insert_completed_set(conn: sqlite3.Connection, completed_exercise_id: int, reps: int, weight: float) -> int:
    cur = conn.cursor()
    cur.execute("INSERT INTO completed_sets (completed_exercise_id, reps, weight) VALUES (?, ?, ?)", (completed_exercise_id, reps, weight))
    return cur.lastrowid

# program_day_id links the log to the program day it was prescribed by, if any
def save_completed_workout(completed_workout: CompletedWorkout, user_id: int, program_day_id: int | None = None, db_path: str | None = None) -> int:
    conn = get_connection(db_path)
    with conn:
        workout_id = _insert_completed_workout(conn, user_id, program_day_id, completed_workout.workout.workout_type.value, completed_workout.completed_at, utc_now_iso())
        for ce in completed_workout.completed_exercises:
            task = ce.workout_exercise
            exercise_id = _insert_completed_exercise(conn, workout_id, task.exercise.id, task.emphasis.value, task.sets, task.min_reps, task.max_reps, task.rest_seconds, task.recommended_weight)
            for cs in ce.completed_sets:
                _insert_completed_set(conn, exercise_id, cs.reps, cs.weight)
    conn.close()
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
    WHERE completed_workouts.id = ?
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


def load_full_history(user_id: int, db_path: str | None = None) -> list[CompletedWorkout]:
    conn = get_connection(db_path)
    workout_history = []
    with conn:
        cur = conn.cursor()
        # oldest first: the generator walks the history in reverse to find the most recent instance of an exercise
        cur.execute("SELECT id FROM completed_workouts WHERE user_id = ? ORDER BY completed_at, id", (user_id,))
        cw_ids = [item["id"] for item in cur.fetchall()]
        for cw_id in cw_ids:
            rows = _load_workout(conn, cw_id) # loads a single completed_workout object
            cw = _reconstruct_completed_workout(rows)
            workout_history.append(cw)
    conn.close()
    return workout_history




