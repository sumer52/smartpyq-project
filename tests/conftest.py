"""
Test configuration and shared fixtures for SmartPYQ backend tests.

Uses an in-memory SQLite database for isolated, fast test execution.
"""

import asyncio
import io
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.database import Base, get_db
from app.core.auth import AuthManager
from app.models.user import User, UserRole, UserStatus
from app.models.tenant import Tenant
from app.models.paper import Paper, PaperStatus, ExamType, ProcessingStatus
from app.models.question import (
    Question, QuestionGroup, QuestionGroupMember,
    AnalysisResult, AnalysisStatus, SimilarityMethod,
)
from app.models.bookmark import Bookmark
from app.main import app

# Remove TrustedHostMiddleware so test requests with host="testserver" work
from fastapi.middleware.trustedhost import TrustedHostMiddleware
app.middleware_stack = None
app.user_middleware = [
    item for item in app.user_middleware
    if not (hasattr(item, "cls") and item.cls == TrustedHostMiddleware)
]
app.middleware_stack = None


# ---------------------------------------------------------------------------
# Event loop
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


# ---------------------------------------------------------------------------
# Database fixtures (in-memory SQLite)
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture(scope="function")
async def db_engine():
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        echo=False,
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def db_session(db_engine):
    session_factory = async_sessionmaker(
        db_engine, class_=AsyncSession, expire_on_commit=False
    )
    async with session_factory() as session:
        yield session
        await session.rollback()


# ---------------------------------------------------------------------------
# FastAPI test client
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture(scope="function")
async def client(db_engine):
    # Reset the process-global TTL cache so results from a previous test
    # (with a different in-memory DB) cannot leak into one.
    from app.utils.cache import app_cache
    app_cache.clear()
    # Reset rate-limiter counters for the same isolation reason — all tests
    # share one client IP, so login/OTP/chat limits would cascade into 429s
    # once suites share an endpoint (e.g. consolidated login routes).
    from app.core.limiter import limiter
    limiter.reset()
    session_factory = async_sessionmaker(
        db_engine, class_=AsyncSession, expire_on_commit=False
    )

    async def _override_get_db():
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = _override_get_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac

    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Tenant fixture
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def tenant(db_session):
    auth = AuthManager()
    tenant = Tenant(
        name="Test University",
        slug="test-university",
        access_code_hash=auth.hash_password("TESTCODE123"),
        is_active=True,
        allowed_domains=["test.edu"],
    )
    db_session.add(tenant)
    await db_session.commit()
    await db_session.refresh(tenant)
    return tenant


