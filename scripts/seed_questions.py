import _boot  # noqa: F401
from app.database.session import SessionLocal
from app.utils.seeding import seed_questions

if __name__ == "__main__":
    with SessionLocal() as db:
        seed_questions(db)
    print("Draft question bank seeded (needs expert review).")
