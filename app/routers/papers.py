import os
import asyncio
import logging as _plog
import tempfile
import logging
"""Papers API Routes

Handles paper management, upload, search, and download operations.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Request,
    status,
    UploadFile,
    File,
    Form,
    Query
)
from pydantic import BaseModel, Field

from ..core.dependencies import (
    get_current_active_user,
    get_current_user_optional,
    get_current_tenant,
    require_roles,
    get_client_ip
)
from ..core.exceptions import (
    ValidationError,
    StorageUnavailableError,
    PermissionError,
    NotFoundError,
    ConflictError,
    UNAUTHORIZED,
    FORBIDDEN,
    NOT_FOUND,
    PROTECTED,
    PROTECTED_WITH_NOT_FOUND,
)
from ..utils.metadata_normalizer import normalize_stream, normalize_semester
from ..utils.multi_page import PageSetError, collect_pages
from ..utils.upload_text_check import check_upload_readable
from app.core.config import settings
from ..models.user import User
from ..models.tenant import Tenant
from ..models.paper import PaperStatus, ExamType
from sqlalchemy.ext.asyncio import AsyncSession
from ..core.database import get_db
from ..services.paper_service import PaperService
from ..services.paper_provenance import (
    DEMO_NOTICE,
    demo_sql_condition,
    is_demo_catalog_paper,
    is_demo_paper,
    real_first_order,
)
from ..services.paper_extraction import extract_text_in_background
from ..services.approved_index import index_approved_paper
from app.utils.cache import app_cache
from ..services.document_analyzer import (
    analyze_document,
    validate_file,
    SUPPORTED_EXTENSIONS
)
from ..schemas.paper import PaperCreateRequest, PaperSearchRequest

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/papers", tags=["papers"])

# ---------------------------------------------------------------------------
# Community upload rate limiting (per client IP, sliding 1-hour window).
# In-memory by design: shields the queue from casual spam without external
# infrastructure. Restarting the process resets it — acceptable here.
# ---------------------------------------------------------------------------
_UPLOAD_WINDOW_SECONDS = 3600
_UPLOAD_RATE_LIMIT = int(os.environ.get("ANON_UPLOAD_RATE_LIMIT", "10"))
_ANALYZE_RATE_LIMIT = int(os.environ.get("ANALYZE_RATE_LIMIT", "20"))
_upload_rate_store: dict = {}
_analyze_rate_store: dict = {}


async def _resolve_upload_pages(
    request: Request,
    file: Optional[UploadFile],
):
    """Resolve one file, or up to five page images, into a single (name, bytes).

    Extra pages arrive as repeated ``files`` parts in the same multipart body.
    They are read from the parsed form rather than declared as
    ``List[UploadFile]``: this FastAPI version 422s that declaration when only
    one page is sent, and a single extra page is the common case.
    Several images of the same paper are merged into one PDF in the order they
    were picked; a lone file is returned untouched. Raises 400 with a readable
    message for anything the uploader can fix.
    """
    try:
        form = await request.form()
    except Exception:  # noqa: BLE001 - not multipart: report like a missing file
        form = None
    extra_pages = form.getlist("files") if form is not None else []
    try:
        return await collect_pages(file, extra_pages)
    except PageSetError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc


def _check_rate(store: dict, limit: int, client_ip: str, detail: str) -> None:
    """Raise 429 when this IP exceeded its sliding 1-hour budget."""
    import time as _time

    now = _time.time()
    hits = [t for t in store.get(client_ip, []) if now - t < _UPLOAD_WINDOW_SECONDS]
    if len(hits) >= limit:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=detail)
    hits.append(now)
    store[client_ip] = hits


async def _resolve_system_uploader(db: AsyncSession) -> User:
    """Pick the account that owns community uploads from signed-out visitors.

    Preference: the seeded demo account, then any admin, then any user.
    An empty users table is a deployment problem — surface it clearly.
    """
    from sqlalchemy import select as _select
    from app.models.user import User as UserModel, UserRole

    demo = (await db.execute(
        _select(UserModel).filter(UserModel.email == "demo@smartpyq.com")
    )).scalars().first()
    if demo:
        return demo
    admin = (await db.execute(
        _select(UserModel).filter(UserModel.role.in_([UserRole.ADMIN, UserRole.TENANT_ADMIN, UserRole.SUPER_ADMIN])).limit(1)
    )).scalars().first()
    if admin:
        return admin
    any_user = (await db.execute(_select(UserModel).limit(1))).scalars().first()
    if any_user:
        return any_user
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Uploads are temporarily unavailable. Please try again later.",
    )


def _is_admin_user(user: Optional[User]) -> bool:
    _raw_role = getattr(user, "role", "")
    _role_str = str(getattr(_raw_role, "value", _raw_role) or "").lower()
    return _role_str in ["admin", "tenant_admin", "super_admin"]

# Request/Response Models
class PaperResponse(BaseModel):
    """Paper response model"""
    id: int
    title: str
    subject: str
    university: str = ""
    stream: str = ""
    specialization: str = ""
    year: int
    semester: str = ""
    exam_type: str = ""
    tags: List[str] = []
    status: str = "approved"
    uploader_name: str = ""
    created_at: datetime = None
    download_count: int = 0
    file_size: Optional[int] = None
    is_demo: bool = False
    description: Optional[str] = ""
    demo_notice: Optional[str] = None

class PaperListResponse(BaseModel):
    """Paginated paper list response"""
    papers: List[PaperResponse]
    total: int
    page: int
    per_page: int
    total_pages: int

class PaperUploadResponse(BaseModel):
    """Paper upload response"""
    id: int
    title: str
    status: str
    message: str
    processing_job_id: Optional[str] = None

class PaperSearchResponse(BaseModel):
    """Paper search response"""
    papers: List[PaperResponse]
    total: int
    query: str
    filters: dict
    took_ms: int

class DownloadUrlResponse(BaseModel):
    """Download URL response"""
    download_url: str
    expires_at: datetime
    file_name: str
    file_size: int

class PaperStatsResponse(BaseModel):
    """Paper statistics response"""
    total_papers: int
    approved_papers: int
    # Demo papers are approved for browsing but never counted as real:
    # approved_papers is the real count, demo_papers the separate demo count.
    approved_real_papers: int = 0
    demo_papers: int = 0
    pending_papers: int
    rejected_papers: int
    total_downloads: int
    popular_subjects: List[dict]
    recent_uploads: int

class DetectedMetadataResponse(BaseModel):
    """Metadata detected from a document."""
    title: str = ""
    stream: str = ""
    specialization: str = ""
    semester: str = ""
    subject: str = ""
    year: int = 0
    university: str = ""
    exam_type: str = ""
    max_marks: Optional[int] = None
    duration_minutes: Optional[int] = None
    confidence: float = 0.0

class DetectedQuestionResponse(BaseModel):
    """A question detected from the paper."""
    question_number: str = ""
    question_text: str = ""
    section: str = ""
    marks: Optional[int] = None
    question_type: str = "descriptive"
    # Structure the wizard shows and later stages persist: sub-question
    # parentage, internal OR groups and the LaTeX found in the question.
    parent_number: str = ""
    sub_label: str = ""
    choice_group: str = ""
    option_label: str = ""
    latex: List[str] = []

class AnalyzeResponse(BaseModel):
    """Response from document analysis endpoint."""
    success: bool
    error: Optional[str] = None
    file_type: str = ""
    page_count: int = 0
    metadata: DetectedMetadataResponse = Field(default_factory=DetectedMetadataResponse)
    questions: List[DetectedQuestionResponse] = []
    sections: List[str] = []
    confidence: float = 0.0
    # Rotation applied, page quality and pipeline notes for image uploads.
    image_metrics: Optional[Dict[str, Any]] = None

# Initialize service
paper_service = PaperService()

# Catalog placeholder for papers that are missing a level (e.g. no
# specialization recorded). It travels through URLs as a real filter value so
# those papers stay reachable instead of becoming a dead end in the tree.
UNSPECIFIED_LEVEL = "Unspecified"


def _level_condition(column, value: str):
    """Filter a browse level, treating the placeholder as "missing"."""
    from sqlalchemy import or_

    if (value or "").strip().lower() == UNSPECIFIED_LEVEL.lower():
        return or_(column.is_(None), column == "")
    return column.ilike(f"%{value}%")

@router.get("/", response_model=PaperListResponse)
async def get_papers(
    request: Request,
    page: int = Query(1, ge=1, description="Page number"),
    per_page: int = Query(20, ge=1, le=100, description="Items per page"),
    subject: Optional[str] = Query(None, description="Filter by subject"),
    university: Optional[str] = Query(None, description="Filter by university"),
    stream: Optional[str] = Query(None, description="Filter by stream"),
    specialization: Optional[str] = Query(None, description="Filter by specialization"),
    year: Optional[int] = Query(None, ge=2000, le=2030, description="Filter by year"),
    semester: Optional[str] = Query(None, description="Filter by semester"),
    q: Optional[str] = Query(None, max_length=200, description="Free-text search over title/subject/university/stream/specialization"),
    paper_status: Optional[PaperStatus] = Query(PaperStatus.APPROVED, description="Filter by status"),
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """Get paginated list of papers with filters (public browsing).

    ``q`` makes this endpoint the single search entry point: it matches the
    paper's own metadata, so a visitor can go straight from a search box to a
    paper instead of navigating a stream tree first.
    """
    allowed_params = {"page", "per_page", "subject", "university", "stream",
                      "specialization", "year", "semester", "q", "paper_status"}
    unknown = set(request.query_params) - allowed_params
    if unknown:
        raise HTTPException(status_code=422, detail=f"Unknown query parameter(s): {', '.join(sorted(unknown))}")
    try:
        from sqlalchemy import select, func
        from app.models.paper import Paper as PaperModel

        # SECURITY: only published (APPROVED) content is public. Browsing any
        # other status (drafts/pending/rejected/archived) requires an admin.
        # NOTE: role may arrive as a UserRole enum — use .value, since
        # str(enum) on Python 3.11+ yields "UserRole.ADMIN", not "admin".
        _raw_role = getattr(current_user, "role", "")
        requester_role = str(getattr(_raw_role, "value", _raw_role) or "").lower()
        is_admin = requester_role in ("admin", "tenant_admin", "super_admin")
        if paper_status != PaperStatus.APPROVED and not is_admin:
            raise HTTPException(status_code=403, detail="Only approved papers are public; other statuses require an admin account.")
        conditions = [PaperModel.status == paper_status]
        if subject:
            conditions.append(PaperModel.subject.ilike(f'%{subject}%'))
        if university:
            conditions.append(PaperModel.university.ilike(f'%{university}%'))
        if stream:
            conditions.append(_level_condition(PaperModel.stream, stream))
        if specialization:
            conditions.append(_level_condition(PaperModel.specialization, specialization))
        if year:
            conditions.append(PaperModel.year == year)
        if semester:
            conditions.append(_level_condition(PaperModel.semester, semester))
        if q and q.strip():
            from sqlalchemy import or_
            terms = [t for t in q.strip().split() if t]
            # A bare 4-digit year inside the query ("DBMS 2023") is a year
            # filter, not a title substring — students type it that way.
            text_terms = []
            for term in terms:
                if term.isdigit() and 2000 <= int(term) <= 2030:
                    conditions.append(PaperModel.year == int(term))
                else:
                    text_terms.append(term)
            from sqlalchemy import exists as _exists
            from app.models.question import Question as _Question
            for term in text_terms:
                like = f'%{term}%'
                conditions.append(or_(
                    PaperModel.title.ilike(like),
                    PaperModel.subject.ilike(like),
                    PaperModel.university.ilike(like),
                    PaperModel.stream.ilike(like),
                    PaperModel.specialization.ilike(like),
                    PaperModel.semester.ilike(like),
                    PaperModel.extracted_text.ilike(like),
                    _exists().where(
                        _Question.paper_id == PaperModel.id,
                        or_(
                            _Question.normalized_question_text.ilike(like),
                            _Question.question_text.ilike(like),
                            _Question.topic.ilike(like),
                            _Question.subject.ilike(like),
                        ),
                    ),
                ))

        count_q = select(func.count(PaperModel.id)).where(*conditions)
        total = (await db.execute(count_q)).scalar() or 0
        
        offset = (page - 1) * per_page
        # Real papers always rank before demo papers, however new the demo is.
        query = select(PaperModel).where(*conditions).order_by(
            real_first_order(PaperModel), PaperModel.created_at.desc(), PaperModel.id.desc()
        ).offset(offset).limit(per_page)
        result = await db.execute(query)
        papers = result.scalars().all()
        
        paper_list = []
        for p in papers:
            paper_list.append(PaperResponse(
                id=p.id,
                title=p.title,
                subject=p.subject,
                university=p.university or "",
                stream=p.stream or "",
                specialization=p.specialization or "",
                year=p.year,
                semester=p.semester or "",
                exam_type=p.exam_type.value if p.exam_type else "final",
                tags=p.tags or [],
                status=p.status.value if p.status else "approved",
                uploader_name="Student",
                created_at=p.created_at,
                download_count=p.download_count or 0,
                file_size=p.file_size,
                is_demo=is_demo_paper(p),
                description=p.description or "",
                demo_notice=DEMO_NOTICE if is_demo_paper(p) else None,
            ))
        
        return PaperListResponse(
            papers=paper_list,
            total=total,
            page=page,
            per_page=per_page,
            total_pages=(total + per_page - 1) // per_page
        )
    except HTTPException:
        raise
    except Exception:
        _plog.getLogger(__name__).exception("Failed to retrieve papers")
        raise HTTPException(status_code=500, detail="Failed to retrieve papers.")

@router.get("/years")
async def get_available_years(
    subject: Optional[str] = Query(None, description="Filter by subject"),
    stream: Optional[str] = Query(None, description="Filter by stream"),
    semester: Optional[str] = Query(None, description="Filter by semester"),
    db: AsyncSession = Depends(get_db)
):
    """Get available exam years from uploaded papers (public).

    With filters, returns per-year approved-paper counts so the PYQ Hub can
    show how many papers exist per year for the selected subject.
    """
    try:
        from sqlalchemy import select, func, distinct
        from app.models.paper import Paper as PaperModel

        conditions = [PaperModel.status == PaperStatus.APPROVED]
        if subject:
            conditions.append(PaperModel.subject.ilike(f"%{subject}%"))
        if stream:
            conditions.append(_level_condition(PaperModel.stream, stream))
        if semester:
            conditions.append(_level_condition(PaperModel.semester, semester))

        # Per-year counts (used by the PYQ Hub year cards).
        from sqlalchemy import case as _case

        demo_case = _case((demo_sql_condition(PaperModel), 1), else_=0)
        counts_result = await db.execute(
            select(
                PaperModel.year,
                func.count(PaperModel.id),
                func.coalesce(func.sum(demo_case), 0),
            )
            .where(*conditions)
            .group_by(PaperModel.year)
            .order_by(PaperModel.year)
        )
        year_counts = [
            {
                "year": y,
                "paper_count": c,
                "real_paper_count": c - int(demo or 0),
                "demo_paper_count": int(demo or 0),
            }
            for y, c, demo in counts_result.all() if y is not None
        ]
        return {
            "years": [yc["year"] for yc in year_counts],
            "year_counts": year_counts,
        }
    except Exception:
        _plog.getLogger(__name__).exception("Failed to load paper years")
        raise HTTPException(status_code=500, detail="Failed to load paper years.")

@router.get("/catalog")
async def get_paper_catalog(db: AsyncSession = Depends(get_db)):
    """Browse tree built from the papers actually in the database.

    The PYQ Hub used to read a hardcoded catalog file, so any paper whose
    stream/specialization/semester/subject was not in that file could not be
    reached at all. This endpoint derives the tree from approved papers, which
    makes every published paper reachable by construction.

    Values are the stored ones (the navigation passes them straight back as
    filters). Papers missing a level are grouped under an empty name, which
    the UI labels "Unspecified" rather than hiding them.
    """
    try:
        from sqlalchemy import select, func
        from app.models.paper import Paper as PaperModel

        from sqlalchemy import case as _case

        demo_case = _case((demo_sql_condition(PaperModel), 1), else_=0)
        rows = await db.execute(
            select(
                PaperModel.stream,
                PaperModel.specialization,
                PaperModel.semester,
                PaperModel.subject,
                func.count(PaperModel.id),
                func.coalesce(func.sum(demo_case), 0),
            )
            .where(PaperModel.status == PaperStatus.APPROVED)
            .group_by(
                PaperModel.stream,
                PaperModel.specialization,
                PaperModel.semester,
                PaperModel.subject,
            )
        )

        streams: dict = {}
        total = 0
        total_demo = 0
        for stream, spec, sem, subject, count, demo_count in rows.all():
            demo_count = int(demo_count or 0)
            real_count = count - demo_count
            # Missing levels get the placeholder name so they stay selectable
            # (the filters above map it back to NULL/empty).
            stream_name = (stream or "").strip() or UNSPECIFIED_LEVEL
            spec_name = (spec or "").strip() or UNSPECIFIED_LEVEL
            sem_name = (sem or "").strip() or UNSPECIFIED_LEVEL
            subject_name = (subject or "").strip() or UNSPECIFIED_LEVEL
            total += count
            total_demo += demo_count

            # paper_count stays the browsable total (demo slots are
            # browsable); real/demo splits ride along so no surface ever
            # counts demo papers as approved real papers.
            s = streams.setdefault(stream_name, {"name": stream_name, "paper_count": 0, "real_paper_count": 0, "demo_paper_count": 0, "specializations": {}})
            s["paper_count"] += count; s["real_paper_count"] += real_count; s["demo_paper_count"] += demo_count
            sp = s["specializations"].setdefault(spec_name, {"name": spec_name, "paper_count": 0, "real_paper_count": 0, "demo_paper_count": 0, "semesters": {}})
            sp["paper_count"] += count; sp["real_paper_count"] += real_count; sp["demo_paper_count"] += demo_count
            se = sp["semesters"].setdefault(sem_name, {"name": sem_name, "paper_count": 0, "real_paper_count": 0, "demo_paper_count": 0, "subjects": []})
            se["paper_count"] += count; se["real_paper_count"] += real_count; se["demo_paper_count"] += demo_count
            existing = next((x for x in se["subjects"] if x["name"] == subject_name), None)
            if existing:
                existing["paper_count"] += count
                existing["real_paper_count"] += real_count
                existing["demo_paper_count"] += demo_count
            else:
                se["subjects"].append({"name": subject_name, "paper_count": count, "real_paper_count": real_count, "demo_paper_count": demo_count})

        def _sem_key(name: str):
            # sem1..sem6 first, in numeric order, then anything custom.
            digits = "".join(ch for ch in name if ch.isdigit())
            return (0, int(digits), name) if digits else (1, 0, name.lower())

        catalog = []
        for stream_name in sorted(streams, key=lambda n: (n == "", n.lower())):
            stream_entry = streams[stream_name]
            specializations = []
            for spec_name in sorted(stream_entry["specializations"], key=lambda n: (n == "", n.lower())):
                spec_entry = stream_entry["specializations"][spec_name]
                semesters = []
                for sem_name in sorted(spec_entry["semesters"], key=lambda n: _sem_key(n)):
                    sem_entry = spec_entry["semesters"][sem_name]
                    sem_entry["subjects"].sort(key=lambda x: (x["name"] == "", x["name"].lower()))
                    semesters.append({**sem_entry, "name": sem_name})
                specializations.append({**spec_entry, "semesters": semesters})
            catalog.append({**stream_entry, "specializations": specializations})

        return {"streams": catalog, "paper_count": total, "real_paper_count": total - total_demo, "demo_paper_count": total_demo}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to build the paper catalog: {type(e).__name__}",
        )

@router.post("/analyze", response_model=AnalyzeResponse)
async def analyze_paper(
    request: Request,
    file: Optional[UploadFile] = File(None, description="PDF or image file to analyze"),
    client_ip: str = Depends(get_client_ip),
):
    """Analyze an uploaded document before submission.

    Public: no account required — community uploaders get the same
    AI-assisted flow as admins. Rate-limited per IP (extraction and
    OCR are expensive); authenticated callers share the same budget.
    """
    _check_rate(_analyze_rate_store, _ANALYZE_RATE_LIMIT, client_ip,
                "Too many analysis requests from this network in the last hour. Please try again later.")
    try:
        # Read the page set (a PDF, or several images merged in order)
        filename, file_content = await _resolve_upload_pages(request, file)

        # Validate the file
        validation = validate_file(file_content, filename)
        if not validation['valid']:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=validation['error']
            )

        # Save to temp file for processing
        ext = os.path.splitext(filename or '')[1].lower()
        with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
            tmp.write(file_content)
            tmp_path = tmp.name

        try:
            # Run document analysis (CPU-bound; keep the event loop free)
            analysis = await asyncio.to_thread(analyze_document, tmp_path, filename)

            return AnalyzeResponse(
                success=analysis.success,
                error=analysis.error,
                file_type=analysis.file_type,
                page_count=analysis.page_count,
                metadata=DetectedMetadataResponse(**analysis.metadata.to_dict()),
                questions=[DetectedQuestionResponse(**q.to_dict()) for q in analysis.questions],
                sections=analysis.sections,
                confidence=analysis.confidence,
                image_metrics=analysis.image_metrics,
            )
        finally:
            # Clean up temp file
            try:
                os.unlink(tmp_path)
            except OSError:
                pass

    except HTTPException:
        raise
    except Exception as e:
        _plog.getLogger(__name__).error(f"Analysis error: {type(e).__name__}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to analyze document."
        )

@router.post("/upload-student", status_code=status.HTTP_201_CREATED)
async def upload_student_paper(
    request: Request,
    background_tasks: BackgroundTasks,
    file: Optional[UploadFile] = File(None, description="PDF or image file"),
    title: str = Form(..., min_length=3, max_length=200),
    subject: str = Form(..., min_length=2, max_length=100),
    stream: str = Form(..., min_length=1, max_length=100),
    specialization: str = Form("", max_length=100),
    semester: str = Form(..., min_length=1, max_length=50),
    exam: str = Form(..., min_length=1, max_length=100),
    year: int = Form(..., ge=2000, le=2030),
    university: str = Form("", max_length=100),
    description: str = Form("", max_length=1000),
    tags: str = Form("", max_length=500),
    anon_token: str = Form("", max_length=128),
    consent: bool = Form(False),
    current_user: Optional[User] = Depends(get_current_user_optional),
    client_ip: str = Depends(get_client_ip),
    db: AsyncSession = Depends(get_db)
):
    """Community upload of a PYQ paper — no account required.

    Signed-out visitors can contribute; every submission is stored with
    status PENDING and is NOT visible to anyone except its uploader and
    admins until an admin approves it. Visibility is enforced at the
    database layer (public queries filter APPROVED only), not in the
    frontend.

    Admins uploading here bypass the queue: their paper is APPROVED
    immediately.

    Anonymous uploads receive a random ``anon_token`` (also stored on the
    paper row) so the uploader can list their own submissions via
    ``GET /papers/mine?anon_token=...`` without an account.
    """
    try:
        # The uploader must confirm they have the right to share the paper.
        # Admins publishing their own uploads are exempt (accountable account,
        # instant approval); everyone else must send consent=true.
        if not _is_admin_user(current_user) and not consent:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Please confirm you have the right to share this paper.",
            )

        # Per-IP budget for signed-out visitors (authenticated admins/students
        # are exempt — they are already accountable accounts).
        if current_user is None:
            _check_rate(_upload_rate_store, _UPLOAD_RATE_LIMIT, client_ip,
                        "Too many papers uploaded from this network in the last hour. Please try again later.")

        # One file, or up to five page photos merged into one PDF.
        filename, file_content = await _resolve_upload_pages(request, file)
        filename_lower = filename.lower() if filename else ""
        allowed_extensions = {'.pdf', '.jpg', '.jpeg', '.png', '.webp'}
        file_ext = os.path.splitext(filename_lower)[1]
        if file_ext not in allowed_extensions:
            supported = ', '.join(sorted(allowed_extensions))
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported file type. Supported formats: {supported}"
            )

        if len(file_content) == 0:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The file is empty. Please upload a valid file.")
        if len(file_content) > 50 * 1024 * 1024:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="File size exceeds 50MB limit. Please upload a smaller file.")

        # Uploader: the signed-in account when present, otherwise the system
        # account that owns community uploads. No stream restriction — there
        # is no enrolled account to check for anonymous contributors.
        if current_user is not None:
            uploader = current_user
        else:
            uploader = await _resolve_system_uploader(db)

        # Admins publish directly; everyone else enters the verification queue.
        admin_upload = _is_admin_user(current_user)
        initial_status = PaperStatus.APPROVED if admin_upload else PaperStatus.PENDING

        # Anonymous tracking token (stored on the paper + returned to uploader).
        # The client may pass back a token from an earlier upload so all of its
        # signed-out submissions stay grouped under one "My Papers" list; an
        # unknown/empty token gets a fresh one. Possessing a previously issued
        # token is the capability — 32-byte urlsafe tokens are not guessable.
        import secrets as _secrets
        # Capture the submitted form value BEFORE the local is reused as the
        # stored token; previously this read the just-cleared variable, so a
        # browser's token was never honoured and every upload started a new
        # "My Papers" group.
        provided_token = (anon_token or "").strip()
        anon_token = None
        if current_user is None:
            provided = provided_token
            # A client-generated token is accepted even before its first paper
            # exists. That keeps the uploader identity stable across a retry
            # after a timeout, so the checksum-based duplicate check can
            # recognise the first (possibly committed) attempt instead of
            # creating a second row. Only URL-safe tokens of a sane length are
            # accepted; anything else gets a fresh server token.
            valid_format = (
                20 <= len(provided) <= 128
                and all(c.isalnum() or c in "-_" for c in provided)
            )
            anon_token = provided if valid_format else _secrets.token_urlsafe(32)

        tenant_id = (current_user.tenant_id if current_user else None) or uploader.tenant_id or 1
        # Canonical metadata: the hub browses by display names ("B.Sc", "sem2"),
        # so catalog keys ("bsc") or alt spellings must never reach the DB.
        paper_data = PaperCreateRequest(
            title=title,
            subject=subject,
            university=university if university else "Not Specified",
            stream=normalize_stream(stream),
            specialization=specialization,
            year=year,
            semester=normalize_semester(semester),
            exam_type=ExamType.FINAL,
            tags=[t.strip() for t in tags.split(',') if t.strip()][:10],
            description=description,
            tenant_id=tenant_id
        )

        # Reject files with no readable text (signature photos, blank pages,
        # scans of empty sheets) before they enter the verification queue.
        if settings.UPLOAD_TEXT_CHECK:
            import tempfile as _tempfile
            _fd, _tmp = _tempfile.mkstemp(suffix=file_ext or ".tmp")
            try:
                with os.fdopen(_fd, "wb") as _f:
                    _f.write(file_content)
                _reason = await asyncio.to_thread(check_upload_readable, _tmp)
            finally:
                try:
                    os.remove(_tmp)
                except OSError:
                    pass
            if _reason:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=_reason,
                )

        svc = PaperService(db=db)
        result = await svc.upload_paper(
            file_data=file_content,
            filename=filename,
            paper_data=paper_data,
            uploader=uploader,
            ip_address=client_ip,
            initial_status=initial_status,
        )

        # The paper is stored and the row is ready; parse/OCR it afterwards so
        # the upload response is not held open by analysis.
        background_tasks.add_task(
            extract_text_in_background, result["id"], file_content, filename
        )

        # Record the anonymous tracking token on the paper row.
        if anon_token:
            from sqlalchemy import update as _update
            from app.models.paper import Paper as PaperModel
            await db.execute(
                _update(PaperModel).where(PaperModel.id == result["id"]).values(anon_token=anon_token)
            )
            await db.commit()

        # Best-effort duplicate flagging for the review screen.
        from sqlalchemy import select as _select
        from app.models.paper import Paper as PaperModel
        # Sample papers fill most subject+year slots; only REAL papers count
        # as possible duplicates, or every upload would be flagged.
        dup_conditions = [PaperModel.subject == subject, PaperModel.year == year, PaperModel.status == PaperStatus.APPROVED, PaperModel.id != result["id"], ~demo_sql_condition(PaperModel)]
        dup_rows = (await db.execute(_select(PaperModel).filter(*dup_conditions).limit(5))).scalars().all()
        duplicates = [{"paper_id": p.id, "title": p.title, "match_type": "metadata"} for p in dup_rows]

        final_status = "approved" if admin_upload else "pending"
        message = (
            "Paper uploaded and published."
            if admin_upload else
            "Paper uploaded successfully. Your PYQ paper has been submitted for verification. It will be visible to other students only after an admin verifies and approves it."
        )
        # Server-side submission facts for the receipt: the client must not
        # invent a submission date, and a deduped retry is not a new paper.
        _row = (await db.execute(
            _select(PaperModel.id, PaperModel.created_at).where(PaperModel.id == result["id"])
        )).first()
        resp = {
            "id": result["id"],
            "title": result["title"],
            "status": final_status,
            "message": message,
            "possible_duplicates": duplicates,
            "duplicate": bool(result.get("duplicate")),
            "submitted_at": _row[1].isoformat() if _row and _row[1] else None,
        }
        if anon_token:
            resp["anon_token"] = anon_token
        return resp

    except HTTPException:
        raise
    except StorageUnavailableError as e:
        # 503 so the client can offer a retry instead of a generic failure.
        raise HTTPException(status_code=e.status_code, detail=e.message)
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except ConflictError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except Exception as e:
        _plog.getLogger(__name__).error(f"Student upload error: {type(e).__name__}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Upload failed. Please try again.")

@router.get("/mine", responses=UNAUTHORIZED)
async def list_my_submissions(
    anon_token: Optional[str] = Query(None, max_length=128, description="Tracking token from an anonymous upload"),
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """The caller's own paper submissions with verification status.

    Identified either by the Authorization header (signed-in users) or by
    the ``anon_token`` returned when the paper was uploaded anonymously.
    Includes rejection reason (moderation_notes) so students can see why a
    paper was rejected. Only the uploader sees these rows.
    """
    from sqlalchemy import select as _select, desc as _desc, or_ as _or
    from app.models.paper import Paper as PaperModel

    if current_user is None and not anon_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sign in, or pass the anon_token you received when uploading.",
        )

    ownership = []
    if current_user is not None:
        ownership.append(PaperModel.uploader_id == current_user.id)
    if anon_token:
        ownership.append(PaperModel.anon_token == anon_token)

    rows = (await db.execute(
        _select(PaperModel)
        .filter(_or(*ownership))
        .order_by(_desc(PaperModel.created_at))
        .limit(100)
    )).scalars().all()

    return {
        "papers": [
            {
                "id": p.id,
                "title": p.title,
                "subject": p.subject,
                "stream": p.stream,
                "semester": p.semester,
                "year": p.year,
                "status": p.status.value if hasattr(p.status, "value") else str(p.status),
                "file_name": p.file_name,
                "rejection_reason": p.moderation_notes if (p.status == PaperStatus.REJECTED) else None,
                "submitted_at": p.created_at.isoformat() if p.created_at else None,
            }
            for p in rows
        ]
    }

@router.get("/pending-review", responses=PROTECTED)
async def list_pending_review(
    current_user: User = Depends(require_roles(["admin", "tenant_admin"])),
    db: AsyncSession = Depends(get_db)
):
    """Admin queue of student-submitted papers awaiting verification.

    Each row carries possible-duplicate evidence (checksum or same
    subject+year among approved papers) so the reviewer can decide.
    """
    from sqlalchemy import select as _select, asc as _asc
    from app.models.paper import Paper as PaperModel
    from app.models.user import User as UserModel

    rows = (await db.execute(
        _select(PaperModel)
        .filter(PaperModel.status == PaperStatus.PENDING)
        .order_by(_asc(PaperModel.created_at))
        .limit(100)
    )).scalars().all()
    if not rows:
        return {"papers": []}

    uploader_ids = {p.uploader_id for p in rows}
    users = (await db.execute(_select(UserModel).filter(UserModel.id.in_(uploader_ids)))).scalars().all()
    users_by_id = {u.id: u for u in users}

    out = []
    for p in rows:
        duplicates = []
        if p.checksum:
            same_file = (await db.execute(
                _select(PaperModel).filter(
                    PaperModel.checksum == p.checksum,
                    PaperModel.status == PaperStatus.APPROVED,
                ).limit(3)
            )).scalars().all()
            duplicates += [{"paper_id": d.id, "title": d.title, "match_type": "exact_file"} for d in same_file]
        same_meta = (await db.execute(
            _select(PaperModel).filter(
                PaperModel.subject == p.subject,
                PaperModel.year == p.year,
                PaperModel.status == PaperStatus.APPROVED,
            ).limit(3)
        )).scalars().all()
        seen = {d["paper_id"] for d in duplicates}
        duplicates += [{"paper_id": d.id, "title": d.title, "match_type": "metadata"} for d in same_meta if d.id not in seen]

        up = users_by_id.get(p.uploader_id)
        out.append({
            "id": p.id,
            "title": p.title,
            "subject": p.subject,
            "stream": p.stream,
            "specialization": p.specialization,
            "semester": p.semester,
            "year": p.year,
            "description": p.description,
            "file_name": p.file_name,
            "file_type": p.file_type,
            "uploaded_by": {"id": up.id, "name": up.full_name or up.username or up.email} if up else None,
            "submitted_at": p.created_at.isoformat() if p.created_at else None,
            "possible_duplicates": duplicates,
        })
    return {"papers": out}

@router.get("/{paper_id}/detail", responses=NOT_FOUND)
async def get_paper_detail(
    paper_id: int,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """Everything the public paper page (`/paper/:id`) renders, in one call.

    Returns the paper, its extracted questions, and related papers from the
    same subject. Individual papers are linkable, indexable pages, so this
    endpoint keeps that page to a single round trip.

    Non-approved papers 404 for everyone except admins: an unpublished or
    rejected upload must not be reachable by guessing an id.
    """
    from sqlalchemy import select, and_, or_, func
    from app.models.paper import Paper as PaperModel
    from app.models.question import Question

    paper = (await db.execute(
        select(PaperModel).where(PaperModel.id == paper_id)
    )).scalar_one_or_none()

    if not paper:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Paper not found")
    if paper.status != PaperStatus.APPROVED and not _is_admin_user(current_user):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Paper not found")

    # ---- extracted questions --------------------------------------------
    question_rows = (await db.execute(
        select(Question)
        .where(Question.paper_id == paper_id)
        .order_by(Question.id.asc())
        .limit(200)
    )).scalars().all()

    questions = [
        {
            "id": q.id,
            "question_number": q.question_number,
            "text": (q.question_text or q.original_question_text or "").strip(),
            "section": q.section,
            "marks": q.marks,
            "question_type": q.question_type,
            "topic": q.topic,
            "has_answer": bool(q.answer_type),
        }
        for q in question_rows
        if (q.question_text or q.original_question_text)
    ]

    # ---- related papers ---------------------------------------------------
    # Same subject first (other years), then anything else from the same
    # stream/semester. Metadata-only ordering: no per-row scoring needed.
    def _related_row(p: "PaperModel") -> dict:
        return {
            "id": p.id,
            "title": p.title,
            "subject": p.subject,
            "stream": p.stream,
            "semester": p.semester,
            "year": p.year,
            "exam_type": p.exam_type.value if p.exam_type else None,
            "file_size": p.file_size,
            "is_demo": is_demo_paper(p),
        }

    same_subject = (await db.execute(
        select(PaperModel)
        .where(
            PaperModel.status == PaperStatus.APPROVED,
            PaperModel.id != paper_id,
            func.lower(PaperModel.subject) == (paper.subject or "").lower(),
        )
        .order_by(real_first_order(PaperModel), PaperModel.year.desc(), PaperModel.id.desc())
        .limit(6)
    )).scalars().all()

    related = [_related_row(p) for p in same_subject]
    if len(related) < 4:
        filler_conditions = [
            PaperModel.status == PaperStatus.APPROVED,
            PaperModel.id != paper_id,
        ]
        peers = []
        if paper.stream:
            peers.append(PaperModel.stream == paper.stream)
        if paper.semester:
            peers.append(PaperModel.semester == paper.semester)
        if peers:
            filler_conditions.append(or_(*peers))
        seen = {row["id"] for row in related}
        filler_rows = (await db.execute(
            select(PaperModel)
            .where(and_(*filler_conditions))
            .order_by(real_first_order(PaperModel), PaperModel.year.desc(), PaperModel.id.desc())
            .limit(12)
        )).scalars().all()
        for p in filler_rows:
            if p.id in seen:
                continue
            related.append(_related_row(p))
            if len(related) >= 6:
                break

    return {
        "paper": {
            "id": paper.id,
            "title": paper.title,
            "description": paper.description,
            "subject": paper.subject,
            "university": paper.university or "",
            "stream": paper.stream or "",
            "specialization": paper.specialization or "",
            "semester": paper.semester or "",
            "year": paper.year,
            "exam_type": paper.exam_type.value if paper.exam_type else "",
            "tags": paper.tags or [],
            "is_demo": is_demo_paper(paper),
            "demo_notice": DEMO_NOTICE if is_demo_paper(paper) else None,
            "file_name": paper.file_name,
            "file_size": paper.file_size,
            "page_count": paper.page_count,
            "download_count": paper.download_count or 0,
            "question_count": len(questions),
            "created_at": paper.created_at.isoformat() if paper.created_at else None,
            "approved_at": paper.approved_at.isoformat() if paper.approved_at else None,
        },
        "questions": questions,
        "related_papers": related,
    }


@router.get("/{paper_id}", response_model=PaperResponse, responses=NOT_FOUND)
async def get_paper(
    paper_id: int,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """Get paper by ID
    
    Returns detailed paper information if user has access.
    """
    try:
        paper_svc = PaperService(db=db)
        paper = await paper_svc.get_paper(
            paper_id=paper_id,
            user=current_user
        )
        
        if not paper:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Paper not found"
            )
            
        return paper
        
    except NotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Paper not found"
        )
    except PermissionError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )
    except Exception as e:
        import traceback
        _plog.getLogger(__name__).error(f"Get paper error: {type(e).__name__}")
        _plog.getLogger(__name__).debug("Traceback omitted")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve paper."
        )

@router.post("/upload", response_model=PaperUploadResponse, status_code=status.HTTP_201_CREATED,
             responses=PROTECTED,
             dependencies=[Depends(require_roles(["admin", "tenant_admin"]))])
async def upload_paper(
    request: Request,
    background_tasks: BackgroundTasks,
    file: Optional[UploadFile] = File(None, description="PDF file to upload"),
    title: str = Form(..., min_length=3, max_length=200),
    subject: str = Form(..., min_length=2, max_length=100),
    university: str = Form("", max_length=100),
    stream: str = Form(..., min_length=1, max_length=100),
    specialization: str = Form("", max_length=100),
    semester: str = Form(..., min_length=1, max_length=50),
    exam: str = Form(..., min_length=1, max_length=100),
    year: int = Form(..., ge=2000, le=2030),
    tags: str = Form("", description="Comma-separated tags"),
    description: str = Form("", max_length=1000),
    publish_now: bool = Form(False, description="Publish immediately instead of saving as DRAFT"),
    current_user: User = Depends(get_current_active_user),
    client_ip: str = Depends(get_client_ip),
    db: AsyncSession = Depends(get_db)
):
    """Upload a new paper
    
    Accepts PDF files and metadata. File is validated and stored.
    Returns paper ID and processing status.
    """
    try:
        # Create paper service with db session
        from app.core.database import get_db as _get_db
        svc = PaperService(db=db)
        # One file, or up to five page photos merged into one PDF.
        filename, file_content = await _resolve_upload_pages(request, file)
        # Validate file type - accept PDF and images
        filename_lower = filename.lower() if filename else ""
        content_type = (file.content_type if file is not None else "") or "application/pdf"
        
        allowed_extensions = {'.pdf', '.jpg', '.jpeg', '.png', '.webp'}
        file_ext = os.path.splitext(filename_lower)[1]
        
        if file_ext not in allowed_extensions:
            supported = ', '.join(sorted(allowed_extensions))
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported file type. Supported formats: {supported}"
            )
            
        # Validate file is not empty
        if len(file_content) == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The file is empty. Please upload a valid file."
            )
        
        # Validate file size (50MB max)
        max_size = 50 * 1024 * 1024  # 50MB
        if len(file_content) > max_size:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File size exceeds 50MB limit. Please upload a smaller file."
            )
            
        # Stream authorization: users can only upload for their enrolled stream
        user_stream = (current_user.course or "").lower()
        paper_stream = stream.lower()
        
        # Map course names to stream IDs
        stream_map = {
            'bsc': 'bsc', 'b.sc': 'bsc', 'b.sc computer science': 'bsc',
            'bcom': 'bcom', 'b.com': 'bcom',
            'bca': 'bca', 'bba': 'bba'
        }
        
        user_stream_id = stream_map.get(user_stream, user_stream)
        paper_stream_id = stream_map.get(paper_stream, paper_stream)
        
        # Allow admins to upload for any stream (role may be an enum — use .value)
        _raw_role = getattr(current_user, 'role', '')
        _role_str = str(getattr(_raw_role, 'value', _raw_role) or '').lower()
        is_admin = _role_str in ['admin', 'tenant_admin', 'super_admin']
        
        if not is_admin and user_stream_id and paper_stream_id and user_stream_id != paper_stream_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"You can only upload papers for your enrolled stream: {current_user.course}"
            )
        
        # Parse tags
        tag_list = [tag.strip() for tag in tags.split(",") if tag.strip()] if tags else []
        
        # Get tenant (use default tenant for now)
        from app.models.tenant import Tenant
        from app.core.database import get_db
        from sqlalchemy import select
        
        # Create paper data object
        from app.models.paper import ExamType
        exam_type_value = ExamType.FINAL  # Default to final exam
        if 'mid' in exam.lower():
            exam_type_value = ExamType.MIDTERM
        elif 'quiz' in exam.lower():
            exam_type_value = ExamType.QUIZ
        
        # Canonical metadata (see upload-student): store display names.
        paper_data = PaperCreateRequest(
            title=title,
            subject=subject,
            university=university if university else "Not Specified",
            stream=normalize_stream(stream),
            specialization=specialization,
            year=year,
            semester=normalize_semester(semester),
            exam_type=exam_type_value,
            tags=tag_list,
            tenant_id=current_user.tenant_id or 1
        )
        
        # Same readable-text gate as community uploads: an admin pasting a
        # signature photo by mistake gets an immediate, clear error.
        if settings.UPLOAD_TEXT_CHECK:
            import tempfile as _tempfile
            _fd, _tmp = _tempfile.mkstemp(suffix=file_ext or ".tmp")
            try:
                with os.fdopen(_fd, "wb") as _f:
                    _f.write(file_content)
                _reason = await asyncio.to_thread(check_upload_readable, _tmp)
            finally:
                try:
                    os.remove(_tmp)
                except OSError:
                    pass
            if _reason:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=_reason,
                )

        result = await svc.upload_paper(
            file_data=file_content,
            filename=filename,
            paper_data=paper_data,
            uploader=current_user,
            ip_address=client_ip
        )

        # Parse/OCR after the response: the paper is stored, and analysis must
        # not hold the upload request open past the client's deadline.
        background_tasks.add_task(
            extract_text_in_background, result["id"], file_content, filename
        )

        # Publish immediately when the admin requested it (upload -> publish
        # in one step). Otherwise the paper stays DRAFT until explicit Publish.
        if publish_now:
            try:
                await svc.publish_paper(paper_id=result['id'], publisher=current_user, ip_address=client_ip)
                await db.commit()
                result['status'] = 'approved'
            except Exception:
                # Never fail the upload because the publish step hiccuped;
                # the paper remains a DRAFT the admin can publish later.
                pass

        return PaperUploadResponse(**result)
        
    except HTTPException:
        raise
    except StorageUnavailableError as e:
        raise HTTPException(status_code=e.status_code, detail=e.message)
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except ConflictError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e)
        )
    except Exception as e:
        _plog.getLogger(__name__).error(f"Upload error: {type(e).__name__}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Upload failed: {type(e).__name__}"
        )

@router.get("/{paper_id}/download", responses=NOT_FOUND)
async def download_paper(
    paper_id: int,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """Download paper file directly (PDF or image).
    
    PUBLIC for approved papers (no login required); admins may download
    any paper regardless of status. Logged-in students keep the
    stream-based check for non-approved papers.
    """
    from starlette.responses import FileResponse
    from app.core.config import settings
    from sqlalchemy import select
    from app.models.paper import Paper as PaperModel, PaperVersion, PaperStatus
    
    from app.utils.supabase_client import is_supabase_storage_enabled, get_supabase_admin
    
    storage_base = settings.LOCAL_STORAGE_PATH or "./uploads"
    
    # Fetch paper FIRST - needed for authorization and storage path
    query = select(PaperModel).where(PaperModel.id == paper_id)
    result = await db.execute(query)
    paper = result.scalar_one_or_none()
    
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")
    
    # Authorization: approved papers are public; other statuses need auth.
    user = current_user
    user_role = getattr(user, 'role', None)
    user_role = user_role.value if hasattr(user_role, 'value') else user_role
    is_admin = bool(user) and str(user_role or '').lower() in ['admin', 'tenant_admin', 'super_admin']
    
    paper_status = paper.status.value if hasattr(paper.status, 'value') else paper.status
    is_public_paper = str(paper_status or '').lower() == 'approved'
    
    if not is_public_paper and not user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    if user and not is_admin:
        # Non-approved papers (DRAFT/PENDING/REJECTED) are only for admins and
        # the uploader — community submissions must never leak to other
        # students, even same-stream ones. Stream checks stay in place for
        # legacy DRAFT papers the uploader may want to fetch.
        if not is_public_paper and paper.uploader_id != user.id:
            raise HTTPException(status_code=403, detail="You do not have access to this paper.")

        user_stream = (user.course or "").lower()
        paper_stream = (paper.stream or "").lower()
        
        # Map course names to stream IDs
        stream_map = {
            'bsc': 'bsc', 'b.sc': 'bsc', 'b.sc computer science': 'bsc',
            'bcom': 'bcom', 'b.com': 'bcom',
            'bca': 'bca', 'bba': 'bba'
        }
        
        user_stream_id = stream_map.get(user_stream, user_stream)
        paper_stream_id = stream_map.get(paper_stream, paper_stream)
        
        # Stream check applies only to non-approved papers; approved content
        # is public by design (students see everything published).
        if not is_public_paper and user_stream_id and paper_stream_id and user_stream_id != paper_stream_id:
            raise HTTPException(
                status_code=403,
                detail="You do not have access to papers from this stream."
            )
    
    # Demo-catalog papers have no stored file: generate the clearly
    # labelled sample-format PDF on the fly (no thousands of stored PDFs).
    if is_demo_catalog_paper(paper):
        from starlette.responses import Response as _Response
        from sqlalchemy import text as _sa_text

        from app.services.demo_catalog import DemoSlot, build_demo_pdf_bytes

        slot = DemoSlot(
            stream=paper.stream or "",
            specialization=paper.specialization or "",
            semester=paper.semester or "",
            subject=paper.subject or "",
            year=paper.year or 0,
        )
        try:
            await db.execute(
                _sa_text('UPDATE papers SET download_count = download_count + 1 WHERE id = :pid'),
                {'pid': paper_id},
            )
            await db.commit()
        except Exception:
            pass
        return _Response(
            content=build_demo_pdf_bytes(slot),
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="{slot.file_name}"',
                "X-SmartPYQ-Sample-Paper": "not-a-real-paper",
            },
        )

    # After authorization, try Supabase signed URL
    if is_supabase_storage_enabled() and paper.file_url:
        admin = get_supabase_admin()
        if admin:
            storage_path = None
            if '/question-papers/' in (paper.file_url or ''):
                storage_path = paper.file_url.split('/question-papers/', 1)[-1]
            elif paper.file_url and not paper.file_url.startswith('http') and '/' in paper.file_url:
                # file_url is a storage path like 'user_id/hash.ext'
                storage_path = paper.file_url
            elif paper.file_url and 'supabase' in paper.file_url:
                version_q = select(PaperVersion).where(PaperVersion.paper_id == paper_id)
                ver_result = await db.execute(version_q)
                ver = ver_result.scalars().first()
                if ver and ver.s3_key:
                    storage_path = ver.s3_key
            
            if storage_path:
                try:
                    signed = admin.storage.from_(settings.SUPABASE_STORAGE_BUCKET).create_signed_url(
                        storage_path, expires_in=3600
                    )
                    if signed and signed.get('signedURL'):
                        from starlette.responses import RedirectResponse
                        from sqlalchemy import text as _sa_text
                        await db.execute(_sa_text('UPDATE papers SET download_count = download_count + 1 WHERE id = :pid'), {'pid': paper_id})
                        await db.commit()
                        return RedirectResponse(url=signed['signedURL'], status_code=307)
                except Exception as e:
                    # Log type only — never the exception detail (it can embed
                    # bucket names or signed-URL fragments).
                    logger.warning(f"Supabase signed URL generation failed ({type(e).__name__}), falling back to local")
    
    # Locate file using PaperVersion storage_key (DB-driven, not filesystem scan)
    # Cache resolved path to avoid repeated filesystem scans
    path_cache_key = f"paper_path:{paper_id}"
    cached_path = app_cache.get(path_cache_key)
    if cached_path and os.path.isfile(cached_path):
        file_path = cached_path
    else:
        file_path = None

    version_query = select(PaperVersion).where(
        PaperVersion.paper_id == paper_id
    ).order_by(PaperVersion.version_number.desc())
    version_result = await db.execute(version_query)
    version = version_result.scalars().first()
    
    if file_path is None:
        if version and version.s3_key:
            # Resolve storage_key to absolute path
            # storage_key format: "papers/{paper_id}/{hash}.ext"
            candidate = os.path.join(storage_base, version.s3_key)
            if os.path.isfile(candidate):
                file_path = candidate
    
    # Fallback: check file_url stored on paper record
    if not file_path and paper.file_url:
        # file_url format: "http://localhost:8000/files/papers/{id}/{hash}.ext"
        # Extract the path portion after /files/
        url_path = paper.file_url
        for prefix in [settings.LOCAL_STORAGE_URL + "/", settings.LOCAL_STORAGE_URL]:
            if url_path.startswith(prefix):
                url_path = url_path[len(prefix):]
                break
        candidate = os.path.join(storage_base, url_path)
        if os.path.isfile(candidate):
            file_path = candidate
    
    # Fallback: scan uploads/papers/{paper_id}/ (legacy files)
    if not file_path:
        allowed_exts = {".pdf", ".jpg", ".jpeg", ".png", ".webp"}
        upload_dir = os.path.join(storage_base, "papers", str(paper_id))
        if os.path.exists(upload_dir):
            for f in sorted(os.listdir(upload_dir)):
                ext = os.path.splitext(f)[1].lower()
                if ext in allowed_exts:
                    file_path = os.path.join(upload_dir, f)
                    break
    
    # Cache resolved path to avoid repeated filesystem scans
    if file_path:
        app_cache.set(path_cache_key, file_path, ttl=300)

    if not file_path:
        raise HTTPException(status_code=404, detail="File not found")
    
    # Determine MIME type
    ext = os.path.splitext(file_path)[1].lower()
    mime_map = {
        ".pdf": "application/pdf",
        ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
    }
    mime_type = mime_map.get(ext, "application/octet-stream")
    
    # Increment download count atomically (no race condition)
    try:
        from sqlalchemy import text
        await db.execute(
            text('UPDATE papers SET download_count = download_count + 1 WHERE id = :pid'),
            {'pid': paper_id}
        )
        await db.commit()
    except Exception:
        pass  # Don't fail download if counter update fails
    
    return FileResponse(
        file_path,
        media_type=mime_type,
        filename=f"paper_{paper_id}{ext}"
    )

# Admin endpoints
@router.post("/{paper_id}/publish", responses=PROTECTED_WITH_NOT_FOUND)
async def publish_paper_endpoint(
    paper_id: int,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_roles(["admin", "tenant_admin"])),
    client_ip: str = Depends(get_client_ip),
    db: AsyncSession = Depends(get_db)
):
    """Publish a paper (admin only): DRAFT/PENDING/REJECTED/ARCHIVED -> APPROVED.

    Published papers appear in the public PYQ Hub and search.
    """
    try:
        paper_svc = PaperService(db=db)
        await paper_svc.publish_paper(
            paper_id=paper_id,
            publisher=current_user,
            ip_address=client_ip
        )
        await db.commit()
        background_tasks.add_task(index_approved_paper, paper_id)
        return {"message": "Paper published successfully"}
    except NotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Paper not found")
    except PermissionError:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to publish paper")

@router.post("/{paper_id}/unpublish", responses=PROTECTED_WITH_NOT_FOUND)
async def unpublish_paper_endpoint(
    paper_id: int,
    current_user: User = Depends(require_roles(["admin", "tenant_admin"])),
    client_ip: str = Depends(get_client_ip),
    db: AsyncSession = Depends(get_db)
):
    """Unpublish a paper (admin only): APPROVED -> ARCHIVED.

    The paper is hidden from the public PYQ Hub/search but NOT deleted —
    the admin can review and re-publish it later.
    """
    try:
        paper_svc = PaperService(db=db)
        await paper_svc.unpublish_paper(
            paper_id=paper_id,
            publisher=current_user,
            ip_address=client_ip
        )
        return {"message": "Paper unpublished successfully"}
    except NotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Paper not found")
    except PermissionError:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to unpublish paper")

@router.post("/{paper_id}/approve", responses=PROTECTED_WITH_NOT_FOUND)
async def approve_paper(
    paper_id: int,
    background_tasks: BackgroundTasks,
    note: str = Form("", max_length=500),
    current_user: User = Depends(require_roles(["admin", "tenant_admin"])),
    current_tenant: Tenant = Depends(get_current_tenant),
    client_ip: str = Depends(get_client_ip),
    db: AsyncSession = Depends(get_db)
):
    """Approve pending paper
    
    Admin/tenant_admin only. Changes paper status to approved.
    """
    try:
        paper_svc = PaperService(db=db)
        await paper_svc.approve_paper(
            paper_id=paper_id,
            approver=current_user,
            ip_address=client_ip,
            note=note or None,
        )
        
        await db.commit()
        background_tasks.add_task(index_approved_paper, paper_id)
        return {"message": "Paper approved successfully"}
        
    except NotFoundError:
        # Good
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Paper not found"
        )
    except PermissionError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to approve paper"
        )

@router.post("/{paper_id}/reject", responses=PROTECTED_WITH_NOT_FOUND)
async def reject_paper(
    paper_id: int,
    reason: str = Form(..., min_length=10, max_length=500),
    current_user: User = Depends(require_roles(["admin", "tenant_admin"])),
    current_tenant: Tenant = Depends(get_current_tenant),
    client_ip: str = Depends(get_client_ip),
    db: AsyncSession = Depends(get_db)
):
    """Reject pending paper
    
    Admin/tenant_admin only. Changes paper status to rejected with reason.
    """
    try:
        paper_svc = PaperService(db=db)
        await paper_svc.reject_paper(
            paper_id=paper_id,
            reason=reason,
            rejector=current_user,
            ip_address=client_ip
        )
        
        return {"message": "Paper rejected successfully"}
        
    except NotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Paper not found"
        )
    except PermissionError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to reject paper"
        )

@router.delete("/{paper_id}", responses=PROTECTED_WITH_NOT_FOUND)
async def delete_paper(
    paper_id: int,
    current_user: User = Depends(require_roles(["admin", "tenant_admin"])),
    current_tenant: Tenant = Depends(get_current_tenant),
    client_ip: str = Depends(get_client_ip),
    db: AsyncSession = Depends(get_db)
):
    """Delete paper
    
    Admin/tenant_admin only. Permanently removes paper and associated files.
    """
    try:
        paper_svc = PaperService(db=db)
        await paper_svc.delete_paper(
            paper_id=paper_id,
            user=current_user,
            ip_address=client_ip
        )
        
        return {"message": "Paper deleted successfully"}
        
    except NotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Paper not found"
        )
    except PermissionError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete paper"
        )

@router.get("/stats/overview", response_model=PaperStatsResponse, responses=PROTECTED)
async def get_paper_stats(
    current_user: User = Depends(require_roles(["admin", "tenant_admin"])),
):
    """Get paper statistics
    
    Returns overview of paper counts, popular subjects, and recent activity.
    """
    try:
        cache_key = f"paper_stats:{current_tenant.id}"
        cached = app_cache.get(cache_key)
        if cached is not None:
            return PaperStatsResponse(**cached)
        stats = await paper_service.get_paper_stats(
            tenant_id=current_tenant.id,
            user_id=current_user.id
        )
        app_cache.set(cache_key, stats, ttl=120)
        return PaperStatsResponse(**stats)
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve statistics"
        )