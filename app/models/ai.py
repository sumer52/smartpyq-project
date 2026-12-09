"""AI experiment record (roadmap phase 13, table ``ai_experiment_runs``).

Only evaluation metadata is stored here: dataset version, model id, parameters,
metrics and the report path.  Reviewed corpus rows stay in the existing
``papers``/``questions`` tables; vector caches stay on disk.
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import Column, DateTime, Integer, JSON, String, Text
from sqlalchemy.sql import func

from app.core.database import Base


class AIExperimentRun(Base):
    __tablename__ = "ai_experiment_runs"

    id = Column(Integer, primary_key=True, index=True)
    run_id = Column(String(80), nullable=False, unique=True, index=True)
    task = Column(String(50), nullable=False, index=True)
    dataset_version = Column(String(80), nullable=True)
    model_id = Column(String(120), nullable=True)
    params = Column(JSON, nullable=False, default=dict)
    metrics = Column(JSON, nullable=False, default=dict)
    report_path = Column(String(500), nullable=True)
    status = Column(String(30), nullable=False, default="completed")
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
