"""a prospect can be found on its own website or page

Revision ID: d18f4b6a27c3
Revises: c7e51a0d94b2
"""

from collections.abc import Sequence

from alembic import op

revision: str = "d18f4b6a27c3"
down_revision: str | None = "c7e51a0d94b2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD = (
    "'referral', 'walk_in', 'supplier', 'chamber', 'support_office', 'trade_body', 'signage', "
    "'came_to_us'"
)


def _sources(listed: str) -> None:
    name = op.f("ck_prospects_source")
    op.drop_constraint(name, "prospects", type_="check")
    op.create_check_constraint(name, "prospects", f"source IN ({listed})")


def upgrade() -> None:
    _sources(f"{OLD}, 'own_page'")


def downgrade() -> None:
    op.execute("UPDATE prospects SET source = 'signage' WHERE source = 'own_page'")
    _sources(OLD)
