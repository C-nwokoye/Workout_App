import os
from contextlib import asynccontextmanager
from fastapi import Cookie, Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from app.auth import log_in
from app.database import close_pools, initialize_full_schema, load_full_history
from app.errors import ConflictError, NotFoundError
from app.exercises import EXERCISES
from app.models import Equipment, ExperienceLevel, TrainingGoal, User
from app.programs import get_current_program, log_program_day
from app.user_store import delete_session, get_session_user, load_profile, save_profile
from api.schemas import (
    CompletedWorkoutSchema, ExerciseSchema, LogWorkoutInputSchema, LoginSchema, OptionsSchema, UserProfileSchema,
    UserSchema, WorkoutProgramSchema, logged_workout_to_domain, user_profile_to_domain,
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

@app.get("/health") # decorator
# when there is a GET request at /health endpoint, call this function and return the result
# fastAPI automatically converts the returned dict into JSON
def health_check():
    return {"status": "ok"}

# --- login ---

SESSION_COOKIE = "session"
SESSION_MAX_AGE_SECONDS = 30 * 24 * 60 * 60 # the browser forgets the cookie after 30 days

def _secure_cookies() -> bool:
    # Secure cookies are only sent over HTTPS, so this is on in production and off for local http
    return os.environ.get("COOKIE_SECURE") == "1"

# a dependency: routes that list `user: User = Depends(current_user)` only run for a logged-in user
def current_user(session: str | None = Cookie(default=None)) -> User:
    user = get_session_user(session) if session else None
    if user is None:
        raise HTTPException(status_code=401, detail="Not logged in")
    return user

@app.post("/auth/login", response_model=UserSchema)
def login(payload: LoginSchema, response: Response):
    token = log_in(payload.username, payload.password)
    if token is None:
        raise HTTPException(status_code=401, detail="Wrong username or password")
    # httponly: page scripts can't read it; samesite=lax: other sites can't send it with their POSTs
    response.set_cookie(SESSION_COOKIE, token, max_age=SESSION_MAX_AGE_SECONDS, httponly=True, samesite="lax",
                        secure=_secure_cookies())
    return get_session_user(token)

@app.post("/auth/logout", status_code=204)
def logout(response: Response, session: str | None = Cookie(default=None)):
    if session:
        delete_session(session)
    response.delete_cookie(SESSION_COOKIE, httponly=True, samesite="lax", secure=_secure_cookies())

@app.get("/auth/me", response_model=UserSchema)
def read_me(user: User = Depends(current_user)):
    return user

# --- catalog: read-only data the front end uses to build forms ---

@app.get("/exercises", response_model=list[ExerciseSchema])
def list_exercises():
    return sorted(EXERCISES.values(), key=lambda exercise: exercise.name)

@app.get("/options", response_model=OptionsSchema)
def list_options():
    return OptionsSchema(goals=list(TrainingGoal), experience_levels=list(ExperienceLevel), equipment=list(Equipment))

# --- the logged-in user's profile ---

@app.put("/me/profile", response_model=UserProfileSchema)
# PUT because the whole profile is replaced each time
def update_profile(payload: UserProfileSchema, user: User = Depends(current_user)):
    try:
        profile = user_profile_to_domain(payload)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    save_profile(user.id, profile)
    return profile

@app.get("/me/profile", response_model=UserProfileSchema)
def read_profile(user: User = Depends(current_user)):
    profile = load_profile(user.id)
    if profile is None:
        raise NotFoundError("No profile yet")
    return profile

# --- programs and logging ---

@app.get("/me/program/current", response_model=WorkoutProgramSchema)
# generates and saves a new program when the previous week has ended, otherwise returns the saved one
def read_current_program(user: User = Depends(current_user)):
    try:
        return get_current_program(user.id)
    except ValueError as e: # unsupported days per week, or no usable exercise for a slot
        raise HTTPException(status_code=422, detail=str(e))

@app.post("/me/program/days/{program_day_id}/log", status_code=201)
# payload: someSchema tells FastAPI to read the incoming HTTP request body as JSON and run it through that
# schemas validation function befroe runnning the actual method
def log_workout(program_day_id: int, payload: LogWorkoutInputSchema, user: User = Depends(current_user)):
    performed_sets, completed_at = logged_workout_to_domain(payload)
    try:
        workout_id = log_program_day(user.id, program_day_id, performed_sets, completed_at)
    except ValueError as e: # exercise ids that aren't part of this program day
        raise HTTPException(status_code=422, detail=str(e))
    return {"id": workout_id, "status": "saved"}

@app.get("/me/history", response_model=list[CompletedWorkoutSchema])
# response model defines the exact schema the connected function should return
# response model requires each schema to specifically allow reading from non-dict objects
def read_history(user: User = Depends(current_user)):
    return load_full_history(user.id)
# FastAPI runs model_validate automatically using this return value based on what is passed to response_model
# after all model_validate calls run FastAPI serializes result and sends it to http as JSON
