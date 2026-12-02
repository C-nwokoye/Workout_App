# tests/test_api.py
import pytest
from fastapi.testclient import TestClient

import api.routes as routes_module
from app.auth import create_account
from app.database import load_full_history

PASSWORD = "correct horse"


@pytest.fixture
def anon_client(test_db_url):
    # test_db_url points DATABASE_URL at an empty test database; using the client as a context manager
    # runs the app's startup (lifespan), which creates the schema there just like a real server start
    with TestClient(routes_module.app) as test_client:
        yield test_client


@pytest.fixture
def account(anon_client):
    return create_account("sam", PASSWORD)


@pytest.fixture
def client(anon_client, account):
    # the test client keeps cookies between requests like a browser, so after this every request is logged in
    assert anon_client.post("/auth/login", json={"username": "sam", "password": PASSWORD}).status_code == 200
    return anon_client


PROFILE_PAYLOAD = {
    "goal": "strength", "experience": "advanced", "days_per_week": 5, "max_workout_minutes": 60,
    "available_equipment": ["barbell", "dumbbell", "bench", "squat_rack", "cable", "pullup_bar", "smith_machine",
                            "low_cable_row_machine", "lat_pulldown_machine", "leg_press_machine",
                            "leg_extension_machine", "leg_curl_machine", "calf_raise_machine", "pec_deck_machine",
                            "bodyweight"],
    "excluded_exercise_ids": [], "avoided_exercise_ids": [], "preferred_exercise_ids": ["barbell_bench_press"],
}

USER = "/me"


@pytest.fixture
def program(client):
    assert client.put(f"{USER}/profile", json=PROFILE_PAYLOAD).status_code == 200
    response = client.get(f"{USER}/program/current")
    assert response.status_code == 200
    return response.json()


def _log_payload(day, completed_at=None):
    # one set of 5 @ 100 for every prescribed exercise in the day
    payload = {"exercises": [{"program_exercise_id": e["id"], "completed_sets": [{"reps": 5, "weight": 100.0}]}
                             for e in day["exercises"]]}
    if completed_at is not None:
        payload["completed_at"] = completed_at
    return payload


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


# --- catalog ---

def test_exercises_lists_the_catalog(client):
    exercises = client.get("/exercises").json()
    assert "barbell_bench_press" in {e["id"] for e in exercises}
    assert [e["name"] for e in exercises] == sorted(e["name"] for e in exercises)


def test_options_lists_enum_values(client):
    options = client.get("/options").json()
    assert "strength_hypertrophy" in options["goals"]
    assert options["experience_levels"] == ["beginner", "intermediate", "advanced"]
    assert "barbell" in options["equipment"]


# --- login ---

def test_login_sets_a_session_cookie(anon_client, account):
    response = anon_client.post("/auth/login", json={"username": "sam", "password": PASSWORD})
    assert response.status_code == 200
    assert response.json()["username"] == "sam"
    assert "session" in anon_client.cookies
    assert anon_client.get("/auth/me").json()["id"] == account.id


def test_login_ignores_username_case_and_spaces(anon_client, account):
    assert anon_client.post("/auth/login", json={"username": " Sam ", "password": PASSWORD}).status_code == 200


@pytest.mark.parametrize("username, password", [("sam", "wrong password"), ("nobody", PASSWORD)])
def test_login_rejects_bad_credentials(anon_client, account, username, password):
    response = anon_client.post("/auth/login", json={"username": username, "password": password})
    assert response.status_code == 401
    assert response.json()["detail"] == "Wrong username or password"
    assert "session" not in anon_client.cookies


@pytest.mark.parametrize("method, path", [
    ("get", "/auth/me"), ("get", "/me/profile"), ("put", "/me/profile"), ("get", "/me/program/current"),
    ("post", "/me/program/days/1/log"), ("get", "/me/history"),
])
def test_user_routes_need_a_login(anon_client, method, path):
    assert anon_client.request(method, path, json={}).status_code == 401


def test_unknown_session_cookie_is_rejected(anon_client):
    anon_client.cookies.set("session", "made-up-token")
    assert anon_client.get("/auth/me").status_code == 401


def test_logout_ends_the_session(client):
    token = client.cookies["session"]
    assert client.post("/auth/logout").status_code == 204
    assert client.get("/auth/me").status_code == 401
    # the old token no longer works even if a browser still sends it
    client.cookies.set("session", token)
    assert client.get("/auth/me").status_code == 401


def test_users_only_see_their_own_data(client, program):
    day = program["workouts"][0]
    assert client.post(f"{USER}/program/days/{day['id']}/log", json=_log_payload(day)).status_code == 201

    create_account("alex", PASSWORD)
    client.post("/auth/logout")
    client.post("/auth/login", json={"username": "alex", "password": PASSWORD})

    assert client.get(f"{USER}/history").json() == []
    assert client.get(f"{USER}/profile").status_code == 404
    # another user's program day can't be logged
    assert client.post(f"{USER}/program/days/{program['workouts'][1]['id']}/log",
                       json=_log_payload(program["workouts"][1])).status_code == 404


# --- profiles ---

def test_profile_save_and_read(client):
    assert client.get(f"{USER}/profile").status_code == 404  # none saved yet

    response = client.put(f"{USER}/profile", json=PROFILE_PAYLOAD)
    assert response.status_code == 200

    saved = client.get(f"{USER}/profile").json()
    assert saved["goal"] == "strength"
    assert set(saved["available_equipment"]) == set(PROFILE_PAYLOAD["available_equipment"])
    assert saved["preferred_exercise_ids"] == ["barbell_bench_press"]


