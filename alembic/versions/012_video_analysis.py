"""YouTube video analysis tables

Revision ID: 012
Revises: 011
Create Date: 2026-12-19
"""

from alembic import op
import sqlalchemy as sa

revision = "012"
down_revision = "011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "video_analyses",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("analysis_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("youtube_video_id", sa.String(length=20), nullable=False),
        sa.Column("original_url", sa.String(length=500), nullable=False),
        sa.Column("normalized_url", sa.String(length=500), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=True),
        sa.Column("channel_name", sa.String(length=200), nullable=True),
        sa.Column("thumbnail_url", sa.String(length=500), nullable=True),
        sa.Column("duration_seconds", sa.Integer(), nullable=True),
        sa.Column("language", sa.String(length=40), nullable=True),
        sa.Column("metadata_source", sa.String(length=30), nullable=True),
        sa.Column("output_language", sa.String(length=40), nullable=False, server_default="English"),
        sa.Column("subject", sa.String(length=120), nullable=True),
        sa.Column("topic", sa.String(length=160), nullable=True),
        sa.Column("course", sa.String(length=120), nullable=True),
        sa.Column("stream", sa.String(length=120), nullable=True),
        sa.Column("semester", sa.String(length=40), nullable=True),
        sa.Column("requested_questions", sa.Integer(), nullable=False, server_default="10"),
        sa.Column("answer_depth", sa.String(length=40), nullable=False, server_default="standard"),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="pending"),
        sa.Column("progress", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("message", sa.String(length=255), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("transcript_source", sa.String(length=30), nullable=True),
        sa.Column("transcript_format", sa.String(length=20), nullable=True),
        sa.Column("transcript_words", sa.Integer(), nullable=True),
        sa.Column("transcript_segment_count", sa.Integer(), nullable=True),
        sa.Column("transcript_retention", sa.String(length=20), nullable=False, server_default="kept"),
        sa.Column("pdf_key", sa.String(length=500), nullable=True),
        sa.Column("pdf_kind", sa.String(length=30), nullable=True),
        sa.Column("pdf_provider", sa.String(length=20), nullable=True),
        sa.Column("pdf_file_name", sa.String(length=255), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("analysis_id", name="uq_video_analyses_analysis_id"),
    )
    op.create_index("ix_video_analyses_id", "video_analyses", ["id"])
    op.create_index("ix_video_analyses_analysis_id", "video_analyses", ["analysis_id"])
    op.create_index("ix_video_analyses_user_id", "video_analyses", ["user_id"])
    op.create_index("ix_video_analyses_youtube_video_id", "video_analyses", ["youtube_video_id"])
    op.create_index("ix_video_analyses_status", "video_analyses", ["status"])

    op.create_table(
        "video_transcript_segments",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("analysis_id", sa.Integer(), sa.ForeignKey("video_analyses.id", ondelete="CASCADE"), nullable=False),
        sa.Column("segment_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("start_seconds", sa.Float(), nullable=False, server_default="0"),
        sa.Column("duration_seconds", sa.Float(), nullable=False, server_default="0"),
        sa.Column("text", sa.Text(), nullable=False),
    )
    op.create_index("ix_video_transcript_segments_id", "video_transcript_segments", ["id"])
    op.create_index("ix_video_transcript_segments_analysis_id", "video_transcript_segments", ["analysis_id"])

    op.create_table(
        "video_generated_content",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("analysis_id", sa.Integer(), sa.ForeignKey("video_analyses.id", ondelete="CASCADE"), nullable=False),
        sa.Column("content_type", sa.String(length=30), nullable=False),
        sa.Column("content_json", sa.JSON(), nullable=False),
        sa.Column("model_version", sa.String(length=80), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_video_generated_content_id", "video_generated_content", ["id"])
    op.create_index("ix_video_generated_content_analysis_id", "video_generated_content", ["analysis_id"])
    op.create_index("ix_video_generated_content_content_type", "video_generated_content", ["content_type"])

    op.create_table(
        "video_chat_messages",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("analysis_id", sa.Integer(), sa.ForeignKey("video_analyses.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("role", sa.String(length=20), nullable=False, server_default="user"),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("source_references", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_video_chat_messages_id", "video_chat_messages", ["id"])
    op.create_index("ix_video_chat_messages_analysis_id", "video_chat_messages", ["analysis_id"])


def downgrade() -> None:
    op.drop_index("ix_video_chat_messages_analysis_id", table_name="video_chat_messages")
    op.drop_index("ix_video_chat_messages_id", table_name="video_chat_messages")
    op.drop_table("video_chat_messages")
    op.drop_index("ix_video_generated_content_content_type", table_name="video_generated_content")
    op.drop_index("ix_video_generated_content_analysis_id", table_name="video_generated_content")
    op.drop_index("ix_video_generated_content_id", table_name="video_generated_content")
    op.drop_table("video_generated_content")
    op.drop_index("ix_video_transcript_segments_analysis_id", table_name="video_transcript_segments")
    op.drop_index("ix_video_transcript_segments_id", table_name="video_transcript_segments")
    op.drop_table("video_transcript_segments")
    op.drop_index("ix_video_analyses_status", table_name="video_analyses")
    op.drop_index("ix_video_analyses_youtube_video_id", table_name="video_analyses")
    op.drop_index("ix_video_analyses_user_id", table_name="video_analyses")
    op.drop_index("ix_video_analyses_analysis_id", table_name="video_analyses")
    op.drop_index("ix_video_analyses_id", table_name="video_analyses")
    op.drop_table("video_analyses")
