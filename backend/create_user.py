"""Create or update a Lumina Write user manually in MariaDB.

Usage:
    python create_user.py <email> <password> [display_name]

Example (inside Docker Compose on EC2):
    docker compose exec backend python create_user.py student@example.com MyPass123 "Student Name"
"""
import sys
import uuid

from auth import hash_password
from database import _init_db_sync, get_db


def main() -> None:
    if len(sys.argv) < 3:
        print("Usage: python create_user.py <email> <password> [display_name]")
        sys.exit(1)

    email = sys.argv[1].strip().lower()
    password = sys.argv[2]
    display_name = sys.argv[3].strip() if len(sys.argv) >= 4 else email.split("@")[0]

    if len(password) < 6:
        print("Error: password must be at least 6 characters long.")
        sys.exit(1)

    _init_db_sync()
    pw_hash = hash_password(password)

    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM users WHERE email = %s LIMIT 1", (email,))
            existing = cur.fetchone()
            if existing:
                user_id = existing["id"]
                cur.execute(
                    "UPDATE users SET password_hash = %s, display_name = %s WHERE id = %s",
                    (pw_hash, display_name, user_id),
                )
                cur.execute(
                    "UPDATE profiles SET display_name = %s WHERE id = %s",
                    (display_name, user_id),
                )
                print(f"Updated existing user: {email} (id={user_id})")
            else:
                user_id = str(uuid.uuid4())
                cur.execute(
                    """
                    INSERT INTO users (id, email, password_hash, display_name)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (user_id, email, pw_hash, display_name),
                )
                cur.execute(
                    """
                    INSERT INTO profiles (id, display_name, target_cefr, daily_word_goal)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (user_id, display_name, "B1", 150),
                )
                print(f"Created user: {email} (id={user_id})")


if __name__ == "__main__":
    main()
