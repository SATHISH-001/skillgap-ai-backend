"""Baseline: create any missing tables (safe on an existing database; does not alter columns)."""
from alembic import op

from app.database.base import Base
from app.models import models  # noqa: F401

revision = "0001"
down_revision = None


def upgrade():
    Base.metadata.create_all(op.get_bind())


def downgrade():
    pass  # never drop student data automatically