@pytest.mark.parametrize("overrides", [
    {"days_per_week": 0},
    {"days_per_week": 8},
    {"preferred_exercise_ids": ["not_a_real_exercise"]},
    {"available_equipment": ["teleporter"]},
])
def test_profile_rejects_invalid_values(client, overrides):
    assert client.put(f"{USER}/profile", json={**PROFILE_PAYLOAD, **overrides}).status_code == 422


# --- programs ---

def test_current_program_needs_a_profile(client):
    response = client.get(f"{USER}/program/current")
    assert response.status_code == 404
    assert "no profile" in response.json()["detail"]


def test_current_program_is_saved_and_stable(client, program):
    assert [w["workout_type"] for w in program["workouts"]] == [
        "upper_strength", "lower_strength", "push_hypertrophy", "pull_hypertrophy", "legs_hypertrophy"]
    assert all(w["id"] is not None and w["completed"] is False for w in program["workouts"])
    assert client.get(f"{USER}/program/current").json() == program  # same week, same program


@pytest.mark.parametrize("overrides", [
    {"days_per_week": 3},                      # no template for 3 days
    {"available_equipment": ["bodyweight"]},   # slots can't be filled
])
def test_current_program_rejects_unusable_profile(client, overrides):
    client.put(f"{USER}/profile", json={**PROFILE_PAYLOAD, **overrides})
    assert client.get(f"{USER}/program/current").status_code == 422


# --- logging ---

def test_log_program_day(client, program):
    day = program["workouts"][0]
    response = client.post(f"{USER}/program/days/{day['id']}/log",
                           json=_log_payload(day, completed_at="2026-03-01T18:30:00-05:00"))
    assert response.status_code == 201

    current = client.get(f"{USER}/program/current").json()
    assert current["workouts"][0]["completed"] is True

    history = client.get(f"{USER}/history").json()
    assert len(history) == 1
    assert history[0]["id"] == response.json()["id"]
    assert history[0]["program_day_id"] == day["id"]
    # program-only fields are left out of history instead of coming back null
    assert "id" not in history[0]["workout"] and "completed" not in history[0]["workout"]
    assert "id" not in history[0]["workout"]["exercises"][0]
    assert "id" not in history[0]["completed_exercises"][0]["workout_exercise"]
    assert history[0]["completed_at"] == "2026-03-01T23:30:00.000000+00:00"  # normalized to UTC
    # the prescription in history came from the saved program, not the request
    assert history[0]["completed_exercises"][0]["workout_exercise"]["sets"] == day["exercises"][0]["sets"]


def test_log_defaults_completed_at_to_server_time(client, account, program):
    from datetime import datetime, timezone

    day = program["workouts"][0]
    before = datetime.now(timezone.utc)
    client.post(f"{USER}/program/days/{day['id']}/log", json=_log_payload(day))
    after = datetime.now(timezone.utc)

    completed_at = datetime.fromisoformat(load_full_history(account.id)[0].completed_at)
    assert before <= completed_at <= after


def test_log_same_day_twice_is_409(client, program):
    day = program["workouts"][0]
    assert client.post(f"{USER}/program/days/{day['id']}/log", json=_log_payload(day)).status_code == 201
    assert client.post(f"{USER}/program/days/{day['id']}/log", json=_log_payload(day)).status_code == 409


def test_log_unknown_day_is_404(client, program):
    day = program["workouts"][0]
    assert client.post(f"{USER}/program/days/99999/log", json=_log_payload(day)).status_code == 404


def test_log_exercise_from_another_day_is_422(client, account, program):
    day, other_day = program["workouts"][0], program["workouts"][1]
    response = client.post(f"{USER}/program/days/{day['id']}/log", json=_log_payload(other_day))
    assert response.status_code == 422
    assert load_full_history(account.id) == []


@pytest.mark.parametrize("make_payload", [
    lambda day: {"exercises": []},                                                          # nothing logged
    lambda day: {"exercises": [{"program_exercise_id": day["exercises"][0]["id"], "completed_sets": []}]},
    lambda day: {"exercises": [{"program_exercise_id": day["exercises"][0]["id"],
                                "completed_sets": [{"reps": -1, "weight": 100.0}]}]},
    lambda day: {"exercises": [{"program_exercise_id": day["exercises"][0]["id"],
                                "completed_sets": [{"reps": 5, "weight": -10.0}]}]},
    lambda day: {**_log_payload(day), "exercises": _log_payload(day)["exercises"] * 2},     # duplicate ids
    lambda day: _log_payload(day, completed_at="2026-03-01T18:30:00"),                      # no timezone
    lambda day: _log_payload(day, completed_at="2999-01-01T00:00:00+00:00"),                # in the future
    lambda day: _log_payload(day, completed_at="not a date"),
])
def test_log_rejects_invalid_payload(client, account, program, make_payload):
    day = program["workouts"][0]
    assert client.post(f"{USER}/program/days/{day['id']}/log", json=make_payload(day)).status_code == 422
    assert load_full_history(account.id) == []


def test_history_starts_empty(client):
    response = client.get(f"{USER}/history")
    assert response.status_code == 200
    assert response.json() == []
