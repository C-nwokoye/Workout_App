import pytest

from app.database import save_completed_workout
from app.models import UserProfile, TrainingGoal, ExperienceLevel, Equipment, WorkoutType
from app.programs import generate_program_for_user
from app.templates import FIVE_DAY_TEMPLATE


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


def test_program_with_no_history_has_no_recommended_weights(initialized_db):
    program = generate_program_for_user(full_gym_profile(), db_path=initialized_db)

    assert [w.workout_type for w in program.workouts] == [workout_type for workout_type, _ in FIVE_DAY_TEMPLATE]
    assert all(e.recommended_weight is None for w in program.workouts for e in w.exercises)


def test_program_uses_saved_history_for_recommended_weights(initialized_db, sample_completed_workouts):
    # save newest first so the result only comes out right if history is loaded in date order
    for cw in sorted(sample_completed_workouts, key=lambda cw: cw.completed_at, reverse=True):
        save_completed_workout(cw, db_path=initialized_db)

    program = generate_program_for_user(full_gym_profile(), db_path=initialized_db)

    # most recent bench session hit 4x6 at the recommended 185, so it progresses by 5%
    assert _find(program, WorkoutType.UPPER_STRENGTH, "barbell_bench_press").recommended_weight == pytest.approx(194.25)
    # rows done once with no recommendation start from the lightest set performed
    assert _find(program, WorkoutType.UPPER_STRENGTH, "barbell_row").recommended_weight == 155.0
    assert _find(program, WorkoutType.PUSH_HYPERTROPHY, "dumbbell_lateral_raise").recommended_weight == 20.0


def test_program_raises_for_unsupported_days_per_week(initialized_db):
    with pytest.raises(ValueError, match="days per week"):
        generate_program_for_user(full_gym_profile(days_per_week=3), db_path=initialized_db)
