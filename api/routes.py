from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from app.database import initialize_full_schema, load_full_history, save_completed_workout
from app.models import UserProfile
from app.programs import generate_program_for_user
from api.schemas import (
    CompletedWorkoutInputSchema, CompletedWorkoutSchema, UserProfileInputSchema, WorkoutProgramSchema,
    completed_workout_to_domain, user_profile_to_domain,
)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # runs once when the server starts: creates the tables if missing and migrates older databases
    initialize_full_schema()
    yield

app = FastAPI(lifespan=lifespan)

@app.get("/health") # decorator
# when there is a GET request at /health endpoint, call this function and return the result
# fastAPI automatically converts the returned dict into JSON
def health_check():
    return {"status": "ok"}

@app.get("/workout-history", response_model=list[CompletedWorkoutSchema])
# response model defines the exact schema the connected function should return
# response model requires each schema to specifically allow reading from non-dict objects
def get_workout_history():
    return load_full_history()
# FastAPI runs model_validate automatically using this return value based on what is passed to response_model
# after all model_validate calls run FastAPI serializes result and sends it to http as JSON

@app.post("/completed-workouts")
# payload: someSchema tells FastAPI to read the incoming HTTP request body as JSON and run it through that
# schemas validation function befroe runnning the actual method
def create_completed_workout(payload: CompletedWorkoutInputSchema):
    try:
        completed_workout = completed_workout_to_domain(payload)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    workout_id = save_completed_workout(completed_workout)
    return {"id": workout_id, "status": "saved"}

@app.post("/user-profile")
def get_user_profile(payload: UserProfileInputSchema) -> UserProfile:
    try:
        user_profile = user_profile_to_domain(payload)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return user_profile

@app.post("/workout-program", response_model=WorkoutProgramSchema)
# POST because the profile is sent in the request body; nothing is saved
def create_workout_program(payload: UserProfileInputSchema):
    try:
        profile = user_profile_to_domain(payload)
        return generate_program_for_user(profile)
    except ValueError as e: # unknown exercise ids, unsupported days per week, or no usable exercise for a slot
        raise HTTPException(status_code=422, detail=str(e))
