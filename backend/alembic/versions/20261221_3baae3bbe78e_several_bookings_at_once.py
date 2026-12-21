"""several bookings at once

Revision ID: 3baae3bbe78e
Revises: 0f52a3a85ada
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "3baae3bbe78e"
down_revision: str | None = "0f52a3a85ada"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NAME = "ex_bookings_no_overlap"
BLOCKING = sa.text("status IN ('requested', 'confirmed')")


def upgrade() -> None:
    op.add_column("bookings", sa.Column("lane", sa.Integer(), server_default="1", nullable=False))
    op.add_column(
        "businesses",
        sa.Column("bookings_at_once", sa.Integer(), server_default="1", nullable=False),
    )
    op.create_check_constraint(op.f("ck_bookings_lane_positive"), "bookings", "lane >= 1")
    op.create_check_constraint(
        op.f("ck_businesses_bookings_at_once"), "businesses", "bookings_at_once BETWEEN 1 AND 50"
    )
    # Both statements run in one transaction, so there is never a moment without the guard.
    op.drop_constraint(NAME, "bookings")
    op.create_exclude_constraint(
        NAME,
        "bookings",
        (sa.column("business_id"), "="),
        (sa.column("lane"), "="),
        (sa.column("during"), "&&"),
        where=BLOCKING,
        using="gist",
        deferrable=True,
        initially="IMMEDIATE",
    )


def downgrade() -> None:
    """Fails if bookings already run at the same time, because one lane cannot hold them."""
    op.drop_constraint(NAME, "bookings")
    op.create_exclude_constraint(
        NAME,
        "bookings",
        (sa.column("business_id"), "="),
        (sa.column("during"), "&&"),
        where=BLOCKING,
        using="gist",
    )
    op.drop_column("businesses", "bookings_at_once")
    op.drop_column("bookings", "lane")
