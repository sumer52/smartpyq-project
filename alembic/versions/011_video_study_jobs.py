"""Video study jobs

Revision ID: 011
Revises: 010
Create Date: 2026-12-13
"""

from alembic import op
import sqlalchemy as sa

revision = "011"
down_revision = "010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "video_study_jobs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("job_id", sa.String(length=36), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="queued"),
        sa.Column("progress", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("message", sa.String(length=255), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("subject", sa.String(length=120), nullable=True),
        sa.Column("topic", sa.String(length=160), nullable=True),
        sa.Column("language", sa.String(length=40), nullable=False, server_default="English"),
        sa.Column("requested_questions", sa.Integer(), nullable=False, server_default="8"),
        sa.Column("original_filename", sa.String(length=255), nullable=True),
        sa.Column("file_key", sa.String(length=500), nullable=True),
        sa.Column("mime_type", sa.String(length=120), nullable=True),
        sa.Column("file_size", sa.Integer(), nullable=True),
        sa.Column("content_hash", sa.String(length=64), nullable=True),
        sa.Column("transcript", sa.Text(), nullable=True),
        sa.Column("transcript_words", sa.Integer(), nullable=True),
        sa.Column("source_summary", sa.Text(), nullable=True),
        sa.Column("questions", sa.JSON(), nullable=False),
        sa.Column("warnings", sa.JSON(), nullable=False),
        sa.Column("partial", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("pdf_key", sa.String(length=500), nullable=True),
        sa.Column("pdf_provider", sa.String(length=20), nullable=True),
        sa.Column("pdf_file_name", sa.String(length=255), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("job_id", name="uq_video_study_jobs_job_id"),
    )
    op.create_index("ix_video_study_jobs_id", "video_study_jobs", ["id"])
    op.create_index("ix_video_study_jobs_job_id", "video_study_jobs", ["job_id"])
    op.create_index("ix_video_study_jobs_status", "video_study_jobs", ["status"])
    op.create_index("ix_video_study_jobs_content_hash", "video_study_jobs", ["content_hash"])


def downgrade() -> None:
    op.drop_index("ix_video_study_jobs_content_hash", table_name="video_study_jobs")
    op.drop_index("ix_video_study_jobs_status", table_name="video_study_jobs")
    op.drop_index("ix_video_study_jobs_job_id", table_name="video_study_jobs")
    op.drop_index("ix_video_study_jobs_id", table_name="video_study_jobs")
    op.drop_table("video_study_jobs")
