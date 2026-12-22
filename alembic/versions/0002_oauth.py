"""OAuth: identity details on oauth_accounts and the single-use oauth_transactions table.

Additive only. Safe to run after 0001 on both fresh and existing databases."""
import sqlalchemy as sa
from alembic import op

from app.models.models import OAuthTransaction

revision = "0002"
down_revision = "0001"

_COLUMNS = {
    "email": sa.String(254),
    "created_at": sa.DateTime(timezone=True),
    "last_login_at": sa.DateTime(timezone=True),
}


def upgrade():
    bind = op.get_bind()
    existing = {c["name"] for c in sa.inspect(bind).get_columns("oauth_accounts")}
    for name, kind in _COLUMNS.items():
        if name not in existing:
            op.add_column("oauth_accounts", sa.Column(name, kind, nullable=True))
    OAuthTransaction.__table__.create(bind, checkfirst=True)


def downgrade():
    OAuthTransaction.__table__.drop(op.get_bind(), checkfirst=True)
    for name in _COLUMNS:
        op.drop_column("oauth_accounts", name)
