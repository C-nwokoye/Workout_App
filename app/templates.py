# what templates exist
from app.models import WorkoutSlot, WorkoutType, MovementPattern, ExerciseType, MuscleGroup, TrainingGoal, UserProfile


UPPER_STRENGTH_TEMPLATE = [
    WorkoutSlot(movement_pattern=MovementPattern.HORIZONTAL_PUSH, exercise_type=ExerciseType.COMPOUND, primary_muscles={MuscleGroup.CHEST},
                training_emphasis=TrainingGoal.STRENGTH, sets=4, min_reps=4, max_reps=6, rest_seconds=180),
    WorkoutSlot(movement_pattern=MovementPattern.HORIZONTAL_PULL, exercise_type=ExerciseType.COMPOUND, primary_muscles={MuscleGroup.BACK},
                training_emphasis=TrainingGoal.STRENGTH, sets=4, min_reps=4, max_reps=6, rest_seconds=180),
    WorkoutSlot(movement_pattern=MovementPattern.VERTICAL_PUSH, exercise_type=ExerciseType.COMPOUND, primary_muscles={MuscleGroup.SHOULDERS},
                training_emphasis=TrainingGoal.STRENGTH, sets=3, min_reps=6, max_reps=8, rest_seconds=120),
    WorkoutSlot(movement_pattern=MovementPattern.VERTICAL_PULL, exercise_type=ExerciseType.COMPOUND, primary_muscles={MuscleGroup.BACK},
                training_emphasis=TrainingGoal.STRENGTH, sets=3, min_reps=6, max_reps=8, rest_seconds=120),
    WorkoutSlot(movement_pattern=MovementPattern.ELBOW_FLEXION, exercise_type=ExerciseType.ISOLATION, primary_muscles={MuscleGroup.BICEPS},
                training_emphasis=TrainingGoal.HYPERTROPHY, sets=2, min_reps=8, max_reps=12, rest_seconds=90),
    WorkoutSlot(movement_pattern=MovementPattern.ELBOW_EXTENSION, exercise_type=ExerciseType.ISOLATION, primary_muscles={MuscleGroup.TRICEPS},
                training_emphasis=TrainingGoal.HYPERTROPHY, sets=2, min_reps=8, max_reps=12, rest_seconds=90)
]

LOWER_STRENGTH_TEMPLATE = [
    WorkoutSlot(movement_pattern=MovementPattern.HINGE, exercise_type=ExerciseType.COMPOUND, primary_muscles={MuscleGroup.HAMSTRINGS, MuscleGroup.GLUTES},
                training_emphasis=TrainingGoal.STRENGTH, sets=4, min_reps=4, max_reps=6, rest_seconds=180),
    WorkoutSlot(movement_pattern=MovementPattern.SQUAT, exercise_type=ExerciseType.COMPOUND, primary_muscles={MuscleGroup.QUADRICEP},
                training_emphasis=TrainingGoal.STRENGTH, sets=4, min_reps=6, max_reps=8, rest_seconds=180),
    WorkoutSlot(movement_pattern=MovementPattern.KNEE_FLEXION, exercise_type=ExerciseType.ISOLATION, primary_muscles={MuscleGroup.HAMSTRINGS},
                training_emphasis=TrainingGoal.HYPERTROPHY, sets=3, min_reps=8, max_reps=12, rest_seconds=120),
    WorkoutSlot(movement_pattern=MovementPattern.KNEE_EXTENSION, exercise_type=ExerciseType.ISOLATION, primary_muscles={MuscleGroup.QUADRICEP},
                training_emphasis=TrainingGoal.HYPERTROPHY, sets=3, min_reps=8, max_reps=12, rest_seconds=120),
    WorkoutSlot(movement_pattern=MovementPattern.CALF_RAISE, exercise_type=ExerciseType.ISOLATION, primary_muscles={MuscleGroup.CALVES},
                training_emphasis=TrainingGoal.HYPERTROPHY, sets=3, min_reps=8, max_reps=12, rest_seconds=90)
]

PUSH_HYPERTROPHY_TEMPLATE = [
    WorkoutSlot(movement_pattern=MovementPattern.HORIZONTAL_PUSH, exercise_type=ExerciseType.COMPOUND, primary_muscles={MuscleGroup.CHEST},
                training_emphasis=TrainingGoal.HYPERTROPHY, sets=3, min_reps=8, max_reps=12, rest_seconds=180),
    WorkoutSlot(movement_pattern=MovementPattern.VERTICAL_PUSH, exercise_type=ExerciseType.COMPOUND, primary_muscles={MuscleGroup.SHOULDERS},
                training_emphasis=TrainingGoal.HYPERTROPHY, sets=3, min_reps=8, max_reps=12, rest_seconds=180),
    WorkoutSlot(movement_pattern=MovementPattern.HORIZONTAL_PUSH, exercise_type=ExerciseType.ISOLATION, primary_muscles={MuscleGroup.CHEST},
                training_emphasis=TrainingGoal.HYPERTROPHY, sets=3, min_reps=12, max_reps=15, rest_seconds=120),
    WorkoutSlot(movement_pattern=MovementPattern.SHOULDER_ABDUCTION, exercise_type=ExerciseType.ISOLATION, primary_muscles={MuscleGroup.SHOULDERS},
                training_emphasis=TrainingGoal.HYPERTROPHY, sets=3, min_reps=12, max_reps=15, rest_seconds=90),
    WorkoutSlot(movement_pattern=MovementPattern.ELBOW_EXTENSION, exercise_type=ExerciseType.ISOLATION, primary_muscles={MuscleGroup.TRICEPS},
                training_emphasis=TrainingGoal.HYPERTROPHY, sets=3, min_reps=12, max_reps=15, rest_seconds=90)
]

