import pytest

from app.database import DEFAULT_USER_ID, save_completed_workout, load_full_history

def test_save_and_load_round_trip(initialized_db, sample_completed_workouts):
    for cw in sample_completed_workouts:
        save_completed_workout(cw, DEFAULT_USER_ID)

    loaded_history = load_full_history(DEFAULT_USER_ID)

    # same number of workouts saved as loaded back
    assert len(loaded_history) == len(sample_completed_workouts)

    # spot-check the first workout matches what we saved
    original = sample_completed_workouts[0]
    loaded = loaded_history[0]

    assert loaded.workout.workout_type == original.workout.workout_type
    assert loaded.completed_at == original.completed_at
    assert len(loaded.completed_exercises) == len(original.completed_exercises)

    original_exercise = original.completed_exercises[0]
    loaded_exercise = loaded.completed_exercises[0]

    assert loaded_exercise.workout_exercise.exercise.id == original_exercise.workout_exercise.exercise.id
    assert loaded_exercise.workout_exercise.emphasis == original_exercise.workout_exercise.emphasis
    assert len(loaded_exercise.completed_sets) == len(original_exercise.completed_sets)

def test_none_recommended_weight_round_trips(initialized_db, sample_completed_workouts):
    # sample_data.py's workout_1 bench press has recommended_weight=None (first encounter)
    save_completed_workout(sample_completed_workouts[0], DEFAULT_USER_ID)
    loaded = load_full_history(DEFAULT_USER_ID)

    bench_exercise = loaded[0].completed_exercises[0]
    assert bench_exercise.workout_exercise.recommended_weight is None


def test_emphasis_enum_round_trips_correctly(initialized_db, sample_completed_workouts):
    from app.models import TrainingGoal

    save_completed_workout(sample_completed_workouts[0], DEFAULT_USER_ID)
    loaded = load_full_history(DEFAULT_USER_ID)

    emphasis = loaded[0].completed_exercises[0].workout_exercise.emphasis
    assert isinstance(emphasis, TrainingGoal)
    assert emphasis == TrainingGoal.STRENGTH

def test_history_is_loaded_oldest_first(initialized_db, sample_completed_workouts):
    # save out of chronological order; load_full_history should still return oldest -> newest
    for cw in sorted(sample_completed_workouts, key=lambda cw: cw.completed_at, reverse=True):
        save_completed_workout(cw, DEFAULT_USER_ID)

    loaded = load_full_history(DEFAULT_USER_ID)

    completed_ats = [cw.completed_at for cw in loaded]
    assert completed_ats == sorted(completed_ats)


def test_loaded_history_carries_its_ids(initialized_db, sample_completed_workouts):
    saved_id = save_completed_workout(sample_completed_workouts[0], DEFAULT_USER_ID)
    loaded = load_full_history(DEFAULT_USER_ID)[0]
    assert loaded.id == saved_id
    assert loaded.program_day_id is None # saved without a program day


def test_prescribed_sets_round_trip_when_fewer_sets_performed(initialized_db):
    from app.models import (WorkoutExercise, Workout, CompletedExercise, CompletedSet,
                            CompletedWorkout, TrainingGoal, WorkoutType)
    from app.exercises import BARBELL_BENCH_PRESS

    we = WorkoutExercise(exercise=BARBELL_BENCH_PRESS, emphasis=TrainingGoal.STRENGTH,
                         sets=4, min_reps=4, max_reps=6, rest_seconds=180, recommended_weight=185.0)
    # prescribed 4 sets, only performed 2
    ce = CompletedExercise(workout_exercise=we,
                           completed_sets=[CompletedSet(reps=6, weight=185.0), CompletedSet(reps=6, weight=185.0)])
    save_completed_workout(CompletedWorkout(workout=Workout(WorkoutType.UPPER_STRENGTH, [we]), completed_exercises=[ce]), DEFAULT_USER_ID)

    loaded_exercise = load_full_history(DEFAULT_USER_ID)[0].completed_exercises[0]
    assert loaded_exercise.workout_exercise.sets == 4
    assert len(loaded_exercise.completed_sets) == 2


