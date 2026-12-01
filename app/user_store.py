# saving and loading users and their profiles
from app.database import get_connection
from app.models import User, UserProfile, TrainingGoal, ExperienceLevel, Equipment, utc_now_iso

# maps each preference column in user_profile_exercises to the UserProfile field it fills
_PREFERENCE_FIELDS = {
    "excluded": "excluded_exercise_ids",
    "avoided": "avoided_exercise_ids",
    "preferred": "preferred_exercise_ids",
}

def create_user(name: str, db_url: str | None = None) -> User:
    created_at = utc_now_iso()
    with get_connection(db_url) as conn:
        user_id = conn.execute("INSERT INTO users (name, created_at) VALUES (%s, %s) RETURNING id",
                               (name, created_at)).fetchone()["id"]
    return User(id=user_id, name=name, created_at=created_at)

def get_user(user_id: int, db_url: str | None = None) -> User | None:
    with get_connection(db_url) as conn:
        row = conn.execute("SELECT id, name, created_at FROM users WHERE id = %s", (user_id,)).fetchone()
    return User(id=row["id"], name=row["name"], created_at=row["created_at"]) if row else None

# creates or replaces the user's profile
def save_profile(user_id: int, profile: UserProfile, db_url: str | None = None) -> None:
    with get_connection(db_url) as conn: # one transaction, so a failure part way through leaves the old profile intact
        conn.execute("""
        INSERT INTO user_profiles (user_id, goal, experience, days_per_week, max_workout_minutes, updated_at)
        VALUES (%s, %s, %s, %s, %s, %s)
        ON CONFLICT (user_id) DO UPDATE SET
            goal = excluded.goal, experience = excluded.experience, days_per_week = excluded.days_per_week,
            max_workout_minutes = excluded.max_workout_minutes, updated_at = excluded.updated_at
        """, (user_id, profile.goal.value, profile.experience.value, profile.days_per_week,
              profile.max_workout_minutes, utc_now_iso()))
        # replace the set fields wholesale rather than working out what changed
        conn.execute("DELETE FROM user_profile_equipment WHERE user_id = %s", (user_id,))
        conn.execute("DELETE FROM user_profile_exercises WHERE user_id = %s", (user_id,))
        cur = conn.cursor()
        cur.executemany("INSERT INTO user_profile_equipment (user_id, equipment) VALUES (%s, %s)",
                        [(user_id, equipment.value) for equipment in profile.available_equipment])
        cur.executemany("INSERT INTO user_profile_exercises (user_id, exercise_id, preference) VALUES (%s, %s, %s)",
                        [(user_id, exercise_id, preference)
                         for preference, field_name in _PREFERENCE_FIELDS.items()
                         for exercise_id in getattr(profile, field_name)])

def load_profile(user_id: int, db_url: str | None = None) -> UserProfile | None:
    with get_connection(db_url) as conn:
        row = conn.execute("SELECT * FROM user_profiles WHERE user_id = %s", (user_id,)).fetchone()
        if row is None:
            return None
        equipment_rows = conn.execute("SELECT equipment FROM user_profile_equipment WHERE user_id = %s", (user_id,)).fetchall()
        exercise_rows = conn.execute("SELECT exercise_id, preference FROM user_profile_exercises WHERE user_id = %s", (user_id,)).fetchall()

    exercise_ids = {field_name: set() for field_name in _PREFERENCE_FIELDS.values()}
    for exercise_row in exercise_rows:
        exercise_ids[_PREFERENCE_FIELDS[exercise_row["preference"]]].add(exercise_row["exercise_id"])

    return UserProfile(
        goal=TrainingGoal(row["goal"]),
        experience=ExperienceLevel(row["experience"]),
        days_per_week=row["days_per_week"],
        max_workout_minutes=row["max_workout_minutes"],
        available_equipment={Equipment(r["equipment"]) for r in equipment_rows},
        **exercise_ids,
    )

def load_profile_updated_at(user_id: int, db_url: str | None = None) -> str | None:
    with get_connection(db_url) as conn:
        row = conn.execute("SELECT updated_at FROM user_profiles WHERE user_id = %s", (user_id,)).fetchone()
    return row["updated_at"] if row else None
