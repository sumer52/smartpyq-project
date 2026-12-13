"""Durable video-to-Q&A study jobs.

One row is one uploaded video or audio file. The worker fills the transcript,
the structured questions and answers, and a PDF. A restart requeues interrupted
jobs, so a finished upload is not lost.
"""

from sqlalchemy import Boolean, Column, DateTime, Integer, JSON, String, Text
from sqlalchemy.sql import func

from app.core.database import Base

JOB_QUEUED = "queued"
JOB_PROCESSING = "processing"
JOB_EXTRACTING = "extracting"
JOB_QUESTIONS = "generating_questions"
JOB_ANSWERS = "generating_answers"
JOB_VALIDATING = "validating"
JOB_PREPARING = "preparing_pdf"
JOB_COMPLETED = "completed"
JOB_FAILED = "failed"

ACTIVE_STATUSES = (
    JOB_QUEUED,
    JOB_PROCESSING,
    JOB_EXTRACTING,
    JOB_QUESTIONS,
    JOB_ANSWERS,
    JOB_VALIDATING,
    JOB_PREPARING,
)

STATUS_STEPS = [
    (JOB_PROCESSING, "Video processing", 8),
    (JOB_EXTRACTING, "Extracting educational content", 25),
    (JOB_QUESTIONS, "Generating questions", 45),
    (JOB_ANSWERS, "Generating answers", 65),
    (JOB_VALIDATING, "Validating content", 85),
    (JOB_PREPARING, "Preparing PDF", 92),
    (JOB_COMPLETED, "Ready for download", 100),
]


class VideoStudyJob(Base):
    __tablename__ = "video_study_jobs"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(String(36), nullable=False, unique=True, index=True)

    status = Column(String(30), nullable=False, default=JOB_QUEUED, index=True)
    progress = Column(Integer, nullable=False, default=0)
    message = Column(String(255), nullable=True)
    error = Column(Text, nullable=True)

    title = Column(String(200), nullable=False)
    subject = Column(String(120), nullable=True)
    topic = Column(String(160), nullable=True)
    language = Column(String(40), nullable=False, default="English")
    requested_questions = Column(Integer, nullable=False, default=8)

    original_filename = Column(String(255), nullable=True)
    file_key = Column(String(500), nullable=True)
    mime_type = Column(String(120), nullable=True)
    file_size = Column(Integer, nullable=True)
    content_hash = Column(String(64), nullable=True, index=True)

    transcript = Column(Text, nullable=True)
    transcript_words = Column(Integer, nullable=True)
    source_summary = Column(Text, nullable=True)

    questions = Column(JSON, nullable=False, default=list)
    warnings = Column(JSON, nullable=False, default=list)
    partial = Column(Boolean, nullable=False, default=False)

    pdf_key = Column(String(500), nullable=True)
    pdf_provider = Column(String(20), nullable=True)
    pdf_file_name = Column(String(255), nullable=True)

    attempts = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
