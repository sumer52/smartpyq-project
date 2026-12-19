"""YouTube video analysis: jobs, transcript segments, generated content, chat.

The analysis UUID (``analysis_id``) is the access token, like the existing
video study jobs. When a signed-in student creates the analysis, ``user_id``
links it to the account so it appears in their history.
"""

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.sql import func

from app.core.database import Base

STATUS_PENDING = "pending"
STATUS_FETCHING_METADATA = "fetching_metadata"
STATUS_OBTAINING_TRANSCRIPT = "obtaining_transcript"
STATUS_ANALYZING = "analyzing"
STATUS_GENERATING = "generating_study_material"
STATUS_COMPLETED = "completed"
STATUS_FAILED = "failed"
STATUS_NEEDS_TRANSCRIPT = "needs_transcript"

ACTIVE_STATUSES = (
    STATUS_PENDING,
    STATUS_FETCHING_METADATA,
    STATUS_OBTAINING_TRANSCRIPT,
    STATUS_ANALYZING,
    STATUS_GENERATING,
)

STATUS_STEPS = [
    (STATUS_FETCHING_METADATA, "Fetching video details", 10),
    (STATUS_OBTAINING_TRANSCRIPT, "Obtaining transcript", 20),
    (STATUS_ANALYZING, "Analyzing transcript with AI", 45),
    (STATUS_GENERATING, "Generating study material", 75),
    (STATUS_COMPLETED, "Completed", 100),
]

TRANSCRIPT_SOURCES = ("official_api", "user_text", "srt", "vtt")

CONTENT_SUMMARY = "summary"
CONTENT_NOTES = "notes"
CONTENT_TOPICS = "topics"
CONTENT_QUESTIONS = "questions"


class VideoAnalysis(Base):
    __tablename__ = "video_analyses"

    id = Column(Integer, primary_key=True, index=True)
    analysis_id = Column(String(36), nullable=False, unique=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)

    youtube_video_id = Column(String(20), nullable=False, index=True)
    original_url = Column(String(500), nullable=False)
    normalized_url = Column(String(500), nullable=False)

    title = Column(String(300), nullable=True)
    channel_name = Column(String(200), nullable=True)
    thumbnail_url = Column(String(500), nullable=True)
    duration_seconds = Column(Integer, nullable=True)
    language = Column(String(40), nullable=True)
    metadata_source = Column(String(30), nullable=True)

    output_language = Column(String(40), nullable=False, default="English")
    subject = Column(String(120), nullable=True)
    topic = Column(String(160), nullable=True)
    course = Column(String(120), nullable=True)
    stream = Column(String(120), nullable=True)
    semester = Column(String(40), nullable=True)
    requested_questions = Column(Integer, nullable=False, default=10)
    answer_depth = Column(String(40), nullable=False, default="standard")

    status = Column(String(30), nullable=False, default=STATUS_PENDING, index=True)
    progress = Column(Integer, nullable=False, default=0)
    message = Column(String(255), nullable=True)
    error = Column(Text, nullable=True)

    transcript_source = Column(String(30), nullable=True)
    transcript_format = Column(String(20), nullable=True)
    transcript_words = Column(Integer, nullable=True)
    transcript_segment_count = Column(Integer, nullable=True)
    transcript_retention = Column(String(20), nullable=False, default="kept")

    pdf_key = Column(String(500), nullable=True)
    pdf_kind = Column(String(30), nullable=True)
    pdf_provider = Column(String(20), nullable=True)
    pdf_file_name = Column(String(255), nullable=True)

    attempts = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)


class VideoTranscriptSegment(Base):
    __tablename__ = "video_transcript_segments"

    id = Column(Integer, primary_key=True, index=True)
    analysis_id = Column(Integer, ForeignKey("video_analyses.id", ondelete="CASCADE"), nullable=False, index=True)
    segment_index = Column(Integer, nullable=False, default=0)
    start_seconds = Column(Float, nullable=False, default=0.0)
    duration_seconds = Column(Float, nullable=False, default=0.0)
    text = Column(Text, nullable=False)


class VideoGeneratedContent(Base):
    __tablename__ = "video_generated_content"

    id = Column(Integer, primary_key=True, index=True)
    analysis_id = Column(Integer, ForeignKey("video_analyses.id", ondelete="CASCADE"), nullable=False, index=True)
    content_type = Column(String(30), nullable=False, index=True)
    content_json = Column(JSON, nullable=False, default=dict)
    model_version = Column(String(80), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class VideoChatMessage(Base):
    __tablename__ = "video_chat_messages"

    id = Column(Integer, primary_key=True, index=True)
    analysis_id = Column(Integer, ForeignKey("video_analyses.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, nullable=True)
    role = Column(String(20), nullable=False, default="user")
    content = Column(Text, nullable=False)
    source_references = Column(JSON, nullable=False, default=list)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
