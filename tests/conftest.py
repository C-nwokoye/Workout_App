# fixtures to be used in our test file. automatically imported
import os

import psycopg
import pytest

from app.database import initialize_full_schema
from app.user_store import create_user
from app.models import UserProfile, TrainingGoal, ExperienceLevel, Equipment
from sample_data import build_sample_completed_workouts

# a separate database on the same server as development (docker-compose.yml), so tests never touch real data
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "postgresql://workout:workout@localhost:5432/workout_test")


@pytest.fixture(scope="session")
def _test_database():
    # create the test database once per test run if it doesn't exist yet.
    # CREATE DATABASE can't run inside a transaction, hence autocommit
    server_url, _, db_name = TEST_DATABASE_URL.rpartition("/")
    with psycopg.connect(f"{server_url}/postgres", autocommit=True) as conn:
        if conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (db_name,)).fetchone() is None:
            conn.execute(f'CREATE DATABASE "{db_name}"')
    return TEST_DATABASE_URL


@pytest.fixture
def test_db_url(_test_database, monkeypatch):
    # every test starts from an empty database: dropping the schema removes all tables, rows, and id sequences.
    # setting DATABASE_URL points every database call that isn't given an explicit url at the test database,
    # so code under test (including API routes) never touches the development database
    with psycopg.connect(_test_database, autocommit=True) as conn:
        conn.execute("DROP SCHEMA public CASCADE")
        conn.execute("CREATE SCHEMA public")
    monkeypatch.setenv("DATABASE_URL", _test_database)
    return _test_database


@pytest.fixture
def initialized_db(test_db_url):
    initialize_full_schema(test_db_url)
    return test_db_url


@pytest.fixture
def user_id(initialized_db):
    # most tests just need someone to own the data; the password hash is never checked here
    return create_user("default", "not-a-real-hash").id


@pytest.fixture
def sample_profile():
    return UserProfile(
        goal=TrainingGoal.STRENGTH_HYPERTROPHY,
        experience=ExperienceLevel.ADVANCED,
        days_per_week=5,
        max_workout_minutes=60,
        available_equipment={Equipment.BARBELL, Equipment.DUMBBELL, Equipment.BENCH},
        excluded_exercise_ids={"back_squat"},
        avoided_exercise_ids={"bulgarian_split_squat"},
        preferred_exercise_ids={"incline_dumbbell_bench_press"},
    )

@pytest.fixture
def sample_completed_workouts():
    return build_sample_completed_workouts()
