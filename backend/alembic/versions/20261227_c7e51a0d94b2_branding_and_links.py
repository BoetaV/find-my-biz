"""logo, price list, pictures of services, prices per hour, and the owner's own links

Revision ID: c7e51a0d94b2
Revises: b4d2c90e71aa
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "c7e51a0d94b2"
down_revision: str | None = "b4d2c90e71aa"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _one_of(table: str, column: str, values: list[str]) -> None:
    listed = ", ".join(f"'{value}'" for value in values)
    name = op.f(f"ck_{table}_{column}")
    op.drop_constraint(name, table, type_="check")
    op.create_check_constraint(name, table, f"{column} IN ({listed})")


def upgrade() -> None:
    op.add_column("photos", sa.Column("kind", sa.String(16), server_default="work", nullable=False))
    op.create_check_constraint(
        op.f("ck_photos_kind"), "photos", "kind IN ('work', 'logo', 'flyer', 'service')"
    )
    op.create_index(
        "uq_photos_business_id_kind",
        "photos",
        ["business_id", "kind"],
        unique=True,
        postgresql_where=sa.text("kind IN ('logo', 'flyer')"),
    )
    for table in ("services", "bookings"):
        op.add_column(
            table, sa.Column("per_hour", sa.Boolean(), server_default="false", nullable=False)
        )
    op.create_check_constraint(
        op.f("ck_services_per_hour_has_price"), "services", "NOT per_hour OR price_type <> 'quote'"
    )
    op.add_column(
        "services", sa.Column("featured", sa.Boolean(), server_default="false", nullable=False)
    )
    op.add_column("services", sa.Column("photo_id", sa.Uuid(), nullable=True))
    op.create_index(op.f("ix_services_photo_id"), "services", ["photo_id"])
    op.create_foreign_key(
        op.f("fk_services_photo_id_photos"),
        "services",
        "photos",
        ["photo_id"],
        ["id"],
        ondelete="SET NULL",
    )
    _one_of("campaigns", "kind", ["ad", "post", "link"])
    _one_of("campaigns", "channel", ["facebook", "instagram", "qr", "referral", "whatsapp"])
    op.create_index(
        "uq_campaigns_own_link",
        "campaigns",
        ["business_id", "channel"],
        unique=True,
        postgresql_where=sa.text("kind = 'link'"),
    )


def downgrade() -> None:
    op.drop_index("uq_campaigns_own_link", table_name="campaigns")
    # Links become posts that are over, so what they brought in stays counted.
    op.execute("UPDATE campaigns SET kind = 'post', ends_on = starts_on WHERE kind = 'link'")
    op.execute("UPDATE campaigns SET channel = 'referral' WHERE channel = 'whatsapp'")
    _one_of("campaigns", "kind", ["ad", "post"])
    _one_of("campaigns", "channel", ["facebook", "instagram", "qr", "referral"])
    op.drop_column("services", "photo_id")
    op.drop_column("services", "featured")
    op.drop_constraint(op.f("ck_services_per_hour_has_price"), "services", type_="check")
    op.drop_column("services", "per_hour")
    op.drop_column("bookings", "per_hour")
    op.execute("DELETE FROM photos WHERE kind <> 'work'")
    op.drop_index("uq_photos_business_id_kind", table_name="photos")
    op.drop_constraint(op.f("ck_photos_kind"), "photos", type_="check")
    op.drop_column("photos", "kind")
