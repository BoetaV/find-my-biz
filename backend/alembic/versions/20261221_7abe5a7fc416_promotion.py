"""promotion

Revision ID: 7abe5a7fc416
Revises: 14d89e103e24
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "7abe5a7fc416"
down_revision: str | None = "14d89e103e24"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


CAMPAIGN_CHECKS = {
    "money_not_negative": "budget_cents >= 0",
    "posts_are_free": "kind = 'ad' OR budget_cents = 0",
    "approval_dated": "status <> 'approved' OR approved_at IS NOT NULL",
    "kind": "kind IN ('ad', 'post')",
    "theme": "theme IN ('problem', 'finished_job', 'offer', 'team', 'tip')",
    "status": "status IN ('draft', 'sent', 'changes', 'approved', 'stopped')",
}


def upgrade() -> None:
    op.create_table(
        "reports",
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("month", sa.Date(), nullable=False),
        sa.Column("worked", sa.String(length=300), nullable=False),
        sa.Column("next_change", sa.String(length=300), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.CheckConstraint("extract(day FROM month) = 1", name=op.f("ck_reports_first_of_month")),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], name=op.f("fk_reports_business_id_businesses")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reports")),
        sa.UniqueConstraint("business_id", "month", name=op.f("uq_reports_business_id_month")),
    )
    op.create_table(
        "campaign_figures",
        sa.Column("campaign_id", sa.Uuid(), nullable=False),
        sa.Column("month", sa.Date(), nullable=False),
        sa.Column("spend_cents", sa.Integer(), nullable=False),
        sa.Column("reach", sa.Integer(), nullable=True),
        sa.Column("link_clicks", sa.Integer(), nullable=True),
        sa.CheckConstraint(
            "extract(day FROM month) = 1", name=op.f("ck_campaign_figures_first_of_month")
        ),
        sa.CheckConstraint(
            "spend_cents >= 0 AND reach >= 0 AND link_clicks >= 0",
            name=op.f("ck_campaign_figures_not_negative"),
        ),
        sa.ForeignKeyConstraint(
            ["campaign_id"],
            ["campaigns.id"],
            name=op.f("fk_campaign_figures_campaign_id_campaigns"),
        ),
        sa.PrimaryKeyConstraint("campaign_id", "month", name=op.f("pk_campaign_figures")),
    )
    op.add_column(
        "campaigns", sa.Column("kind", sa.String(length=16), server_default="ad", nullable=False)
    )
    op.add_column(
        "campaigns",
        sa.Column("theme", sa.String(length=16), server_default="problem", nullable=False),
    )
    op.add_column(
        "campaigns", sa.Column("message", sa.String(length=600), server_default="", nullable=False)
    )
    op.add_column("campaigns", sa.Column("photo_id", sa.Uuid(), nullable=True))
    op.add_column(
        "campaigns",
        sa.Column("status", sa.String(length=16), server_default="draft", nullable=False),
    )
    op.add_column("campaigns", sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("campaigns", sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "campaigns",
        sa.Column("owner_note", sa.String(length=300), server_default="", nullable=False),
    )
    op.create_index(op.f("ix_campaigns_photo_id"), "campaigns", ["photo_id"], unique=False)
    op.create_foreign_key(
        op.f("fk_campaigns_photo_id_photos"),
        "campaigns",
        "photos",
        ["photo_id"],
        ["id"],
        ondelete="SET NULL",
    )
    # Spend so far moves to the month the ad started in.
    op.execute(
        "INSERT INTO campaign_figures (campaign_id, month, spend_cents) "
        "SELECT id, date_trunc('month', starts_on)::date, spend_cents "
        "FROM campaigns WHERE spend_cents > 0"
    )
    op.drop_constraint(op.f("ck_campaigns_money_not_negative"), "campaigns", type_="check")
    op.drop_column("campaigns", "spend_cents")
    for name, rule in CAMPAIGN_CHECKS.items():
        op.create_check_constraint(op.f(f"ck_campaigns_{name}"), "campaigns", rule)
    op.add_column("jobs", sa.Column("campaign_id", sa.Uuid(), nullable=True))
    op.add_column("jobs", sa.Column("report_id", sa.Uuid(), nullable=True))
    op.create_index(op.f("ix_jobs_campaign_id"), "jobs", ["campaign_id"], unique=False)
    op.create_index(op.f("ix_jobs_report_id"), "jobs", ["report_id"], unique=False)
    op.create_foreign_key(
        op.f("fk_jobs_campaign_id_campaigns"),
        "jobs",
        "campaigns",
        ["campaign_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        op.f("fk_jobs_report_id_reports"),
        "jobs",
        "reports",
        ["report_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.drop_constraint(op.f("ck_jobs_one_subject"), "jobs", type_="check")
    op.create_check_constraint(
        op.f("ck_jobs_one_subject"),
        "jobs",
        "num_nonnulls(booking_id, lead_id, campaign_id, report_id) = 1",
    )


def downgrade() -> None:
    op.execute("DELETE FROM jobs WHERE campaign_id IS NOT NULL OR report_id IS NOT NULL")
    op.drop_constraint(op.f("ck_jobs_one_subject"), "jobs", type_="check")
    op.drop_constraint(op.f("fk_jobs_report_id_reports"), "jobs", type_="foreignkey")
    op.drop_constraint(op.f("fk_jobs_campaign_id_campaigns"), "jobs", type_="foreignkey")
    op.drop_index(op.f("ix_jobs_report_id"), table_name="jobs")
    op.drop_index(op.f("ix_jobs_campaign_id"), table_name="jobs")
    op.drop_column("jobs", "report_id")
    op.drop_column("jobs", "campaign_id")
    op.create_check_constraint(
        op.f("ck_jobs_one_subject"), "jobs", "num_nonnulls(booking_id, lead_id) = 1"
    )
    for name in CAMPAIGN_CHECKS:
        op.drop_constraint(op.f(f"ck_campaigns_{name}"), "campaigns", type_="check")
    op.add_column(
        "campaigns",
        sa.Column(
            "spend_cents",
            sa.INTEGER(),
            server_default=sa.text("0"),
            autoincrement=False,
            nullable=False,
        ),
    )
    op.execute(
        "UPDATE campaigns SET spend_cents = f.total FROM (SELECT campaign_id, "
        "sum(spend_cents) AS total FROM campaign_figures GROUP BY campaign_id) AS f "
        "WHERE f.campaign_id = campaigns.id"
    )
    op.create_check_constraint(
        op.f("ck_campaigns_money_not_negative"),
        "campaigns",
        "budget_cents >= 0 AND spend_cents >= 0",
    )
    op.drop_constraint(op.f("fk_campaigns_photo_id_photos"), "campaigns", type_="foreignkey")
    op.drop_index(op.f("ix_campaigns_photo_id"), table_name="campaigns")
    op.drop_column("campaigns", "owner_note")
    op.drop_column("campaigns", "approved_at")
    op.drop_column("campaigns", "sent_at")
    op.drop_column("campaigns", "status")
    op.drop_column("campaigns", "photo_id")
    op.drop_column("campaigns", "message")
    op.drop_column("campaigns", "theme")
    op.drop_column("campaigns", "kind")
    op.drop_table("campaign_figures")
    op.drop_table("reports")
