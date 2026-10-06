# tests/test_api.py
import copy
import os
import pytest
from fastapi.testclient import TestClient

from app.database import initialize_full_schema, load_full_history, save_completed_workout
from app.models import WorkoutType
import api.routes as routes_module
from app.programs import generate_program_for_user

TEST_DB_PATH = "test_workout_history.db"

@pytest.fixture
def test_db(monkeypatch):
    if os.path.exists(TEST_DB_PATH):
        os.remove(TEST_DB_PATH)
    initialize_full_schema(db_path=TEST_DB_PATH)

    # redirect the route module's calls to the test database
    monkeypatch.setattr(routes_module, "load_full_history",
                         lambda: load_full_history(db_path=TEST_DB_PATH))
    monkeypatch.setattr(routes_module, "save_completed_workout",
                         lambda cw: save_completed_workout(cw, db_path=TEST_DB_PATH))
    monkeypatch.setattr(routes_module, "generate_program_for_user",
                         lambda profile: generate_program_for_user(profile, db_path=TEST_DB_PATH))

    yield TEST_DB_PATH

    if os.path.exists(TEST_DB_PATH):
        os.remove(TEST_DB_PATH)

@pytest.fixture
def client(test_db):
    return TestClient(routes_module.app)


VALID_PAYLOAD = {
    "workout": {
        "workout_type": "upper_strength",
        "exercises": [{
            "exercise_id": "barbell_bench_press",
            "emphasis": "strength",
            "sets": 4, "min_reps": 4, "max_reps": 6, "rest_seconds": 180,
            "recommended_weight": 185.0,
        }],
    },
    "completed_exercises": [{
        "workout_exercise": {
            "exercise_id": "barbell_bench_press",
            "emphasis": "strength",
            "sets": 4, "min_reps": 4, "max_reps": 6, "rest_seconds": 180,
            "recommended_weight": 185.0,
        },
        "completed_sets": [
            {"reps": 6, "weight": 185.0},
            {"reps": 6, "weight": 185.0},
        ],
    }],
}


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_workout_history_empty(client):
    response = client.get("/workout-history")
    assert response.status_code == 200
    assert response.json() == []


def test_post_completed_workout_persists(client):
    response = client.post("/completed-workouts", json=VALID_PAYLOAD)
    assert response.status_code == 200

    history = load_full_history(db_path=TEST_DB_PATH)
    assert len(history) == 1
    assert history[0].workout.workout_type == WorkoutType.UPPER_STRENGTH
    assert history[0].completed_exercises[0].completed_sets[0].reps == 6


def test_post_completed_workout_malformed_body(client):
    bad_payload = {"workout": {"workout_type": "upper_strength", "exercises": []}}
    response = client.post("/completed-workouts", json=bad_payload)
    assert response.status_code == 422  # missing completed_exercises entirely


def test_post_completed_workout_unknown_exercise_id(client):
    bad_payload = {
        "workout": {"workout_type": "upper_strength", "exercises": [{
            "exercise_id": "not_a_real_exercise",
            "emphasis": "strength", "sets": 3, "min_reps": 8, "max_reps": 12,
            "rest_seconds": 90, "recommended_weight": None,
        }]},
        "completed_exercises": VALID_PAYLOAD["completed_exercises"],
    }
    response = client.post("/completed-workouts", json=bad_payload)
    assert response.status_code == 422
    assert "Unknown exercise_id" in response.json()["detail"]


def _payload_with(**workout_exercise_overrides):
    # deep copy of VALID_PAYLOAD with fields of the completed exercise's workout_exercise replaced
    payload = copy.deepcopy(VALID_PAYLOAD)
    payload["completed_exercises"][0]["workout_exercise"].update(workout_exercise_overrides)
    return payload


@pytest.mark.parametrize("overrides", [
    {"sets": 0},
    {"sets": -3},
    {"min_reps": 0},
    {"min_reps": 10, "max_reps": 2},
    {"rest_seconds": -1},
    {"recommended_weight": -5.0},
])
def test_post_completed_workout_rejects_invalid_prescription(client, overrides):
    response = client.post("/completed-workouts", json=_payload_with(**overrides))
    assert response.status_code == 422
    assert load_full_history(db_path=TEST_DB_PATH) == []


