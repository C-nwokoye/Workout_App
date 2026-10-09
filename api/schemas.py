from datetime import datetime, timedelta, timezone
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from app.models import (
    CompletedSet, Equipment, ExerciseType, ExperienceLevel, MovementPattern, MuscleGroup, SuitabilityLevel,
    TrainingGoal, UserProfile, WorkoutType, to_utc_iso,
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

# the choices a front end needs to build the profile form
class OptionsSchema(BaseModel):
    goals: list[TrainingGoal]
    experience_levels: list[ExperienceLevel]
    equipment: list[Equipment]

# what was prescribed for an exercise; history uses this on its own since program ids don't apply there
class PrescribedExerciseSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    exercise: ExerciseSchema
    emphasis: TrainingGoal
    sets: int
    min_reps: int
    max_reps: int
    rest_seconds: int
    recommended_weight: float | None = None

class WorkoutExerciseSchema(PrescribedExerciseSchema):
    id: int | None = None # the program exercise id, used when logging

class CompletedExerciseSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    workout_exercise: PrescribedExerciseSchema
    completed_sets: list[CompletedSetSchema]

class WorkoutSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int | None = None # the program day id, used when logging
    workout_type: WorkoutType
    completed: bool = False
    exercises: list[WorkoutExerciseSchema]

# a logged workout's prescription, without the program-only id and completed fields
class HistoryWorkoutSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    workout_type: WorkoutType
    exercises: list[PrescribedExerciseSchema]

class CompletedWorkoutSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int # the history record id, returned when the workout is logged
    program_day_id: int | None = None # None for workouts saved before programs existed
    completed_at: str
    workout: HistoryWorkoutSchema
    completed_exercises: list[CompletedExerciseSchema]

class WorkoutProgramSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    week_start: str
    week_end: str
    workouts: list[WorkoutSchema]

class UserCreateSchema(BaseModel):
    name: str = Field(min_length=1, max_length=100)

class UserSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    created_at: str

# used for both saving (request) and reading (response) a profile
class UserProfileSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    goal: TrainingGoal
    experience: ExperienceLevel
    days_per_week: int = Field(ge=1, le=7)
    max_workout_minutes: int = Field(ge=1)
    available_equipment: set[Equipment]
    excluded_exercise_ids: set[str] = Field(default_factory=set)
    avoided_exercise_ids: set[str] = Field(default_factory=set)
    preferred_exercise_ids: set[str] = Field(default_factory=set)

def user_profile_to_domain(schema: UserProfileSchema) -> UserProfile:
    invalid_ids = set()
    for id in (schema.excluded_exercise_ids | schema.avoided_exercise_ids | schema.preferred_exercise_ids):
        if id not in EXERCISES: invalid_ids.add(id)
    if invalid_ids:
        raise ValueError(f"Unknown exercise_ids: {sorted(invalid_ids)}")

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

# how far ahead of the server's clock a client timestamp may be, to tolerate small clock differences
ALLOWED_CLOCK_SKEW = timedelta(minutes=5)

class LoggedExerciseInputSchema(BaseModel):
    program_exercise_id: int # the id of a prescribed exercise in the program day being logged
    completed_sets: list[CompletedSetSchema] = Field(min_length=1)

# logging a program day: the server already knows the prescription, so only what was performed is sent
class LogWorkoutInputSchema(BaseModel):
    exercises: list[LoggedExerciseInputSchema] = Field(min_length=1)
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

    @model_validator(mode="after")
    def check_no_duplicate_exercises(self):
        ids = [exercise.program_exercise_id for exercise in self.exercises]
        if len(ids) != len(set(ids)):
            raise ValueError("each program_exercise_id may only appear once")
        return self

# splits the request into what log_program_day needs: sets per program exercise id, and the UTC timestamp if given
def logged_workout_to_domain(schema: LogWorkoutInputSchema) -> tuple[dict[int, list[CompletedSet]], str | None]:
    performed_sets = {
        exercise.program_exercise_id: [CompletedSet(reps=cs.reps, weight=cs.weight) for cs in exercise.completed_sets]
        for exercise in schema.exercises
    }
    completed_at = to_utc_iso(schema.completed_at) if schema.completed_at is not None else None
    return performed_sets, completed_at
