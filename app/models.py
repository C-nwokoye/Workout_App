from enum import Enum
from dataclasses import dataclass, field
from datetime import datetime, timezone

def to_utc_iso(moment: datetime) -> str:
    # every stored timestamp uses this one format (UTC, fixed precision) so they sort correctly as text
    return moment.astimezone(timezone.utc).isoformat(timespec="microseconds")

def utc_now_iso() -> str:
    return to_utc_iso(datetime.now(timezone.utc))

class TrainingGoal(Enum):
    STRENGTH = "strength" 
    HYPERTROPHY = "hypertrophy" 
    STRENGTH_HYPERTROPHY = "strength_hypertrophy"

class ExperienceLevel(Enum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"

class Equipment(Enum):
    BARBELL = "barbell"
    DUMBBELL = "dumbbell"
    BENCH = "bench"
    SQUAT_RACK = "squat_rack"
    CABLE = "cable"
    PULL_UP_BAR = "pullup_bar"
    SMITH_MACHINE = "smith_machine"
    LOW_CABLE_ROW_MACHINE = "low_cable_row_machine"
    LAT_PULLDOWN_MACHINE = "lat_pulldown_machine"
    LEG_PRESS_MACHINE = "leg_press_machine"
    LEG_EXTENSION_MACHINE = "leg_extension_machine"
    LEG_CURL_MACHINE = "leg_curl_machine"
    CALF_RAISE_MACHINE = "calf_raise_machine"
    PEC_DECK_MACHINE = "pec_deck_machine"
    BODYWEIGHT = "bodyweight"

class MuscleGroup(Enum):
    CHEST = "chest"
    BACK = "back"
    QUADRICEP = "quadricep"
    HAMSTRINGS = "hamstrings"
    GLUTES = "glutes"
    SHOULDERS = "shoulders"
    BICEPS = "biceps"
    TRICEPS = "triceps"
    CALVES = "calves"
    CORE = "core"

class MovementPattern(Enum):
    HORIZONTAL_PUSH = "horizontal_push"
    HORIZONTAL_PULL = "horizontal_pull"

    VERTICAL_PUSH = "vertical_push"
    VERTICAL_PULL = "vertical_pull"

    SQUAT = "squat"
    HINGE = "hinge"

    KNEE_FLEXION = "knee_flexion"
    KNEE_EXTENSION = "knee_extension"
    ELBOW_FLEXION = "elbow_flexion"
    ELBOW_EXTENSION = "elbow_extension"

    SHOULDER_ABDUCTION = "shoulder_abduction"

    CALF_RAISE = "calf_raise"
    CORE = "core"

class ExerciseType(Enum):
    ISOLATION = "isolation"
    COMPOUND = "compound"

class WorkoutType(Enum):
    UPPER_STRENGTH = "upper_strength"
    LOWER_STRENGTH = "lower_strength"
    PUSH_STRENGTH = "push_strength"
    PULL_STRENGTH = "pull_strength"
    LEGS_STRENGTH = "legs_strength"

    UPPER_HYPERTROPHY = "upper_hypertrophy"
    LOWER_HYPERTROPHY = "lower_hypertrophy"
    PUSH_HYPERTROPHY = "push_hypertrophy"
    PULL_HYPERTROPHY = "pull_hypertrophy"
    LEGS_HYPERTROPHY = "legs_hypertrophy"

class SuitabilityLevel(Enum):
    LOW = 1
    MEDIUM = 2
    HIGH = 3

# dataclass helps us build a class with default values instead of writing the constructor ourselves
# purely for decoration, not enforced at runtime. 
@dataclass
class Exercise:
    id: str
    name: str
    primary_muscle: MuscleGroup

    strength_suitability: SuitabilityLevel
    hypertrophy_suitability: SuitabilityLevel
    # will be a set of muscle_groups, field(default_factory = set) just initializes an empty set
    # we use a set not a list because we dont care about order

    exercise_type: ExerciseType

    movement_pattern: MovementPattern

    secondary_muscles: set[MuscleGroup] = field(default_factory=set)

    equipment_required: set[Equipment] = field(default_factory=set)

    
@dataclass
class UserProfile:
    # NOTE: goal and max_workout_minutes are collected but not used by the generator yet.
    # program choice is currently driven by days_per_week (template) plus equipment and exercise preferences.
    # profiles are placeholders sent with each request until there is a front end to create them and a table to save them.
    goal: TrainingGoal
    experience: ExperienceLevel
    days_per_week: int
    max_workout_minutes: int
    available_equipment: set[Equipment] = field(default_factory=set)

    excluded_exercise_ids: set[str] = field(default_factory=set)

    avoided_exercise_ids: set[str] = field(default_factory=set)

    preferred_exercise_ids: set[str] = field(default_factory=set)

@dataclass
class WorkoutSlot:
    movement_pattern: MovementPattern
    exercise_type: ExerciseType
    training_emphasis: TrainingGoal
    sets: int
    min_reps: int
    max_reps: int
    rest_seconds: int
    primary_muscles: set[MuscleGroup] = field(default_factory=set)

@dataclass # is basically a workout slot combined with a specific exercise
class WorkoutExercise:
    exercise: Exercise
    emphasis: TrainingGoal
    sets: int
    min_reps: int
    max_reps: int
    rest_seconds: int
    recommended_weight: float | None = None
    id: int | None = None # set once the exercise is saved as part of a program

    def __str__(self):
        return f"{self.exercise.name} \n{self.sets} x {self.min_reps} - {self.max_reps} \nRecommended weight: {self.recommended_weight} \nRest: {self.rest_seconds} seconds"

@dataclass
class Workout:
    workout_type: WorkoutType
    exercises: list[WorkoutExercise] = field(default_factory=list)
    # holds the exercises and prescriptions for a given workout
    id: int | None = None # set once the workout is saved as a day of a program
    completed: bool = False # whether this program day has been logged

@dataclass
class WorkoutProgram:
    workouts: list[Workout] = field(default_factory=list)
    # the remaining fields are set once the program is saved; a program covers week_start up to (not including) week_end
    id: int | None = None
    week_start: str | None = None
    week_end: str | None = None
    generated_at: str | None = None

@dataclass
class User:
    id: int
    username: str
    created_at: str

@dataclass
class CompletedSet:
    reps: int
    weight: float

    def __lt__(self, other) -> bool:
        return self.weight < other.weight
    

@dataclass
class CompletedExercise:
    workout_exercise: WorkoutExercise
    completed_sets: list[CompletedSet] = field(default_factory=list)

@dataclass
class CompletedWorkout:
    workout: Workout # workout is what was recommended for you to do
    completed_exercises: list[CompletedExercise] = field(default_factory=list)
    completed_at: str = field(default_factory=utc_now_iso) # when the workout was performed
    # iso 8601 format sorts correctly as text
    id: int | None = None # set once the workout is saved to history
    program_day_id: int | None = None # the program day it was logged against, if any





