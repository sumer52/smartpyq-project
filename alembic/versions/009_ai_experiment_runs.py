"""AI experiment runs (benchmark metadata only)

Revision ID: 009
Revises: 008
Create Date: 2026-12-09
"""

from alembic import op
import sqlalchemy as sa

revision = "009"
down_revision = "008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ai_experiment_runs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("run_id", sa.String(length=80), nullable=False),
        sa.Column("task", sa.String(length=50), nullable=False),
        sa.Column("dataset_version", sa.String(length=80), nullable=True),
        sa.Column("model_id", sa.String(length=120), nullable=True),
        sa.Column("params", sa.JSON(), nullable=True),
        sa.Column("metrics", sa.JSON(), nullable=True),
        sa.Column("report_path", sa.String(length=500), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="completed"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("run_id", name="uq_ai_experiment_runs_run_id"),
    )
    op.create_index("ix_ai_experiment_runs_id", "ai_experiment_runs", ["id"])
    op.create_index("ix_ai_experiment_runs_run_id", "ai_experiment_runs", ["run_id"])
    op.create_index("ix_ai_experiment_runs_task", "ai_experiment_runs", ["task"])


def downgrade() -> None:
    op.drop_index("ix_ai_experiment_runs_task", table_name="ai_experiment_runs")
    op.drop_index("ix_ai_experiment_runs_run_id", table_name="ai_experiment_runs")
    op.drop_index("ix_ai_experiment_runs_id", table_name="ai_experiment_runs")
    op.drop_table("ai_experiment_runs")
