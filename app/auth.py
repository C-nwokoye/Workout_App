# passwords and logins; storage lives in app.user_store
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.models import User
from app.user_store import create_session, create_user, load_login, set_password_hash

MIN_PASSWORD_LENGTH = 8

# argon2 hashes include their own random salt, so the same password never produces the same hash twice
_hasher = PasswordHasher()

def normalize_username(username: str) -> str:
    return username.strip().lower()

def _check_password_rules(password: str) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters")

def create_account(username: str, password: str, db_url: str | None = None) -> User:
    username = normalize_username(username)
    if not username:
        raise ValueError("Username can't be empty")
    _check_password_rules(password)
    return create_user(username, _hasher.hash(password), db_url)

# returns False if there is no such user
def change_password(username: str, password: str, db_url: str | None = None) -> bool:
    _check_password_rules(password)
    return set_password_hash(normalize_username(username), _hasher.hash(password), db_url)

# returns a new session token, or None if the username or password is wrong
def log_in(username: str, password: str, db_url: str | None = None) -> str | None:
    login = load_login(normalize_username(username), db_url)
    if login is None:
        return None
    user, password_hash = login
    try:
        _hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return None
    return create_session(user.id, db_url)
