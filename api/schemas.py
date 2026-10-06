from datetime import datetime, timedelta, timezone
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from app.models import (
    CompletedExercise, CompletedSet, CompletedWorkout, Equipment, ExerciseType, ExperienceLevel, MovementPattern,
    MuscleGroup, SuitabilityLevel, TrainingGoal, UserProfile, Workout, WorkoutExercise, WorkoutType,
    to_utc_iso,
)
from app.exercises import EXERCISES

class CompletedSetSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    # explicitly allows the schema to read from non-dict objects. 
    # Field(...) constraints are checked during validation; a violation becomes a 422 response
    reps: int = Field(ge=0) # 0 is allowed so a failed set can still be logged
    weight: float = Field(ge=0)

class ExerciseSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    primary_muscle: MuscleGroup
    strength_suitability: SuitabilityLevel
    hypertrophy_suitability: SuitabilityLevel
    exercise_type: ExerciseType
    movement_pattern: MovementPattern
    # Pydantic doesnt know what python sets are so everything is automatically converted into an array
    secondary_muscles: set[MuscleGroup] 
    equipment_required: set[Equipment]

class WorkoutExerciseBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    emphasis: TrainingGoal
    sets: int = Field(ge=1)
    min_reps: int = Field(ge=1)
    max_reps: int = Field(ge=1)
    rest_seconds: int = Field(ge=0)
    recommended_weight: float | None = Field(default=None, ge=0)

    # runs after the individual fields are validated, so it can compare them to each other
    @model_validator(mode="after")
    def check_rep_range(self):
        if self.min_reps > self.max_reps:
            raise ValueError(f"min_reps ({self.min_reps}) cannot be greater than max_reps ({self.max_reps})")
        return self

# These schemas are separate so as not to have conflicting data with requests and not rewrite existing dataclasses to include exercise_id
class WorkoutExerciseSchema(WorkoutExerciseBase):
    exercise: ExerciseSchema          # for responses

class WorkoutExerciseInputSchema(WorkoutExerciseBase):
    exercise_id: str                  # for requests

def workout_exercise_to_domain(schema: WorkoutExerciseInputSchema) -> WorkoutExercise:
    if schema.exercise_id not in EXERCISES:
        raise ValueError(f"Unknown exercise_id: {schema.exercise_id}")
    return WorkoutExercise(
        exercise=EXERCISES[schema.exercise_id],
        emphasis=schema.emphasis,
        sets=schema.sets,
        min_reps=schema.min_reps,
        max_reps=schema.max_reps,
        rest_seconds=schema.rest_seconds,
        recommended_weight=schema.recommended_weight,
    )

class CompletedExerciseSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    workout_exercise: WorkoutExerciseSchema
    completed_sets: list[CompletedSetSchema]

class CompletedExerciseInputSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    workout_exercise: WorkoutExerciseInputSchema
    completed_sets: list[CompletedSetSchema] = Field(min_length=1)

def completed_exercise_to_domain(schema: CompletedExerciseInputSchema) -> CompletedExercise:
    return CompletedExercise(
        workout_exercise=workout_exercise_to_domain(schema.workout_exercise),
        completed_sets=[CompletedSet(reps=cs.reps, weight=cs.weight) for cs in schema.completed_sets]
    )

class WorkoutSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    workout_type: WorkoutType
    exercises: list[WorkoutExerciseSchema]

class WorkoutInputSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    workout_type: WorkoutType
    exercises: list[WorkoutExerciseInputSchema] = Field(min_length=1)

def workout_to_domain(schema: WorkoutInputSchema) -> Workout:
    return Workout(
        workout_type=schema.workout_type,
        exercises=[workout_exercise_to_domain(ex) for ex in schema.exercises],
    )

class CompletedWorkoutSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    workout: WorkoutSchema
    completed_exercises: list[CompletedExerciseSchema]
    completed_at: str

# how far ahead of the server's clock a client timestamp may be, to tolerate small clock differences
ALLOWED_CLOCK_SKEW = timedelta(minutes=5)

class CompletedWorkoutInputSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    workout: WorkoutInputSchema
    completed_exercises: list[CompletedExerciseInputSchema] = Field(min_length=1)
    # when the workout was performed; optional so live logging can let the server stamp it
    completed_at: datetime | None = None

    @field_validator("completed_at")
    @classmethod
    def check_completed_at(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return value
        if value.tzinfo is None:
            raise ValueError("completed_at must include a timezone offset, e.g. 2026-10-05T18:30:00-04:00")
        if value > datetime.now(timezone.utc) + ALLOWED_CLOCK_SKEW:
            raise ValueError("completed_at cannot be in the future")
        return value

def completed_workout_to_domain(schema: CompletedWorkoutInputSchema) -> CompletedWorkout:
    completed_workout = CompletedWorkout(
        workout=workout_to_domain(schema.workout),
        completed_exercises=[completed_exercise_to_domain(ce) for ce in schema.completed_exercises],
    )
    if schema.completed_at is not None: # otherwise keep the dataclass default of now
        completed_workout.completed_at = to_utc_iso(schema.completed_at)
    return completed_workout

class UserProfileInputSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    goal: TrainingGoal
    experience: ExperienceLevel
    days_per_week: int = Field(ge=1, le=7)
    max_workout_minutes: int = Field(ge=1)
    available_equipment: set[Equipment]
    excluded_exercise_ids: set[str]
    avoided_exercise_ids: set[str]
    preferred_exercise_ids: set[str]

def user_profile_to_domain(schema: UserProfileInputSchema) -> UserProfile:
    invalid_ids = set()
    for id in (schema.excluded_exercise_ids | schema.avoided_exercise_ids | schema.preferred_exercise_ids):
        if id not in EXERCISES: invalid_ids.add(id)
    if invalid_ids:
        raise ValueError(f"Unknown exercise_ids: {list(invalid_ids)}")
 
    return UserProfile(
        goal = schema.goal,
        experience=schema.experience,
        days_per_week=schema.days_per_week,
        max_workout_minutes=schema.max_workout_minutes,
        available_equipment=schema.available_equipment,
        excluded_exercise_ids=schema.excluded_exercise_ids,
        avoided_exercise_ids=schema.avoided_exercise_ids,
        preferred_exercise_ids=schema.preferred_exercise_ids
    )

class WorkoutProgramSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    workouts: list[WorkoutSchema]

