"""Durable study report jobs

Revision ID: 010
Revises: 009
Create Date: 2026-12-11
"""

from alembic import op
import sqlalchemy as sa

revision = "010"
down_revision = "009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "study_report_jobs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("job_id", sa.String(length=36), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="queued"),
        sa.Column("progress", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("message", sa.String(length=255), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("context", sa.JSON(), nullable=False),
        sa.Column("questions", sa.JSON(), nullable=False),
        sa.Column("notes", sa.JSON(), nullable=False),
        sa.Column("file_key", sa.String(length=500), nullable=True),
        sa.Column("file_name", sa.String(length=255), nullable=True),
        sa.Column("storage_provider", sa.String(length=20), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("job_id", name="uq_study_report_jobs_job_id"),
    )
    op.create_index("ix_study_report_jobs_id", "study_report_jobs", ["id"])
    op.create_index("ix_study_report_jobs_job_id", "study_report_jobs", ["job_id"])
    op.create_index("ix_study_report_jobs_status", "study_report_jobs", ["status"])


def downgrade() -> None:
    op.drop_index("ix_study_report_jobs_status", table_name="study_report_jobs")
    op.drop_index("ix_study_report_jobs_job_id", table_name="study_report_jobs")
    op.drop_index("ix_study_report_jobs_id", table_name="study_report_jobs")
    op.drop_table("study_report_jobs")
