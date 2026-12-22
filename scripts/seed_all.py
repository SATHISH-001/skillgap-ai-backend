import _boot  # noqa: F401
from app.database.init_db import init_db
from app.database.session import SessionLocal
from app.utils.seeding import seed_all

if __name__ == "__main__":
    init_db()
    with SessionLocal() as db:
        seed_all(db)
    print("Seeded skills, resources, careers and draft questions.")
