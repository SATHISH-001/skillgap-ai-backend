"""email otp"""
import sqlalchemy as sa
from alembic import op

revision = "0003_email_otp"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if sa.inspect(op.get_bind()).has_table("email_otps"):
        return
    op.create_table("email_otps",
                    sa.Column("email", sa.String(254), primary_key=True),
                    sa.Column("code_hash", sa.String(64), nullable=False),
                    sa.Column("attempts", sa.Integer(), nullable=False),
                    sa.Column("sent_at", sa.DateTime(timezone=True), nullable=False))


def downgrade() -> None:
    op.drop_table("email_otps")
