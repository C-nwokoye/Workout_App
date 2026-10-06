from datetime import datetime, timedelta, timezone

import pytest

from app.database import DEFAULT_USER_ID, load_full_history, save_completed_workout
from app.errors import ConflictError, NotFoundError
from app.models import CompletedSet, Equipment, ExperienceLevel, TrainingGoal, UserProfile, WorkoutType
from app.programs import PROGRAM_LENGTH, generate_program_for_user, get_current_program, log_program_day
from app.templates import FIVE_DAY_TEMPLATE
from app.user_store import create_user, load_profile, save_profile

NOW = datetime(2026, 10, 5, 12, 0, tzinfo=timezone.utc)


def full_gym_profile(**overrides):
    defaults = dict(
        goal=TrainingGoal.STRENGTH, experience=ExperienceLevel.ADVANCED,
        days_per_week=5, max_workout_minutes=60, available_equipment=set(Equipment),
        preferred_exercise_ids={"barbell_bench_press"},
    )
    defaults.update(overrides)
    return UserProfile(**defaults)


def _find(program, workout_type, exercise_id):
    workout = next(w for w in program.workouts if w.workout_type == workout_type)
    return next(e for e in workout.exercises if e.exercise.id == exercise_id)


@pytest.fixture
def user_with_profile(initialized_db):
    save_profile(DEFAULT_USER_ID, full_gym_profile())
    return DEFAULT_USER_ID


# --- profiles ---

def test_profile_round_trips(initialized_db):
    profile = full_gym_profile(excluded_exercise_ids={"back_squat"}, avoided_exercise_ids={"bulgarian_split_squat"})
    save_profile(DEFAULT_USER_ID, profile)
    assert load_profile(DEFAULT_USER_ID) == profile


def test_saving_profile_again_replaces_it(initialized_db):
    save_profile(DEFAULT_USER_ID, full_gym_profile())
    replacement = full_gym_profile(available_equipment={Equipment.DUMBBELL}, preferred_exercise_ids=set())
    save_profile(DEFAULT_USER_ID, replacement)
    assert load_profile(DEFAULT_USER_ID) == replacement


# --- generation from history ---

def test_program_with_no_history_has_no_recommended_weights(initialized_db):
    program = generate_program_for_user(DEFAULT_USER_ID, full_gym_profile())

    assert [w.workout_type for w in program.workouts] == [workout_type for workout_type, _ in FIVE_DAY_TEMPLATE]
    assert all(e.recommended_weight is None for w in program.workouts for e in w.exercises)


def test_program_uses_saved_history_for_recommended_weights(initialized_db, sample_completed_workouts):
    # save newest first so the result only comes out right if history is loaded in date order
    for cw in sorted(sample_completed_workouts, key=lambda cw: cw.completed_at, reverse=True):
        save_completed_workout(cw, DEFAULT_USER_ID)

    program = generate_program_for_user(DEFAULT_USER_ID, full_gym_profile())

    # most recent bench session hit 4x6 at the recommended 185, so it progresses by 5%
    assert _find(program, WorkoutType.UPPER_STRENGTH, "barbell_bench_press").recommended_weight == pytest.approx(194.25)
    # rows done once with no recommendation start from the lightest set performed
    assert _find(program, WorkoutType.UPPER_STRENGTH, "barbell_row").recommended_weight == 155.0
    assert _find(program, WorkoutType.PUSH_HYPERTROPHY, "dumbbell_lateral_raise").recommended_weight == 20.0


def test_program_ignores_other_users_history(initialized_db, sample_completed_workouts):
    other_user = create_user("other")
    for cw in sample_completed_workouts:
        save_completed_workout(cw, other_user.id)

    program = generate_program_for_user(DEFAULT_USER_ID, full_gym_profile())
    assert all(e.recommended_weight is None for w in program.workouts for e in w.exercises)


def test_program_raises_for_unsupported_days_per_week(initialized_db):
    with pytest.raises(ValueError, match="days per week"):
        generate_program_for_user(DEFAULT_USER_ID, full_gym_profile(days_per_week=3))


# --- weekly lifecycle ---

def test_current_program_requires_user_and_profile(initialized_db):
    with pytest.raises(NotFoundError, match="not found"):
        get_current_program(999, now=NOW)
    with pytest.raises(NotFoundError, match="no profile"):
        get_current_program(DEFAULT_USER_ID, now=NOW)


def test_first_program_starts_now_and_is_saved_with_ids(user_with_profile):
    program = get_current_program(user_with_profile, now=NOW)

    assert datetime.fromisoformat(program.week_start) == NOW
    assert datetime.fromisoformat(program.week_end) == NOW + PROGRAM_LENGTH
    assert program.id is not None
    assert all(w.id is not None and not w.completed for w in program.workouts)
    assert all(e.id is not None for w in program.workouts for e in w.exercises)


