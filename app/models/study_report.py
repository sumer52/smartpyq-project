"""Durable study report jobs.

Each row is one report request. The row is the source of truth: a worker picks
``queued`` rows, marks them ``running`` and stores the finished PDF in
Supabase Storage (or local storage in development). A restart never loses a
request: ``running`` rows go back to ``queued`` on the next boot.
"""

from sqlalchemy import Column, DateTime, Integer, JSON, String, Text
from sqlalchemy.sql import func

from app.core.database import Base


JOB_QUEUED = "queued"
JOB_RUNNING = "running"
JOB_COMPLETED = "completed"
JOB_FAILED = "failed"

JOB_STATUSES = (JOB_QUEUED, JOB_RUNNING, JOB_COMPLETED, JOB_FAILED)


class StudyReportJob(Base):
    """One saved study report request and its result."""

    __tablename__ = "study_report_jobs"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(String(36), nullable=False, unique=True, index=True)

    status = Column(String(20), nullable=False, default=JOB_QUEUED, index=True)
    progress = Column(Integer, nullable=False, default=0)
    message = Column(String(255), nullable=True)
    error = Column(Text, nullable=True)

    title = Column(String(200), nullable=False)
    context = Column(JSON, nullable=False, default=dict)
    questions = Column(JSON, nullable=False, default=list)
    notes = Column(JSON, nullable=False, default=list)

    file_key = Column(String(500), nullable=True)
    file_name = Column(String(255), nullable=True)
    storage_provider = Column(String(20), nullable=True)
    attempts = Column(Integer, nullable=False, default=0)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
