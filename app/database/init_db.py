from app.database.base import Base
from app.database.session import engine
from app.models import models  # noqa: F401  (register tables)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