PULL_HYPERTROPHY_TEMPLATE = [
    WorkoutSlot(movement_pattern=MovementPattern.VERTICAL_PULL, exercise_type=ExerciseType.COMPOUND, primary_muscles={MuscleGroup.BACK},
                training_emphasis=TrainingGoal.HYPERTROPHY, sets=3, min_reps=8, max_reps=12, rest_seconds=180),
    WorkoutSlot(movement_pattern=MovementPattern.HORIZONTAL_PULL, exercise_type=ExerciseType.COMPOUND, primary_muscles={MuscleGroup.BACK},
                training_emphasis=TrainingGoal.HYPERTROPHY, sets=3, min_reps=8, max_reps=12, rest_seconds=180),
    WorkoutSlot(movement_pattern=MovementPattern.HORIZONTAL_PULL, exercise_type=ExerciseType.ISOLATION, primary_muscles={MuscleGroup.BACK},
                training_emphasis=TrainingGoal.HYPERTROPHY, sets=3, min_reps=12, max_reps=15, rest_seconds=120),
    WorkoutSlot(movement_pattern=MovementPattern.ELBOW_FLEXION, exercise_type=ExerciseType.ISOLATION, primary_muscles={MuscleGroup.BICEPS},
                training_emphasis=TrainingGoal.HYPERTROPHY, sets=3, min_reps=12, max_reps=15, rest_seconds=90),
    WorkoutSlot(movement_pattern=MovementPattern.ELBOW_FLEXION, exercise_type=ExerciseType.ISOLATION, primary_muscles={MuscleGroup.BICEPS},
                training_emphasis=TrainingGoal.HYPERTROPHY, sets=3, min_reps=12, max_reps=15, rest_seconds=90)
]

LEGS_HYPERTROPHY_TEMPLATE = [
    WorkoutSlot(movement_pattern=MovementPattern.SQUAT, exercise_type=ExerciseType.COMPOUND, primary_muscles={MuscleGroup.QUADRICEP},
                training_emphasis=TrainingGoal.HYPERTROPHY, sets=3, min_reps=8, max_reps=12, rest_seconds=180),
    WorkoutSlot(movement_pattern=MovementPattern.HINGE, exercise_type=ExerciseType.COMPOUND, primary_muscles={MuscleGroup.HAMSTRINGS, MuscleGroup.GLUTES},
                training_emphasis=TrainingGoal.HYPERTROPHY, sets=3, min_reps=8, max_reps=12, rest_seconds=180),
    WorkoutSlot(movement_pattern=MovementPattern.KNEE_EXTENSION, exercise_type=ExerciseType.ISOLATION, primary_muscles={MuscleGroup.QUADRICEP},
                training_emphasis=TrainingGoal.HYPERTROPHY, sets=3, min_reps=12, max_reps=15, rest_seconds=120),
    WorkoutSlot(movement_pattern=MovementPattern.KNEE_FLEXION, exercise_type=ExerciseType.ISOLATION, primary_muscles={MuscleGroup.HAMSTRINGS},
                training_emphasis=TrainingGoal.HYPERTROPHY, sets=3, min_reps=12, max_reps=15, rest_seconds=120),
    WorkoutSlot(movement_pattern=MovementPattern.CALF_RAISE, exercise_type=ExerciseType.ISOLATION, primary_muscles={MuscleGroup.CALVES},
                training_emphasis=TrainingGoal.HYPERTROPHY, sets=3, min_reps=12, max_reps=15, rest_seconds=90)
]

# consider renaming
# using tuples to make clear what workout type each workout represents
FIVE_DAY_TEMPLATE = [
    (WorkoutType.UPPER_STRENGTH, UPPER_STRENGTH_TEMPLATE),
    (WorkoutType.LOWER_STRENGTH, LOWER_STRENGTH_TEMPLATE),
    (WorkoutType.PUSH_HYPERTROPHY, PUSH_HYPERTROPHY_TEMPLATE),
    (WorkoutType.PULL_HYPERTROPHY, PULL_HYPERTROPHY_TEMPLATE),
    (WorkoutType.LEGS_HYPERTROPHY, LEGS_HYPERTROPHY_TEMPLATE)
]

# weekly templates keyed by how many days per week they cover
WEEKLY_TEMPLATES = {
    5: FIVE_DAY_TEMPLATE,
}

def select_weekly_template(profile: UserProfile) -> list[tuple[WorkoutType, list[WorkoutSlot]]]:
    if profile.days_per_week not in WEEKLY_TEMPLATES:
        supported = sorted(WEEKLY_TEMPLATES)
        raise ValueError(f"No weekly template for {profile.days_per_week} days per week (supported: {supported})")
    return WEEKLY_TEMPLATES[profile.days_per_week]
