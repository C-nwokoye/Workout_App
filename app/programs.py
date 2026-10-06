# connects workout generation to the stored profile, programs, and workout history
# plain python only: the API layer converts requests into domain objects before calling in here
from datetime import datetime, timedelta, timezone

from app.database import load_full_history, save_completed_workout
from app.errors import ConflictError, NotFoundError
from app.generator import generate_workout_program
from app.models import CompletedExercise, CompletedSet, CompletedWorkout, UserProfile, WorkoutProgram, to_utc_iso, utc_now_iso
from app.program_store import delete_program, load_latest_program, load_program_day, save_program
from app.templates import select_weekly_template
from app.user_store import get_user, load_profile, load_profile_updated_at

PROGRAM_LENGTH = timedelta(days=7)

# builds a week of workouts for the user, using their saved history to recommend weights
# raises ValueError if no template fits the profile or a slot has no usable exercise
def generate_program_for_user(user_id: int, profile: UserProfile, db_path: str | None = None) -> WorkoutProgram:
    weekly_template = select_weekly_template(profile)
    workout_history = load_full_history(user_id, db_path) # oldest first, which the generator relies on
    return generate_workout_program(profile, weekly_template, workout_history)

# returns this week's program, generating and saving a new one when the previous week has ended.
# weeks run back to back from the first program (so the weekly cadence doesn't drift);
# after a gap longer than a week, the new week starts now.
# if the profile changed since the program was generated and nothing has been logged yet, the week is regenerated
def get_current_program(user_id: int, now: datetime | None = None, db_path: str | None = None) -> WorkoutProgram:
    now = now or datetime.now(timezone.utc)
    _require_user(user_id, db_path)
    profile = load_profile(user_id, db_path)
    if profile is None:
        raise NotFoundError(f"User {user_id} has no profile yet")

    latest = load_latest_program(user_id, db_path)
    if latest is not None:
        week_start, week_end = datetime.fromisoformat(latest.week_start), datetime.fromisoformat(latest.week_end)
        if now < week_end:
            profile_changed = load_profile_updated_at(user_id, db_path) > latest.generated_at
            if profile_changed and not any(workout.completed for workout in latest.workouts):
                delete_program(latest.id, db_path)
                return _generate_and_save(user_id, profile, week_start, db_path)
            return latest
        if now < week_end + PROGRAM_LENGTH:
            return _generate_and_save(user_id, profile, week_end, db_path)
    return _generate_and_save(user_id, profile, now, db_path)

def _generate_and_save(user_id: int, profile: UserProfile, week_start: datetime, db_path: str | None) -> WorkoutProgram:
    program = generate_program_for_user(user_id, profile, db_path)
    program.week_start = to_utc_iso(week_start)
    program.week_end = to_utc_iso(week_start + PROGRAM_LENGTH)
    program.generated_at = utc_now_iso()
    save_program(user_id, program, db_path)
    return load_latest_program(user_id, db_path) # reload so the days and exercises carry their saved ids

# records what the user actually did for a program day. the prescription comes from the saved program,
# so the client only sends sets performed per program exercise id. exercises left out count as skipped.
# returns the id of the saved completed workout
def log_program_day(user_id: int, program_day_id: int, performed_sets: dict[int, list[CompletedSet]],
                    completed_at: str | None = None, db_path: str | None = None) -> int:
    _require_user(user_id, db_path)
    day = load_program_day(user_id, program_day_id, db_path)
    if day is None:
        raise NotFoundError(f"Program day {program_day_id} not found for user {user_id}")
    if day.completed:
        raise ConflictError(f"Program day {program_day_id} has already been logged")

    prescribed = {we.id: we for we in day.exercises}
    unknown_ids = set(performed_sets) - set(prescribed)
    if unknown_ids:
        raise ValueError(f"Exercises {sorted(unknown_ids)} are not part of program day {program_day_id}")

    completed_workout = CompletedWorkout(
        workout=day,
        completed_exercises=[
            CompletedExercise(workout_exercise=we, completed_sets=performed_sets[we.id])
            for we in day.exercises if we.id in performed_sets # keep the prescribed order
        ],
    )
    if completed_at is not None: # otherwise keep the dataclass default of now
        completed_workout.completed_at = completed_at
    return save_completed_workout(completed_workout, user_id, program_day_id=program_day_id, db_path=db_path)

def _require_user(user_id: int, db_path: str | None) -> None:
    if get_user(user_id, db_path) is None:
        raise NotFoundError(f"User {user_id} not found")
