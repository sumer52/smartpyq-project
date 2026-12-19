"""Models package initialization.

Imports all SQLAlchemy models to ensure they are registered
with the metadata for Alembic migrations.
"""

from app.models.tenant import Tenant
from app.models.user import User, UserRole
from app.models.paper import Paper, PaperStatus, ExamType, PaperVersion, ProcessingStatus
from app.models.chat import ChatSession, ChatMessage, MessageRole, SessionStatus
from app.models.feature import Feature
from app.models.audit_log import AuditLog, AuditAction, AuditSeverity

from app.models.question import (
    Question, QuestionGroup, QuestionGroupMember,
    AnalysisResult, AnalysisStatus, SimilarityMethod, PracticeAttempt,
)
from app.models.bookmark import Bookmark
from app.models.intro_analytics import IntroEventAggregate, INTRO_EVENT_TYPES
from app.models.ai import AIExperimentRun
from app.models.study_report import StudyReportJob
from app.models.video_study import VideoStudyJob
from app.models.video_analysis import (
    VideoAnalysis,
    VideoTranscriptSegment,
    VideoGeneratedContent,
    VideoChatMessage,
)

# Export all models for easy importing
__all__ = [
    # Tenant model
    "Tenant",
    
    # User models
    "User",
    "UserRole",
    
    # Paper models
    "Paper",
    "PaperStatus",
    "ExamType",
    "PaperVersion",
    "ProcessingStatus",
    
    # Chat models
    "ChatSession",
    "ChatMessage",
    "MessageRole",
    "SessionStatus",
    
    # Feature models
    "Feature",
    
    # Audit models
    "AuditLog",
    "AuditAction",
    "AuditSeverity",
    
    # Question models
    "Question",
    "QuestionGroup",
    "QuestionGroupMember",
    "AnalysisResult",
    "AnalysisStatus",
    "SimilarityMethod",
    "PracticeAttempt",
    "Bookmark",

    # Intro analytics
    "IntroEventAggregate",
    "INTRO_EVENT_TYPES",
    "AIExperimentRun",

    # Durable study reports
    "StudyReportJob",
    "VideoStudyJob",
    "VideoAnalysis",
    "VideoTranscriptSegment",
    "VideoGeneratedContent",
    "VideoChatMessage",
]