"""billing

Revision ID: 3eeddc4db500
Revises: 7abe5a7fc416
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "3eeddc4db500"
down_revision: str | None = "7abe5a7fc416"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "subscriptions",
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("plan", sa.String(length=16), nullable=False),
        sa.Column("price_cents", sa.Integer(), nullable=False),
        sa.Column("ad_budget_cents", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="active", nullable=False),
        sa.Column("next_invoice_on", sa.Date(), nullable=False),
        sa.Column("billing_day", sa.Integer(), nullable=False),
        sa.Column("ends_on", sa.Date(), nullable=True),
        sa.Column("card_token", sa.String(length=64), nullable=True),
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
            "(status = 'active') = (ends_on IS NULL)", name=op.f("ck_subscriptions_end_known")
        ),
        sa.CheckConstraint("plan IN ('promote', 'grow')", name=op.f("ck_subscriptions_plan")),
        sa.CheckConstraint(
            "status IN ('active', 'cancelled', 'ended')", name=op.f("ck_subscriptions_status")
        ),
        sa.CheckConstraint(
            "billing_day BETWEEN 1 AND 31", name=op.f("ck_subscriptions_billing_day")
        ),
        sa.CheckConstraint(
            "price_cents > 0 AND ad_budget_cents >= 0", name=op.f("ck_subscriptions_money")
        ),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], name=op.f("fk_subscriptions_business_id_businesses")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_subscriptions")),
    )
    op.create_index("ix_subscriptions_business_id", "subscriptions", ["business_id"], unique=False)
    op.create_index(
        "uq_subscriptions_one_per_business",
        "subscriptions",
        ["business_id"],
        unique=True,
        postgresql_where=sa.text("status <> 'ended'"),
    )
    op.create_table(
        "invoices",
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("subscription_id", sa.Uuid(), nullable=False),
        sa.Column("billed_to", sa.String(length=120), nullable=False),
        sa.Column("plan", sa.String(length=16), nullable=False),
        sa.Column("service_cents", sa.Integer(), nullable=False),
        sa.Column("ad_cents", sa.Integer(), nullable=False),
        sa.Column("issued_on", sa.Date(), nullable=False),
        sa.Column("due_on", sa.Date(), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=8), server_default="open", nullable=False),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("card_charge", sa.String(length=8), nullable=True),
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
            "(status = 'paid') = (paid_at IS NOT NULL)", name=op.f("ck_invoices_paid_dated")
        ),
        sa.CheckConstraint(
            "card_charge IN ('started', 'paid', 'failed')", name=op.f("ck_invoices_card_charge")
        ),
        sa.CheckConstraint("plan IN ('promote', 'grow')", name=op.f("ck_invoices_plan")),
        sa.CheckConstraint("status IN ('open', 'paid', 'void')", name=op.f("ck_invoices_status")),
        sa.CheckConstraint("period_start <= period_end", name=op.f("ck_invoices_period")),
        sa.CheckConstraint("service_cents > 0 AND ad_cents >= 0", name=op.f("ck_invoices_money")),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], name=op.f("fk_invoices_business_id_businesses")
        ),
        sa.ForeignKeyConstraint(
            ["subscription_id"],
            ["subscriptions.id"],
            name=op.f("fk_invoices_subscription_id_subscriptions"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_invoices")),
        sa.UniqueConstraint("number", name=op.f("uq_invoices_number")),
    )
    op.create_index(op.f("ix_invoices_business_id"), "invoices", ["business_id"], unique=False)
    op.create_index(
        op.f("ix_invoices_subscription_id"), "invoices", ["subscription_id"], unique=False
    )
    op.create_index(
        "uq_invoices_one_open",
        "invoices",
        ["subscription_id"],
        unique=True,
        postgresql_where=sa.text("status = 'open'"),
    )
    op.create_table(
        "ad_money",
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column(
            "at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("amount_cents", sa.Integer(), nullable=False),
        sa.Column("invoice_id", sa.Uuid(), nullable=True),
        sa.Column("note", sa.String(length=300), server_default="", nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "invoice_id IS NOT NULL OR note <> ''", name=op.f("ck_ad_money_explained")
        ),
        sa.CheckConstraint("amount_cents <> 0", name=op.f("ck_ad_money_not_zero")),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], name=op.f("fk_ad_money_business_id_businesses")
        ),
        sa.ForeignKeyConstraint(
            ["invoice_id"], ["invoices.id"], name=op.f("fk_ad_money_invoice_id_invoices")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ad_money")),
        sa.UniqueConstraint("invoice_id", name=op.f("uq_ad_money_invoice_id")),
    )
    op.create_index(op.f("ix_ad_money_business_id"), "ad_money", ["business_id"], unique=False)
    op.create_table(
        "payments",
        sa.Column("invoice_id", sa.Uuid(), nullable=False),
        sa.Column("method", sa.String(length=16), nullable=False),
        sa.Column("reference", sa.String(length=100), nullable=False),
        sa.Column("amount_cents", sa.Integer(), nullable=False),
        sa.Column("fee_cents", sa.Integer(), server_default="0", nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("problem", sa.String(length=16), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolution", sa.String(length=300), server_default="", nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint("method IN ('payfast', 'eft')", name=op.f("ck_payments_method")),
        sa.CheckConstraint(
            "problem IN ('wrong_amount', 'already_paid', 'invoice_void')",
            name=op.f("ck_payments_problem"),
        ),
        sa.CheckConstraint("amount_cents > 0 AND fee_cents >= 0", name=op.f("ck_payments_money")),
        sa.CheckConstraint(
            "resolved_at IS NULL OR problem IS NOT NULL", name=op.f("ck_payments_resolved_problem")
        ),
        sa.ForeignKeyConstraint(
            ["invoice_id"], ["invoices.id"], name=op.f("fk_payments_invoice_id_invoices")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_payments")),
    )
    op.create_index(op.f("ix_payments_invoice_id"), "payments", ["invoice_id"], unique=False)
    op.create_index(
        "uq_payments_payfast_reference",
        "payments",
        ["reference"],
        unique=True,
        postgresql_where=sa.text("method = 'payfast'"),
    )
    op.add_column("campaigns", sa.Column("stopped_on", sa.Date(), nullable=True))
    # Nothing can be changed after a stop, so this is the day it happened.
    op.execute(
        "UPDATE campaigns SET stopped_on = (updated_at AT TIME ZONE 'Africa/Johannesburg')::date "
        "WHERE status = 'stopped'"
    )
    op.create_check_constraint(
        op.f("ck_campaigns_stop_dated"),
        "campaigns",
        "(status = 'stopped') = (stopped_on IS NOT NULL)",
    )
    op.add_column("jobs", sa.Column("invoice_id", sa.Uuid(), nullable=True))
    op.create_index(op.f("ix_jobs_invoice_id"), "jobs", ["invoice_id"], unique=False)
    op.create_foreign_key(
        op.f("fk_jobs_invoice_id_invoices"),
        "jobs",
        "invoices",
        ["invoice_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.drop_constraint(op.f("ck_jobs_one_subject"), "jobs", type_="check")
    op.create_check_constraint(
        op.f("ck_jobs_one_subject"),
        "jobs",
        "num_nonnulls(booking_id, lead_id, campaign_id, report_id, invoice_id) = 1",
    )


def downgrade() -> None:
    op.execute("DELETE FROM jobs WHERE invoice_id IS NOT NULL")
    op.drop_constraint(op.f("ck_jobs_one_subject"), "jobs", type_="check")
    op.drop_constraint(op.f("fk_jobs_invoice_id_invoices"), "jobs", type_="foreignkey")
    op.drop_index(op.f("ix_jobs_invoice_id"), table_name="jobs")
    op.drop_column("jobs", "invoice_id")
    op.create_check_constraint(
        op.f("ck_jobs_one_subject"),
        "jobs",
        "num_nonnulls(booking_id, lead_id, campaign_id, report_id) = 1",
    )
    op.drop_constraint(op.f("ck_campaigns_stop_dated"), "campaigns", type_="check")
    op.drop_column("campaigns", "stopped_on")
    op.drop_index(
        "uq_payments_payfast_reference",
        table_name="payments",
        postgresql_where=sa.text("method = 'payfast'"),
    )
    op.drop_index(op.f("ix_payments_invoice_id"), table_name="payments")
    op.drop_table("payments")
    op.drop_index(op.f("ix_ad_money_business_id"), table_name="ad_money")
    op.drop_table("ad_money")
    op.drop_index(
        "uq_invoices_one_open", table_name="invoices", postgresql_where=sa.text("status = 'open'")
    )
    op.drop_index(op.f("ix_invoices_subscription_id"), table_name="invoices")
    op.drop_index(op.f("ix_invoices_business_id"), table_name="invoices")
    op.drop_table("invoices")
    op.drop_index(
        "uq_subscriptions_one_per_business",
        table_name="subscriptions",
        postgresql_where=sa.text("status <> 'ended'"),
    )
    op.drop_index("ix_subscriptions_business_id", table_name="subscriptions")
    op.drop_table("subscriptions")
