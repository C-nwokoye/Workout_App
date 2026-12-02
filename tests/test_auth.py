import pytest

from app.auth import change_password, create_account, log_in
from app.errors import ConflictError
from app.user_store import get_session_user, load_login


def test_password_is_stored_hashed(initialized_db):
    create_account("sam", "correct horse")
    _, password_hash = load_login("sam")
    assert "correct horse" not in password_hash
    assert password_hash.startswith("$argon2")


def test_usernames_are_normalized(initialized_db):
    user = create_account("  Sam ", "correct horse")
    assert user.username == "sam"


def test_duplicate_username_is_a_conflict(initialized_db):
    create_account("sam", "correct horse")
    with pytest.raises(ConflictError):
        create_account("SAM", "another password")


@pytest.mark.parametrize("username, password", [("sam", "short"), ("   ", "correct horse")])
def test_create_account_rejects_invalid_input(initialized_db, username, password):
    with pytest.raises(ValueError):
        create_account(username, password)


def test_log_in_returns_a_session_for_that_user(initialized_db):
    user = create_account("sam", "correct horse")
    token = log_in("sam", "correct horse")
    assert get_session_user(token) == user
    assert log_in("sam", "wrong password") is None
    assert log_in("nobody", "correct horse") is None


def test_change_password(initialized_db):
    create_account("sam", "correct horse")
    assert change_password("Sam", "battery staple")
    assert log_in("sam", "correct horse") is None
    assert log_in("sam", "battery staple") is not None
    assert not change_password("nobody", "battery staple")
