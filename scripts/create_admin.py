import getpass
import sys

import _boot  # noqa: F401
from sqlalchemy import select

from app.core.security import hash_password
from app.database.init_db import init_db
from app.database.session import SessionLocal
from app.models.models import Profile, User

if __name__ == "__main__":
    email = (sys.argv[1] if len(sys.argv) > 1 else input("Admin email: ")).lower().strip()
    password = getpass.getpass("Password (8+ chars, with a number): ")
    init_db()
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.email == email))
        if u:
            u.role = "admin"
        else:
            u = User(name="Admin", email=email, password_hash=hash_password(password), role="admin")
            u.profile = Profile(interests=[])
            db.add(u)
        db.commit()
    print(f"{email} is now an admin.")