# ---------------------------------------------------------------------------
# User fixtures
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def test_user(db_session, tenant):
    auth = AuthManager()
    user = User(
        email="testuser@test.edu",
        username="testuser",
        full_name="Test User",
        password_hash=auth.hash_password("SecurePass123!"),
        role=UserRole.STUDENT,
        status=UserStatus.ACTIVE,
        tenant_id=tenant.id,
        is_email_verified=True,
        domain_verified=False,
        failed_login_attempts=0,
        preferences={},
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def admin_user(db_session, tenant):
    auth = AuthManager()
    user = User(
        email="admin@test.edu",
        username="admin",
        full_name="Admin User",
        password_hash=auth.hash_password("AdminPass123!"),
        role=UserRole.ADMIN,
        status=UserStatus.ACTIVE,
        tenant_id=tenant.id,
        is_email_verified=True,
        domain_verified=True,
        failed_login_attempts=0,
        preferences={},
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


# ---------------------------------------------------------------------------
# Auth token helper
# ---------------------------------------------------------------------------

def make_token(user) -> str:
    """Generate a valid JWT access token for the given user."""
    auth = AuthManager()
    return auth.create_access_token(
        subject=user.email,
        user_id=user.id,
        role=user.role.value if hasattr(user.role, "value") else user.role,
        tenant_id=user.tenant_id,
    )


def auth_headers(access_token: str) -> dict:
    return {"Authorization": f"Bearer {access_token}"}


@pytest_asyncio.fixture
async def authed_client(client, test_user):
    """Client with a pre-authenticated student user."""
    token = make_token(test_user)
    client.headers.update(auth_headers(token))
    return client


@pytest_asyncio.fixture
async def admin_client(client, admin_user):
    """Client with a pre-authenticated admin user."""
    token = make_token(admin_user)
    client.headers.update(auth_headers(token))
    return client


# ---------------------------------------------------------------------------
# Paper fixture (in DB, no file on disk)
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def sample_paper(db_session, test_user, tenant):
    paper = Paper(
        title="DBMS Final Exam 2024",
        subject="Database Management Systems",
        university="Test University",
        stream="bca",
        specialization="General",
        year=2024,
        semester="6",
        exam_type=ExamType.FINAL,
        status=PaperStatus.APPROVED,
        processing_status=ProcessingStatus.COMPLETED,
        tenant_id=tenant.id,
        uploader_id=test_user.id,
        file_url="/files/papers/1/test.pdf",
        file_name="test.pdf",
        file_size=1024,
        tags=["dbms", "database"],
        view_count=10,
        download_count=5,
    )
    db_session.add(paper)
    await db_session.commit()
    await db_session.refresh(paper)
    return paper


@pytest_asyncio.fixture
async def sample_question(db_session, sample_paper):
    q = Question(
        paper_id=sample_paper.id,
        question_number="Q1",
        question_text="Explain normalization in DBMS.",
        original_question_text="Explain normalization in DBMS.",
        normalized_question_text="explain normalization in dbms",
        section="Part A",
        marks=10,
        question_type="descriptive",
        subject="Database Management Systems",
    )
    db_session.add(q)
    await db_session.commit()
    await db_session.refresh(q)
    return q


@pytest_asyncio.fixture
async def sample_question_group(db_session, sample_question):
    g = QuestionGroup(
        representative_text="Explain normalization in DBMS.",
        normalized_text="explain normalization in dbms",
        subject="Database Management Systems",
        frequency=3,
        similarity_method=SimilarityMethod.EXACT,
        confidence=1.0,
    )
    db_session.add(g)
    await db_session.commit()
    await db_session.refresh(g)

    m = QuestionGroupMember(
        question_id=sample_question.id,
        group_id=g.id,
        similarity_score=1.0,
        is_exact_match=True,
    )
    db_session.add(m)
    await db_session.commit()
    return g


@pytest_asyncio.fixture
async def historical_question_group(db_session, sample_question, sample_question_group):
    g = sample_question_group
    original = await db_session.get(Paper, sample_question.paper_id)
    for year in (2022, 2023):
        other = Paper(title=f"DBMS Final {year}", subject=original.subject,
                      university=original.university, stream=original.stream,
                      specialization=original.specialization, year=year,
                      semester=original.semester, exam_type=ExamType.FINAL,
                      status=PaperStatus.APPROVED, tenant_id=original.tenant_id,
                      uploader_id=original.uploader_id, tags=[])
        db_session.add(other)
        await db_session.flush()
        q = Question(paper_id=other.id, question_number="Q1",
                     question_text=sample_question.question_text,
                     original_question_text=sample_question.original_question_text,
                     normalized_question_text=sample_question.normalized_question_text,
                     subject=sample_question.subject)
        db_session.add(q)
        await db_session.flush()
        db_session.add(QuestionGroupMember(question_id=q.id, group_id=g.id,
                                           similarity_score=1.0, is_exact_match=True))
    await db_session.commit()
    return g


# ---------------------------------------------------------------------------
# Helper: create a tiny in-memory PDF
# ---------------------------------------------------------------------------

def make_pdf_bytes(title: str = "Test PDF") -> bytes:
    """Return a minimal valid PDF that contains a real text layer.

    Upload endpoints run a readable-text gate (UPLOAD_TEXT_CHECK), so
    the shared fixture must produce text-extractable content - a blank
    page PDF would be rejected as a signature/blank-photo upload.
    """
    stream = b"BT /F1 16 Tf 72 720 Td (Question 1. What is a DBMS?) Tj ET"
    body = b"".join([
        b"%PDF-1.4\n",
        b"1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n",
        b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n",
        b"3 0 obj<</Type/Page/MediaBox[0 0 612 792]/Parent 2 0 R"
        b"/Resources<</Font<</F1 4 0 R>>>>/Contents 5 0 R>>endobj\n",
        b"4 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\n",
        b"5 0 obj<</Length " + str(len(stream)).encode() + b">>stream\n" + stream + b" endstream\nendobj\n",
    ])
    # Correct xref offsets, computed from the assembled body.
    offsets = [body.find(b"%d 0 obj" % i) for i in range(1, 6)]
    xref = b"xref\n0 6\n" + b"".join(b"%010d 00000 n \n" % off for off in offsets)
    trailer = b"trailer<</Size 6/Root 1 0 R>>\nstartxref\n" + str(body.find(b"xref")).encode() + b"\n%%EOF\n"
    return body + xref + trailer
