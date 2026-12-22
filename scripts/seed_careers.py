import _boot  # noqa: F401
from app.database.session import SessionLocal
from app.utils.seeding import seed_careers

if __name__ == "__main__":
    with SessionLocal() as db:
        seed_careers(db)
    print("Careers seeded (run seed_skills.py first).")
