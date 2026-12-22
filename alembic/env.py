from alembic import context

from app.database.base import Base
from app.database.session import engine
from app.models import models  # noqa: F401

with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
