# saving and loading weekly programs
import sqlite3
from itertools import groupby

from app.database import get_connection
from app.exercises import EXERCISES
from app.models import TrainingGoal, Workout, WorkoutExercise, WorkoutProgram, WorkoutType

# program must already have week_start, week_end, and generated_at set; returns the new program id
def save_program(user_id: int, program: WorkoutProgram, db_path: str | None = None) -> int:
    conn = get_connection(db_path)
    with conn:
        cur = conn.execute("INSERT INTO programs (user_id, week_start, week_end, generated_at) VALUES (?, ?, ?, ?)",
                           (user_id, program.week_start, program.week_end, program.generated_at))
        program_id = cur.lastrowid
        for day_position, workout in enumerate(program.workouts):
            cur = conn.execute("INSERT INTO program_days (program_id, position, workout_type) VALUES (?, ?, ?)",
                               (program_id, day_position, workout.workout_type.value))
            program_day_id = cur.lastrowid
            for exercise_position, we in enumerate(workout.exercises):
                conn.execute("""
                INSERT INTO program_exercises (program_day_id, position, exercise_id, emphasis, sets, min_reps,
                                               max_reps, rest_seconds, recommended_weight)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (program_day_id, exercise_position, we.exercise.id, we.emphasis.value, we.sets, we.min_reps,
                      we.max_reps, we.rest_seconds, we.recommended_weight))
    conn.close()
    return program_id

def delete_program(program_id: int, db_path: str | None = None) -> None:
    conn = get_connection(db_path)
    with conn:
        conn.execute("DELETE FROM programs WHERE id = ?", (program_id,)) # days and exercises cascade
    conn.close()

# the user's most recently generated program, or None if they have never had one
def load_latest_program(user_id: int, db_path: str | None = None) -> WorkoutProgram | None:
    conn = get_connection(db_path)
    row = conn.execute("SELECT * FROM programs WHERE user_id = ? ORDER BY generated_at DESC, id DESC LIMIT 1",
                       (user_id,)).fetchone()
    if row is None:
        conn.close()
        return None
    workouts = _load_days(conn, "program_days.program_id = ?", (row["id"],))
    conn.close()
    return WorkoutProgram(workouts=workouts, id=row["id"], week_start=row["week_start"],
                          week_end=row["week_end"], generated_at=row["generated_at"])

# a single program day, only if it belongs to one of this user's programs
def load_program_day(user_id: int, program_day_id: int, db_path: str | None = None) -> Workout | None:
    conn = get_connection(db_path)
    workouts = _load_days(conn, "program_days.id = ? AND programs.user_id = ?", (program_day_id, user_id))
    conn.close()
    return workouts[0] if workouts else None

def _load_days(conn: sqlite3.Connection, where: str, params: tuple) -> list[Workout]:
    # one row per prescribed exercise, with its day's columns repeated; a day is completed once a log points at it
    rows = conn.execute(f"""
    SELECT
    program_days.id AS day_id,
    program_days.workout_type,
    completed_workouts.id AS completed_workout_id,
    program_exercises.id AS program_exercise_id,
    program_exercises.exercise_id,
    program_exercises.emphasis,
    program_exercises.sets,
    program_exercises.min_reps,
    program_exercises.max_reps,
    program_exercises.rest_seconds,
    program_exercises.recommended_weight
    FROM program_days
    JOIN programs ON programs.id = program_days.program_id
    JOIN program_exercises ON program_exercises.program_day_id = program_days.id
    LEFT JOIN completed_workouts ON completed_workouts.program_day_id = program_days.id
    WHERE {where}
    ORDER BY program_days.position, program_exercises.position
    """, params).fetchall()

    workouts = []
    for day_id, group in groupby(rows, key=lambda r: r["day_id"]):
        group = list(group)
        workouts.append(Workout(
            workout_type=WorkoutType(group[0]["workout_type"]),
            exercises=[
                WorkoutExercise(
                    exercise=EXERCISES[row["exercise_id"]],
                    emphasis=TrainingGoal(row["emphasis"]),
                    sets=row["sets"],
                    min_reps=row["min_reps"],
                    max_reps=row["max_reps"],
                    rest_seconds=row["rest_seconds"],
                    recommended_weight=row["recommended_weight"],
                    id=row["program_exercise_id"],
                )
                for row in group
            ],
            id=day_id,
            completed=group[0]["completed_workout_id"] is not None,
        ))
    return workouts
