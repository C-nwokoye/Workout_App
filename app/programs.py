# connects workout generation to the stored workout history
# plain python only: the API layer converts requests into domain objects before calling in here
from app.models import UserProfile, WorkoutProgram
from app.templates import select_weekly_template
from app.generator import generate_workout_program
from app.database import DEFAULT_DB_PATH, load_full_history

# builds a week of workouts for the user, using their saved history to recommend weights
# raises ValueError if no template fits the profile or a slot has no usable exercise
def generate_program_for_user(profile: UserProfile, db_path=DEFAULT_DB_PATH) -> WorkoutProgram:
    weekly_template = select_weekly_template(profile)
    workout_history = load_full_history(db_path) # oldest first, which the generator relies on
    return generate_workout_program(profile, weekly_template, workout_history)
