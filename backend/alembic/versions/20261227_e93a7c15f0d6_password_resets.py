"""a link to choose a new password

Revision ID: e93a7c15f0d6
Revises: d18f4b6a27c3
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "e93a7c15f0d6"
down_revision: str | None = "d18f4b6a27c3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD = "booking_id, lead_id, campaign_id, report_id, invoice_id"


def _one_subject(columns: str) -> None:
    name = op.f("ck_jobs_one_subject")
    op.drop_constraint(name, "jobs", type_="check")
    op.create_check_constraint(name, "jobs", f"num_nonnulls({columns}) = 1")


def upgrade() -> None:
    op.create_table(
        "password_resets",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_password_resets_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_password_resets")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_password_resets_token_hash")),
    )
    op.add_column("jobs", sa.Column("user_id", sa.Uuid(), nullable=True))
    op.create_index(op.f("ix_jobs_user_id"), "jobs", ["user_id"])
    op.create_foreign_key(
        op.f("fk_jobs_user_id_users"), "jobs", "users", ["user_id"], ["id"], ondelete="CASCADE"
    )
    _one_subject(f"{OLD}, user_id")


def downgrade() -> None:
    op.execute("DELETE FROM jobs WHERE user_id IS NOT NULL")
    _one_subject(OLD)
    op.drop_constraint(op.f("fk_jobs_user_id_users"), "jobs", type_="foreignkey")
    op.drop_index(op.f("ix_jobs_user_id"), table_name="jobs")
    op.drop_column("jobs", "user_id")
    op.drop_table("password_resets")
