import _boot  # noqa: F401
from app.database.init_db import init_db
from app.database.session import SessionLocal
from app.utils.seeding import seed_skills

if __name__ == "__main__":
    init_db()
    with SessionLocal() as db:
        seed_skills(db)
    print("Skills and resources seeded.")