def test_same_program_is_returned_during_the_week(user_with_profile):
    first = get_current_program(user_with_profile, now=NOW)
    later = get_current_program(user_with_profile, now=NOW + timedelta(days=6, hours=23))
    assert later == first


def test_next_week_starts_where_the_previous_one_ended(user_with_profile):
    first = get_current_program(user_with_profile, now=NOW)
    # checked a few days into the following week: the new week still starts at the old week_end
    second = get_current_program(user_with_profile, now=NOW + PROGRAM_LENGTH + timedelta(days=3))

    assert second.id != first.id
    assert second.week_start == first.week_end


def test_after_a_long_gap_the_new_week_starts_now(user_with_profile):
    get_current_program(user_with_profile, now=NOW)
    much_later = NOW + 3 * PROGRAM_LENGTH
    program = get_current_program(user_with_profile, now=much_later)
    assert datetime.fromisoformat(program.week_start) == much_later


def test_new_week_uses_weights_logged_the_previous_week(user_with_profile):
    first = get_current_program(user_with_profile, now=NOW)
    upper = first.workouts[0]
    bench = next(e for e in upper.exercises if e.exercise.id == "barbell_bench_press")
    log_program_day(user_with_profile, upper.id, {bench.id: [CompletedSet(reps=6, weight=135.0)] * 4})

    second = get_current_program(user_with_profile, now=NOW + PROGRAM_LENGTH)
    assert _find(second, WorkoutType.UPPER_STRENGTH, "barbell_bench_press").recommended_weight == 135.0


def test_profile_change_regenerates_week_if_nothing_logged(user_with_profile):
    first = get_current_program(user_with_profile, now=NOW)
    save_profile(user_with_profile, full_gym_profile(preferred_exercise_ids={"incline_dumbbell_bench_press"}))

    regenerated = get_current_program(user_with_profile, now=NOW + timedelta(days=1))

    assert regenerated.id != first.id
    assert regenerated.week_start == first.week_start  # same week, new exercises
    assert _find(regenerated, WorkoutType.UPPER_STRENGTH, "incline_dumbbell_bench_press")


def test_profile_change_keeps_week_once_a_day_is_logged(user_with_profile):
    first = get_current_program(user_with_profile, now=NOW)
    day = first.workouts[0]
    log_program_day(user_with_profile, day.id, {day.exercises[0].id: [CompletedSet(reps=5, weight=100.0)]})
    save_profile(user_with_profile, full_gym_profile(preferred_exercise_ids=set()))

    current = get_current_program(user_with_profile, now=NOW + timedelta(days=1))
    assert current.id == first.id
    assert current.workouts[0].completed


# --- logging ---

def test_logging_uses_the_saved_prescription(user_with_profile):
    program = get_current_program(user_with_profile, now=NOW)
    day = program.workouts[0]
    first, second = day.exercises[0], day.exercises[1]

    log_program_day(user_with_profile, day.id,
                     {first.id: [CompletedSet(reps=5, weight=100.0)], second.id: [CompletedSet(reps=6, weight=80.0)]},
                     completed_at="2026-10-05T13:00:00.000000+00:00")

    logged = load_full_history(user_with_profile)[0]
    assert logged.completed_at == "2026-10-05T13:00:00.000000+00:00"
    assert logged.workout.workout_type == day.workout_type
    assert [ce.workout_exercise.exercise.id for ce in logged.completed_exercises] == [first.exercise.id, second.exercise.id]
    assert logged.completed_exercises[0].workout_exercise.sets == first.sets  # prescription came from the program
    assert get_current_program(user_with_profile, now=NOW).workouts[0].completed


def test_logging_a_day_twice_is_a_conflict(user_with_profile):
    day = get_current_program(user_with_profile, now=NOW).workouts[0]
    performed = {day.exercises[0].id: [CompletedSet(reps=5, weight=100.0)]}
    log_program_day(user_with_profile, day.id, performed)
    with pytest.raises(ConflictError):
        log_program_day(user_with_profile, day.id, performed)


def test_logging_rejects_exercises_from_another_day(user_with_profile):
    program = get_current_program(user_with_profile, now=NOW)
    other_day_exercise = program.workouts[1].exercises[0]
    with pytest.raises(ValueError, match="not part of program day"):
        log_program_day(user_with_profile, program.workouts[0].id,
                        {other_day_exercise.id: [CompletedSet(reps=5, weight=100.0)]})


def test_logging_another_users_day_is_not_found(user_with_profile):
    day = get_current_program(user_with_profile, now=NOW).workouts[0]
    other_user = create_user("other")
    with pytest.raises(NotFoundError):
        log_program_day(other_user.id, day.id, {day.exercises[0].id: [CompletedSet(reps=5, weight=100.0)]})
