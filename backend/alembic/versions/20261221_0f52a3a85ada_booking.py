"""booking

Revision ID: 0f52a3a85ada
Revises: 20b0bcea88f6
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0f52a3a85ada"
down_revision: str | None = "20b0bcea88f6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "time_off",
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint("starts_at < ends_at", name=op.f("ck_time_off_starts_before_ends")),
        sa.ForeignKeyConstraint(
            ["business_id"],
            ["businesses.id"],
            name=op.f("fk_time_off_business_id_businesses"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_time_off")),
    )
    op.create_index(op.f("ix_time_off_business_id"), "time_off", ["business_id"], unique=False)
    op.create_table(
        "bookings",
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("service_id", sa.Uuid(), nullable=True),
        sa.Column("service_name", sa.String(length=80), nullable=False),
        sa.Column("price_type", sa.String(length=8), nullable=False),
        sa.Column("price_cents", sa.Integer(), nullable=True),
        sa.Column("callout_fee_cents", sa.Integer(), nullable=True),
        sa.Column("reference", sa.String(length=8), nullable=False),
        sa.Column("manage_token", sa.String(length=64), nullable=False),
        sa.Column("customer_name", sa.String(length=120), nullable=False),
        sa.Column("customer_phone", sa.String(length=16), nullable=False),
        sa.Column("customer_email", sa.String(length=254), nullable=True),
        sa.Column("suburb", sa.String(length=120), nullable=False),
        sa.Column("details", sa.String(length=1000), server_default="", nullable=False),
        sa.Column("during", postgresql.TSTZRANGE(), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="requested", nullable=False),
        sa.Column("status_note", sa.String(length=500), nullable=True),
        sa.Column("source", sa.String(length=32), server_default="booking_form", nullable=False),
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
        postgresql.ExcludeConstraint(
            (sa.column("business_id"), "="),
            (sa.column("during"), "&&"),
            where=sa.text("status IN ('requested', 'confirmed')"),
            using="gist",
            name="ex_bookings_no_overlap",
        ),
        sa.CheckConstraint(
            "customer_phone ~ '^\\+[1-9][0-9]{6,14}$'", name=op.f("ck_bookings_phone_e164")
        ),
        sa.CheckConstraint(
            "status IN ('requested', 'confirmed', 'completed', 'declined', 'cancelled', 'no_show')",
            name=op.f("ck_bookings_status"),
        ),
        sa.CheckConstraint(
            "NOT isempty(during) AND lower(during) IS NOT NULL AND upper(during) IS NOT NULL",
            name=op.f("ck_bookings_during_bounded"),
        ),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], name=op.f("fk_bookings_business_id_businesses")
        ),
        sa.ForeignKeyConstraint(
            ["service_id"],
            ["services.id"],
            name=op.f("fk_bookings_service_id_services"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_bookings")),
        sa.UniqueConstraint("manage_token", name=op.f("uq_bookings_manage_token")),
        sa.UniqueConstraint("reference", name=op.f("uq_bookings_reference")),
    )
    op.create_index(
        "ix_bookings_business_id_starts",
        "bookings",
        ["business_id", sa.literal_column("lower(during)")],
        unique=False,
    )
    op.create_index(op.f("ix_bookings_service_id"), "bookings", ["service_id"], unique=False)
    op.create_table(
        "jobs",
        sa.Column("kind", sa.String(length=40), nullable=False),
        sa.Column("booking_id", sa.Uuid(), nullable=False),
        sa.Column(
            "run_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("status", sa.String(length=8), server_default="queued", nullable=False),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("last_error", sa.String(length=200), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint("status IN ('queued', 'done', 'failed')", name=op.f("ck_jobs_status")),
        sa.ForeignKeyConstraint(
            ["booking_id"],
            ["bookings.id"],
            name=op.f("fk_jobs_booking_id_bookings"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_jobs")),
    )
    op.create_index(op.f("ix_jobs_booking_id"), "jobs", ["booking_id"], unique=False)
    op.create_index(
        "ix_jobs_due",
        "jobs",
        ["run_at"],
        unique=False,
        postgresql_where=sa.text("status = 'queued'"),
    )
    op.add_column(
        "services", sa.Column("duration_minutes", sa.Integer(), server_default="60", nullable=False)
    )
    # ### end Alembic commands ###
    # Autogenerate does not see check constraints added to an existing table.
    op.create_check_constraint(
        op.f("ck_services_duration_minutes"), "services", "duration_minutes BETWEEN 15 AND 720"
    )


def downgrade() -> None:
    op.drop_column("services", "duration_minutes")
    op.drop_index("ix_jobs_due", table_name="jobs", postgresql_where=sa.text("status = 'queued'"))
    op.drop_index(op.f("ix_jobs_booking_id"), table_name="jobs")
    op.drop_table("jobs")
    op.drop_index(op.f("ix_bookings_service_id"), table_name="bookings")
    op.drop_index("ix_bookings_business_id_starts", table_name="bookings")
    op.drop_table("bookings")
    op.drop_index(op.f("ix_time_off_business_id"), table_name="time_off")
    op.drop_table("time_off")
    # ### end Alembic commands ###