def test_post_completed_workout_rejects_negative_set_values(client):
    payload = copy.deepcopy(VALID_PAYLOAD)
    payload["completed_exercises"][0]["completed_sets"][0] = {"reps": -1, "weight": -10.0}
    assert client.post("/completed-workouts", json=payload).status_code == 422


def test_post_completed_workout_rejects_empty_lists(client):
    no_sets = copy.deepcopy(VALID_PAYLOAD)
    no_sets["completed_exercises"][0]["completed_sets"] = []
    no_exercises = copy.deepcopy(VALID_PAYLOAD)
    no_exercises["completed_exercises"] = []
    no_prescribed = copy.deepcopy(VALID_PAYLOAD)
    no_prescribed["workout"]["exercises"] = []

    for payload in (no_sets, no_exercises, no_prescribed):
        assert client.post("/completed-workouts", json=payload).status_code == 422
    assert load_full_history(db_path=TEST_DB_PATH) == []


def test_post_completed_workout_uses_client_completed_at_normalized_to_utc(client):
    payload = copy.deepcopy(VALID_PAYLOAD)
    payload["completed_at"] = "2026-03-01T18:30:00-05:00"
    assert client.post("/completed-workouts", json=payload).status_code == 200

    history = load_full_history(db_path=TEST_DB_PATH)
    assert history[0].completed_at == "2026-03-01T23:30:00.000000+00:00"


def test_post_completed_workout_defaults_completed_at_to_server_time(client):
    from datetime import datetime, timezone

    before = datetime.now(timezone.utc)
    assert client.post("/completed-workouts", json=VALID_PAYLOAD).status_code == 200
    after = datetime.now(timezone.utc)

    completed_at = datetime.fromisoformat(load_full_history(db_path=TEST_DB_PATH)[0].completed_at)
    assert before <= completed_at <= after


@pytest.mark.parametrize("completed_at", [
    "2026-03-01T18:30:00",          # no timezone offset
    "2999-01-01T00:00:00+00:00",    # in the future
    "not a date",
])
def test_post_completed_workout_rejects_invalid_completed_at(client, completed_at):
    payload = copy.deepcopy(VALID_PAYLOAD)
    payload["completed_at"] = completed_at
    assert client.post("/completed-workouts", json=payload).status_code == 422
    assert load_full_history(db_path=TEST_DB_PATH) == []


PROFILE_PAYLOAD = {
    "goal": "strength", "experience": "advanced", "days_per_week": 5, "max_workout_minutes": 60,
    "available_equipment": ["barbell", "dumbbell", "bench", "squat_rack", "cable", "pullup_bar", "smith_machine",
                            "low_cable_row_machine", "lat_pulldown_machine", "leg_press_machine",
                            "leg_extension_machine", "leg_curl_machine", "calf_raise_machine", "pec_deck_machine",
                            "bodyweight"],
    "excluded_exercise_ids": [], "avoided_exercise_ids": [], "preferred_exercise_ids": ["barbell_bench_press"],
}


def test_workout_program_uses_posted_history(client):
    assert client.post("/completed-workouts", json=VALID_PAYLOAD).status_code == 200

    response = client.post("/workout-program", json=PROFILE_PAYLOAD)
    assert response.status_code == 200

    workouts = response.json()["workouts"]
    assert [w["workout_type"] for w in workouts] == [
        "upper_strength", "lower_strength", "push_hypertrophy", "pull_hypertrophy", "legs_hypertrophy"]
    bench = next(e for e in workouts[0]["exercises"] if e["exercise"]["id"] == "barbell_bench_press")
    # VALID_PAYLOAD logged only 2 of 4 prescribed sets at 185, so the weight is held rather than progressed
    assert bench["recommended_weight"] == 185.0


@pytest.mark.parametrize("overrides", [
    {"days_per_week": 3},                              # no template for 3 days
    {"available_equipment": ["bodyweight"]},           # slots can't be filled
    {"preferred_exercise_ids": ["not_a_real_exercise"]},
])
def test_workout_program_rejects_unusable_profile(client, overrides):
    response = client.post("/workout-program", json={**PROFILE_PAYLOAD, **overrides})
    assert response.status_code == 422
