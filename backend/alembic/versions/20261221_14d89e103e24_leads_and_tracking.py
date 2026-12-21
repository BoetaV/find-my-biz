"""leads and tracking

Revision ID: 14d89e103e24
Revises: 3baae3bbe78e
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "14d89e103e24"
down_revision: str | None = "3baae3bbe78e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "campaigns",
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("channel", sa.String(length=16), nullable=False),
        sa.Column("code", sa.String(length=12), nullable=False),
        sa.Column("starts_on", sa.Date(), nullable=False),
        sa.Column("ends_on", sa.Date(), nullable=False),
        sa.Column("budget_cents", sa.Integer(), server_default="0", nullable=False),
        sa.Column("spend_cents", sa.Integer(), server_default="0", nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "channel IN ('facebook', 'instagram', 'qr', 'referral')",
            name=op.f("ck_campaigns_channel"),
        ),
        sa.CheckConstraint(
            "budget_cents >= 0 AND spend_cents >= 0", name=op.f("ck_campaigns_money_not_negative")
        ),
        sa.CheckConstraint("starts_on <= ends_on", name=op.f("ck_campaigns_starts_before_ends")),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], name=op.f("fk_campaigns_business_id_businesses")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_campaigns")),
        sa.UniqueConstraint("code", name=op.f("uq_campaigns_code")),
    )
    op.create_index(op.f("ix_campaigns_business_id"), "campaigns", ["business_id"], unique=False)
    op.create_table(
        "prospects",
        sa.Column("business_name", sa.String(length=120), nullable=False),
        sa.Column("trade_id", sa.Uuid(), nullable=False),
        sa.Column("town_id", sa.Uuid(), nullable=False),
        sa.Column("contact_name", sa.String(length=120), server_default="", nullable=False),
        sa.Column("phone", sa.String(length=16), nullable=False),
        sa.Column("source", sa.String(length=16), nullable=False),
        sa.Column("found_on", sa.Date(), nullable=False),
        sa.Column("consent", sa.String(length=8), server_default="unknown", nullable=False),
        sa.Column("consent_on", sa.Date(), nullable=True),
        sa.Column("consent_note", sa.String(length=300), server_default="", nullable=False),
        sa.Column("follow_up_by_id", sa.Uuid(), nullable=True),
        sa.Column("next_action_on", sa.Date(), nullable=True),
        sa.Column("notes", sa.String(length=1000), server_default="", nullable=False),
        sa.Column("is_busy", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("no_online_booking", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("stage", sa.String(length=16), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "consent <> 'given' OR consent_note <> ''", name=op.f("ck_prospects_consent_has_proof")
        ),
        sa.CheckConstraint(
            "consent IN ('unknown', 'asked', 'given', 'refused')", name=op.f("ck_prospects_consent")
        ),
        sa.CheckConstraint("phone ~ '^\\+[1-9][0-9]{6,14}$'", name=op.f("ck_prospects_phone_e164")),
        sa.CheckConstraint(
            "source IN ('referral', 'walk_in', 'supplier', 'chamber', 'support_office', 'trade_body', 'signage', 'came_to_us')",  # noqa: E501
            name=op.f("ck_prospects_source"),
        ),
        sa.CheckConstraint(
            "stage IN ('identified', 'contacted', 'interested', 'demo', 'signed_up', 'live', 'paying', 'not_now', 'declined', 'do_not_contact')",  # noqa: E501
            name=op.f("ck_prospects_stage"),
        ),
        sa.CheckConstraint(
            "stage NOT IN ('identified', 'contacted', 'interested', 'demo', 'signed_up', 'live') OR next_action_on IS NOT NULL",  # noqa: E501
            name=op.f("ck_prospects_open_has_next_action"),
        ),
        sa.ForeignKeyConstraint(
            ["follow_up_by_id"],
            ["users.id"],
            name=op.f("fk_prospects_follow_up_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["town_id"], ["places.id"], name=op.f("fk_prospects_town_id_places")
        ),
        sa.ForeignKeyConstraint(
            ["trade_id"], ["trades.id"], name=op.f("fk_prospects_trade_id_trades")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_prospects")),
        sa.UniqueConstraint("phone", name=op.f("uq_prospects_phone")),
    )
    op.create_index(
        op.f("ix_prospects_next_action_on"), "prospects", ["next_action_on"], unique=False
    )
    op.create_index(op.f("ix_prospects_stage"), "prospects", ["stage"], unique=False)
    op.create_index(op.f("ix_prospects_town_id"), "prospects", ["town_id"], unique=False)
    op.create_index(op.f("ix_prospects_trade_id"), "prospects", ["trade_id"], unique=False)
    op.create_table(
        "search_misses",
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("trade_id", sa.Uuid(), nullable=False),
        sa.Column("place_id", sa.Uuid(), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["place_id"], ["places.id"], name=op.f("fk_search_misses_place_id_places")
        ),
        sa.ForeignKeyConstraint(
            ["trade_id"], ["trades.id"], name=op.f("fk_search_misses_trade_id_trades")
        ),
        sa.PrimaryKeyConstraint("day", "trade_id", "place_id", name=op.f("pk_search_misses")),
    )
    op.create_table(
        "click_events",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column(
            "at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("campaign_id", sa.Uuid(), nullable=True),
        sa.Column("type", sa.String(length=16), nullable=False),
        sa.CheckConstraint(
            "type IN ('view', 'whatsapp', 'call', 'book')", name=op.f("ck_click_events_type")
        ),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], name=op.f("fk_click_events_business_id_businesses")
        ),
        sa.ForeignKeyConstraint(
            ["campaign_id"], ["campaigns.id"], name=op.f("fk_click_events_campaign_id_campaigns")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_click_events")),
    )
    op.create_index(
        "ix_click_events_business_id_at", "click_events", ["business_id", "at"], unique=False
    )
    op.create_index(
        op.f("ix_click_events_campaign_id"), "click_events", ["campaign_id"], unique=False
    )
    op.create_table(
        "leads",
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("campaign_id", sa.Uuid(), nullable=True),
        sa.Column("source", sa.String(length=16), nullable=False),
        sa.Column("customer_name", sa.String(length=120), nullable=False),
        sa.Column("customer_phone", sa.String(length=16), nullable=False),
        sa.Column("wants", sa.String(length=300), server_default="", nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("lost_reason", sa.String(length=16), nullable=True),
        sa.Column(
            "last_contact_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("waiting_since", sa.DateTime(timezone=True), nullable=True),
        sa.Column("answered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(status = 'lost') = (lost_reason IS NOT NULL)", name=op.f("ck_leads_lost_has_reason")
        ),
        sa.CheckConstraint(
            "customer_phone ~ '^\\+[1-9][0-9]{6,14}$'", name=op.f("ck_leads_phone_e164")
        ),
        sa.CheckConstraint(
            "lost_reason IN ('price', 'no_reply', 'too_far', 'not_available', 'cancelled', 'spam')",
            name=op.f("ck_leads_lost_reason"),
        ),
        sa.CheckConstraint(
            "source IN ('booking_form', 'whatsapp', 'call', 'facebook', 'instagram', 'qr', 'referral', 'direct')",  # noqa: E501
            name=op.f("ck_leads_source"),
        ),
        sa.CheckConstraint(
            "status IN ('new', 'contacted', 'quoted', 'booked', 'completed', 'lost')",
            name=op.f("ck_leads_status"),
        ),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], name=op.f("fk_leads_business_id_businesses")
        ),
        sa.ForeignKeyConstraint(
            ["campaign_id"], ["campaigns.id"], name=op.f("fk_leads_campaign_id_campaigns")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_leads")),
    )
    op.create_index(
        "ix_leads_business_id_phone", "leads", ["business_id", "customer_phone"], unique=False
    )
    op.create_index("ix_leads_business_id_status", "leads", ["business_id", "status"], unique=False)
    op.create_index(op.f("ix_leads_campaign_id"), "leads", ["campaign_id"], unique=False)
    op.add_column("bookings", sa.Column("campaign_id", sa.Uuid(), nullable=True))
    op.add_column("bookings", sa.Column("lead_id", sa.Uuid(), nullable=True))
    op.create_index(op.f("ix_bookings_campaign_id"), "bookings", ["campaign_id"], unique=False)
    op.create_index(op.f("ix_bookings_lead_id"), "bookings", ["lead_id"], unique=False)
    op.create_foreign_key(
        op.f("fk_bookings_lead_id_leads"),
        "bookings",
        "leads",
        ["lead_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        op.f("fk_bookings_campaign_id_campaigns"), "bookings", "campaigns", ["campaign_id"], ["id"]
    )
    op.add_column("jobs", sa.Column("lead_id", sa.Uuid(), nullable=True))
    op.alter_column("jobs", "booking_id", existing_type=sa.UUID(), nullable=True)
    op.create_index(op.f("ix_jobs_lead_id"), "jobs", ["lead_id"], unique=False)
    op.create_foreign_key(
        op.f("fk_jobs_lead_id_leads"), "jobs", "leads", ["lead_id"], ["id"], ondelete="CASCADE"
    )
    op.create_check_constraint(
        op.f("ck_jobs_one_subject"), "jobs", "num_nonnulls(booking_id, lead_id) = 1"
    )


def downgrade() -> None:
    op.drop_constraint(op.f("fk_jobs_lead_id_leads"), "jobs", type_="foreignkey")
    op.drop_index(op.f("ix_jobs_lead_id"), table_name="jobs")
    # Reminders about leads cannot exist without the leads table.
    op.execute("DELETE FROM jobs WHERE booking_id IS NULL")
    op.alter_column("jobs", "booking_id", existing_type=sa.UUID(), nullable=False)
    op.drop_column("jobs", "lead_id")
    op.drop_constraint(op.f("fk_bookings_campaign_id_campaigns"), "bookings", type_="foreignkey")
    op.drop_constraint(op.f("fk_bookings_lead_id_leads"), "bookings", type_="foreignkey")
    op.drop_index(op.f("ix_bookings_lead_id"), table_name="bookings")
    op.drop_index(op.f("ix_bookings_campaign_id"), table_name="bookings")
    op.drop_column("bookings", "lead_id")
    op.drop_column("bookings", "campaign_id")
    op.drop_index(op.f("ix_leads_campaign_id"), table_name="leads")
    op.drop_index("ix_leads_business_id_status", table_name="leads")
    op.drop_index("ix_leads_business_id_phone", table_name="leads")
    op.drop_table("leads")
    op.drop_index(op.f("ix_click_events_campaign_id"), table_name="click_events")
    op.drop_index("ix_click_events_business_id_at", table_name="click_events")
    op.drop_table("click_events")
    op.drop_table("search_misses")
    op.drop_index(op.f("ix_prospects_trade_id"), table_name="prospects")
    op.drop_index(op.f("ix_prospects_town_id"), table_name="prospects")
    op.drop_index(op.f("ix_prospects_stage"), table_name="prospects")
    op.drop_index(op.f("ix_prospects_next_action_on"), table_name="prospects")
    op.drop_table("prospects")
    op.drop_index(op.f("ix_campaigns_business_id"), table_name="campaigns")
    op.drop_table("campaigns")