def test_initialize_adds_sets_column_to_old_database(test_db_path):
    from app.database import get_connection, initialize_full_schema

    # simulate a database created before the sets column existed
    conn = get_connection(test_db_path)
    with conn:
        conn.execute("CREATE TABLE completed_workouts (id INTEGER PRIMARY KEY, workout_type TEXT NOT NULL, completed_at TEXT NOT NULL)")
        conn.execute("""CREATE TABLE completed_exercises (id INTEGER PRIMARY KEY, completed_workout_id INTEGER NOT NULL,
                        exercise_id TEXT NOT NULL, emphasis TEXT NOT NULL, min_reps INTEGER NOT NULL, max_reps INTEGER NOT NULL,
                        rest_seconds INTEGER NOT NULL, recommended_weight REAL)""")
        conn.execute("CREATE TABLE completed_sets (id INTEGER PRIMARY KEY, completed_exercise_id INTEGER NOT NULL, reps INTEGER NOT NULL, weight REAL NOT NULL)")
        conn.execute("INSERT INTO completed_workouts VALUES (1, 'upper_strength', '2026-01-01T00:00:00')")
        conn.execute("INSERT INTO completed_exercises VALUES (1, 1, 'barbell_bench_press', 'strength', 4, 6, 180, 185.0)")
        conn.execute("INSERT INTO completed_sets VALUES (1, 1, 6, 185.0)")
    conn.close()

    initialize_full_schema(test_db_path)

    # old row has no stored sets, so it falls back to the number performed
    loaded_workout = load_full_history(DEFAULT_USER_ID)[0]
    assert loaded_workout.completed_exercises[0].workout_exercise.sets == 1

    # naive local timestamp converted to UTC, and created_at backfilled from it
    from datetime import datetime
    expected = datetime.fromisoformat("2026-01-01T00:00:00").astimezone().isoformat()
    assert datetime.fromisoformat(loaded_workout.completed_at) == datetime.fromisoformat(expected)
    assert loaded_workout.completed_at.endswith("+00:00")
    conn = get_connection(test_db_path)
    created_at = conn.execute("SELECT created_at FROM completed_workouts").fetchone()["created_at"]
    conn.close()
    assert created_at == loaded_workout.completed_at


def test_save_records_created_at_separately_from_completed_at(initialized_db, sample_completed_workouts):
    from app.database import get_connection

    oldest = min(sample_completed_workouts, key=lambda cw: cw.completed_at)
    save_completed_workout(oldest, DEFAULT_USER_ID)

    conn = get_connection(initialized_db)
    row = conn.execute("SELECT completed_at, created_at FROM completed_workouts").fetchone()
    conn.close()
    assert row["completed_at"] == oldest.completed_at
    assert row["created_at"] > row["completed_at"]  # saved now, performed days ago


def test_exercise_without_sets_and_workout_without_exercises_round_trip(initialized_db):
    from app.models import (WorkoutExercise, Workout, CompletedExercise, CompletedWorkout,
                            TrainingGoal, WorkoutType)
    from app.exercises import BARBELL_BENCH_PRESS

    we = WorkoutExercise(exercise=BARBELL_BENCH_PRESS, emphasis=TrainingGoal.STRENGTH,
                         sets=4, min_reps=4, max_reps=6, rest_seconds=180)
    no_sets = CompletedWorkout(workout=Workout(WorkoutType.UPPER_STRENGTH, [we]),
                               completed_exercises=[CompletedExercise(workout_exercise=we)],
                               completed_at="2026-01-01T00:00:00")
    no_exercises = CompletedWorkout(workout=Workout(WorkoutType.LOWER_STRENGTH),
                                    completed_at="2026-01-02T00:00:00")
    save_completed_workout(no_sets, DEFAULT_USER_ID)
    save_completed_workout(no_exercises, DEFAULT_USER_ID)

    loaded = load_full_history(DEFAULT_USER_ID)

    assert len(loaded) == 2
    assert loaded[0].completed_exercises[0].completed_sets == []
    assert loaded[0].completed_exercises[0].workout_exercise.sets == 4
    assert loaded[1].workout.workout_type == WorkoutType.LOWER_STRENGTH
    assert loaded[1].completed_exercises == []


def test_history_is_scoped_to_each_user(initialized_db, sample_completed_workouts):
    from app.user_store import create_user

    other_user = create_user("other")
    save_completed_workout(sample_completed_workouts[0], DEFAULT_USER_ID)
    save_completed_workout(sample_completed_workouts[1], other_user.id)

    assert [cw.completed_at for cw in load_full_history(DEFAULT_USER_ID)] == [sample_completed_workouts[0].completed_at]
    assert [cw.completed_at for cw in load_full_history(other_user.id)] == [sample_completed_workouts[1].completed_at]


def test_initialize_is_idempotent_and_seeds_default_user(initialized_db):
    from app.database import get_connection, initialize_full_schema

    initialize_full_schema()  # running again must not fail or duplicate the default user
    conn = get_connection()
    users = conn.execute("SELECT id, name FROM users").fetchall()
    conn.close()
    assert [(u["id"], u["name"]) for u in users] == [(DEFAULT_USER_ID, "default")]
