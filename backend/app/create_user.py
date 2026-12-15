"""Create an admin user.

Run:  uv run --env-file .env python -m app.create_user
"""

import getpass
import os
import sys

from sqlalchemy import select

from app.db import make_session_factory
from app.models import User
from app.security import hash_password

MIN_PASSWORD_LENGTH = 12


def main() -> int:
    email = input("Email: ").strip().lower()
    if "@" not in email:
        print("That doesn't look like an email.")
        return 1

    password = getpass.getpass(f"Password (min {MIN_PASSWORD_LENGTH} characters): ")
    if len(password) < MIN_PASSWORD_LENGTH:
        print(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")
        return 1
    if password != getpass.getpass("Repeat password: "):
        print("Passwords don't match.")
        return 1

    session_factory = make_session_factory(os.environ["DATABASE_URL"])
    with session_factory() as session:
        if session.scalar(select(User).where(User.email == email)):
            print(f"A user with {email} already exists.")
            return 1
        session.add(User(email=email, password_hash=hash_password(password)))
        session.commit()

    print(f"User {email} created.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
