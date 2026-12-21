"""service lists for each trade, one main trade for each business

Revision ID: b4d2c90e71aa
Revises: 8442b8c9d52c
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "b4d2c90e71aa"
down_revision: str | None = "8442b8c9d52c"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "trade_services",
        sa.Column("trade_id", sa.Uuid(), nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["trade_id"], ["trades.id"], name=op.f("fk_trade_services_trade_id_trades")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_trade_services")),
        sa.UniqueConstraint("trade_id", "slug", name=op.f("uq_trade_services_trade_id_slug")),
    )
    op.add_column("services", sa.Column("trade_service_id", sa.Uuid(), nullable=True))
    op.create_index(op.f("ix_services_trade_service_id"), "services", ["trade_service_id"])
    op.create_foreign_key(
        op.f("fk_services_trade_service_id_trade_services"),
        "services",
        "trade_services",
        ["trade_service_id"],
        ["id"],
    )

    op.execute(
        "UPDATE trades SET slug = 'general-maintenance', name = 'General maintenance' "
        "WHERE slug = 'handymen'"
    )
    # Geysers become a service of plumbers. The old row stays, because past searches point to it.
    op.execute(
        "INSERT INTO business_trades (business_id, trade_id) "
        "SELECT bt.business_id, p.id FROM business_trades bt "
        "JOIN trades g ON g.id = bt.trade_id AND g.slug = 'geysers' "
        "JOIN trades p ON p.slug = 'plumbers' ON CONFLICT DO NOTHING"
    )
    op.execute(
        "DELETE FROM business_trades USING trades "
        "WHERE trades.id = trade_id AND trades.slug = 'geysers'"
    )
    op.execute(
        "UPDATE prospects SET trade_id = p.id FROM trades g, trades p "
        "WHERE g.slug = 'geysers' AND p.slug = 'plumbers' AND prospects.trade_id = g.id"
    )
    op.execute("UPDATE trades SET is_active = false WHERE slug = 'geysers'")

    op.add_column("businesses", sa.Column("main_trade_id", sa.Uuid(), nullable=True))
    op.add_column("businesses", sa.Column("second_trade_id", sa.Uuid(), nullable=True))
    op.add_column("businesses", sa.Column("second_trade_status", sa.String(16), nullable=True))
    op.add_column(
        "businesses",
        sa.Column("other_jobs", sa.Boolean(), server_default="true", nullable=False),
    )
    # The first two trades by name stay. An admin approved them with the listing.
    op.execute(
        "CREATE TEMPORARY TABLE ranked ON COMMIT DROP AS "
        "SELECT bt.business_id, bt.trade_id, row_number() OVER "
        "(PARTITION BY bt.business_id ORDER BY t.name) AS place "
        "FROM business_trades bt JOIN trades t ON t.id = bt.trade_id"
    )
    op.execute(
        "UPDATE businesses SET main_trade_id = ranked.trade_id FROM ranked "
        "WHERE ranked.business_id = businesses.id AND ranked.place = 1"
    )
    op.execute(
        "UPDATE businesses SET second_trade_id = ranked.trade_id, "
        "second_trade_status = 'approved' FROM ranked "
        "WHERE ranked.business_id = businesses.id AND ranked.place = 2"
    )
    op.execute(
        "DELETE FROM business_trades USING ranked "
        "WHERE ranked.business_id = business_trades.business_id "
        "AND ranked.trade_id = business_trades.trade_id AND ranked.place > 2"
    )
    op.alter_column("businesses", "main_trade_id", nullable=False)
    for column in ("main_trade_id", "second_trade_id"):
        op.create_foreign_key(
            op.f(f"fk_businesses_{column}_trades"), "businesses", "trades", [column], ["id"]
        )
    op.create_check_constraint(
        op.f("ck_businesses_second_trade_status"),
        "businesses",
        "second_trade_status IN ('pending', 'approved', 'refused')",
    )
    op.create_check_constraint(
        op.f("ck_businesses_second_trade_given"),
        "businesses",
        "(second_trade_id IS NULL) = (second_trade_status IS NULL)",
    )
    op.create_check_constraint(
        op.f("ck_businesses_second_trade_differs"),
        "businesses",
        "second_trade_id <> main_trade_id",
    )


def downgrade() -> None:
    op.drop_column("businesses", "other_jobs")
    for name in ("second_trade_status", "second_trade_given", "second_trade_differs"):
        op.drop_constraint(op.f(f"ck_businesses_{name}"), "businesses", type_="check")
    op.drop_column("businesses", "second_trade_status")
    op.drop_column("businesses", "second_trade_id")
    op.drop_column("businesses", "main_trade_id")
    op.execute("UPDATE trades SET is_active = true WHERE slug = 'geysers'")
    op.execute(
        "UPDATE trades SET slug = 'handymen', name = 'Handymen' WHERE slug = 'general-maintenance'"
    )
    op.drop_column("services", "trade_service_id")
    op.drop_table("trade_services")
