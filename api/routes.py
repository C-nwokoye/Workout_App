from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from app.database import close_pools, initialize_full_schema, load_full_history
from app.errors import ConflictError, NotFoundError
from app.exercises import EXERCISES
from app.models import Equipment, ExperienceLevel, TrainingGoal
from app.programs import get_current_program, log_program_day
from app.user_store import create_user, get_user, load_profile, save_profile
from api.schemas import (
    CompletedWorkoutSchema, ExerciseSchema, LogWorkoutInputSchema, OptionsSchema, UserCreateSchema,
    UserProfileSchema, UserSchema, WorkoutProgramSchema, logged_workout_to_domain, user_profile_to_domain,
)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # runs once when the server starts: creates the tables if missing
    initialize_full_schema()
    yield
    # runs once when the server stops: closes the pooled database connections
    close_pools()

app = FastAPI(lifespan=lifespan)

# domain errors raised anywhere below a route are turned into HTTP responses here, so routes don't repeat it
@app.exception_handler(NotFoundError)
def handle_not_found(request: Request, exc: NotFoundError):
    return JSONResponse(status_code=404, content={"detail": str(exc)})

@app.exception_handler(ConflictError)
def handle_conflict(request: Request, exc: ConflictError):
    return JSONResponse(status_code=409, content={"detail": str(exc)})

def _require_user(user_id: int) -> None:
    if get_user(user_id) is None:
        raise NotFoundError(f"User {user_id} not found")

@app.get("/health") # decorator
# when there is a GET request at /health endpoint, call this function and return the result
# fastAPI automatically converts the returned dict into JSON
def health_check():
    return {"status": "ok"}

# --- catalog: read-only data the front end uses to build forms ---

@app.get("/exercises", response_model=list[ExerciseSchema])
def list_exercises():
    return sorted(EXERCISES.values(), key=lambda exercise: exercise.name)

@app.get("/options", response_model=OptionsSchema)
def list_options():
    return OptionsSchema(goals=list(TrainingGoal), experience_levels=list(ExperienceLevel), equipment=list(Equipment))

# --- users and profiles ---

@app.post("/users", response_model=UserSchema, status_code=201)
def create_new_user(payload: UserCreateSchema):
    return create_user(payload.name)

@app.get("/users/{user_id}", response_model=UserSchema)
def read_user(user_id: int):
    _require_user(user_id)
    return get_user(user_id)

@app.put("/users/{user_id}/profile", response_model=UserProfileSchema)
# PUT because the whole profile is replaced each time
def update_profile(user_id: int, payload: UserProfileSchema):
    _require_user(user_id)
    try:
        profile = user_profile_to_domain(payload)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    save_profile(user_id, profile)
    return profile

@app.get("/users/{user_id}/profile", response_model=UserProfileSchema)
def read_profile(user_id: int):
    _require_user(user_id)
    profile = load_profile(user_id)
    if profile is None:
        raise NotFoundError(f"User {user_id} has no profile yet")
    return profile

# --- programs and logging ---

@app.get("/users/{user_id}/program/current", response_model=WorkoutProgramSchema)
# generates and saves a new program when the previous week has ended, otherwise returns the saved one
def read_current_program(user_id: int):
    try:
        return get_current_program(user_id)
    except ValueError as e: # unsupported days per week, or no usable exercise for a slot
        raise HTTPException(status_code=422, detail=str(e))

@app.post("/users/{user_id}/program/days/{program_day_id}/log", status_code=201)
# payload: someSchema tells FastAPI to read the incoming HTTP request body as JSON and run it through that
# schemas validation function befroe runnning the actual method
def log_workout(user_id: int, program_day_id: int, payload: LogWorkoutInputSchema):
    performed_sets, completed_at = logged_workout_to_domain(payload)
    try:
        workout_id = log_program_day(user_id, program_day_id, performed_sets, completed_at)
    except ValueError as e: # exercise ids that aren't part of this program day
        raise HTTPException(status_code=422, detail=str(e))
    return {"id": workout_id, "status": "saved"}

@app.get("/users/{user_id}/history", response_model=list[CompletedWorkoutSchema])
# response model defines the exact schema the connected function should return
# response model requires each schema to specifically allow reading from non-dict objects
def read_history(user_id: int):
    _require_user(user_id)
    return load_full_history(user_id)
# FastAPI runs model_validate automatically using this return value based on what is passed to response_model
# after all model_validate calls run FastAPI serializes result and sends it to http as JSON
