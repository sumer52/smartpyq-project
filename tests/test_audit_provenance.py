"""Regression coverage using synthetic papers, never a deployment database."""
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker
from app.models.paper import Paper, PaperStatus, ExamType
from app.models.question import Question
from app.scripts import seed_demo_papers as seed
from app.services.insights_service import build_insights


def make_paper(admin, **overrides):
    values = dict(title='Uploaded exam', university=seed.UNIVERSITY,
                  course=seed.COURSE, stream=seed.STREAM,
                  specialization=seed.SPECIALIZATION, subject=seed.SUBJECT,
                  semester=seed.SEMESTER, year=2024, exam_type=ExamType.FINAL,
                  status=PaperStatus.APPROVED, tenant_id=admin.tenant_id,
                  uploader_id=admin.id, tags=[], file_url='original-upload.pdf',
                  file_name='original-upload.pdf')
    values.update(overrides)
    return Paper(**values)


@pytest.mark.asyncio
async def test_seed_keeps_persisted_papers_unchanged(db_engine, db_session, admin_user, monkeypatch, tmp_path):
    from app.utils import bootstrap
    async def isolated_bootstrap():
        return admin_user.tenant_id
    monkeypatch.setattr(bootstrap, 'ensure_default_tenant', isolated_bootstrap)
    monkeypatch.setattr(seed, 'TENANT_ID', admin_user.tenant_id)
    monkeypatch.setattr(seed, 'AsyncSessionLocal', async_sessionmaker(db_engine, expire_on_commit=False))
    monkeypatch.setattr(seed.settings, 'LOCAL_STORAGE_PATH', str(tmp_path))
    genuine = make_paper(admin_user)
    other = make_paper(admin_user, year=2025, specialization='MSDS', file_url='other-upload.pdf')
    ambiguous = make_paper(admin_user, year=2023, tags=['demo'], description='Unknown source', file_url='ambiguous-upload.pdf')
    db_session.add_all([genuine, other, ambiguous])
    await db_session.commit()
    expected = {p.id: p.file_url for p in (genuine, other, ambiguous)}
    await seed.seed()
    await seed.seed()
    db_session.expire_all()
    papers = (await db_session.execute(select(Paper))).scalars().all()
    assert all(p.file_url == expected[p.id] for p in papers if p.id in expected)
    inserted = [p for p in papers if p.id not in expected]
    assert len(inserted) == 1
    import fitz
    with fitz.open(tmp_path / inserted[0].file_name) as doc:
        assert 'SAMPLE' in doc[0].get_text()


@pytest.mark.asyncio
async def test_years_and_catalog_separate_provenance(client, db_session, admin_user):
    db_session.add_all([make_paper(admin_user, year=2021), make_paper(admin_user, year=2022, specialization='MSDS'),
                        make_paper(admin_user, year=2023, tags=['demo'], file_name='demo_pyq_2023.pdf')])
    await db_session.commit()
    r = await client.get('/api/v1/papers/years', params={'subject': seed.SUBJECT, 'stream': seed.STREAM, 'specialization': 'MSCS', 'semester': seed.SEMESTER})
    assert r.status_code == 200, r.text
    assert r.json()['years'] == [2021, 2023]
    assert r.json()['year_counts'][1]['sample_count'] == 1
    cat = (await client.get('/api/v1/papers/catalog')).json()
    assert (cat['paper_count'], cat['sample_count'], cat['non_sample_count']) == (3,1,2)
    papers = (await client.get('/api/v1/papers/', params={'specialization':'MSCS'})).json()['papers']
    assert sorted(p['is_demo'] for p in papers) == [False, True]


@pytest.mark.asyncio
async def test_insights_mixed_corpus_ignores_generated_samples(db_session, admin_user):
    real = make_paper(admin_user, year=2020)
    sample = make_paper(admin_user, year=2021, tags=['demo'])
    db_session.add_all([real,sample])
    await db_session.flush()
    for p in (real,sample):
        db_session.add(Question(paper_id=p.id, question_number='1', question_text='Synthetic question',
                                original_question_text='Synthetic question', normalized_question_text='synthetic question',
                                subject=p.subject, topic='Synthetic topic', marks=4))
    await db_session.commit()
    mixed = await build_insights(db_session,[real.id,sample.id])
    assert mixed['papers_analyzed']==1 and mixed['total_questions']==1 and mixed['excluded_sample_count']==1
    assert mixed['predictions']==[]
    from app.ai.analytics.repetition import load_corpus
    corpus = await load_corpus(db_session, paper_ids=[real.id,sample.id])
    assert corpus.papers_total == 1 and all(q.paper_id == real.id for q in corpus.questions)
    assert (await load_corpus(db_session, paper_ids=[sample.id])).empty
    practice=await build_insights(db_session,[sample.id])
    assert practice['sample_only'] and practice['predictions']==[]


@pytest.mark.asyncio
async def test_library_failure_sanitized():
    from app.routers import papers
    from fastapi import HTTPException
    from unittest.mock import AsyncMock
    db = AsyncMock()
    db.execute.side_effect = TimeoutError('synthetic private SQL details')
    import inspect
    scope = {"subject": None, "stream": None, "semester": None, "db": db}
    if "specialization" in inspect.signature(papers.get_available_years).parameters:
        scope["specialization"] = None
    for call in (papers.get_available_years(**scope), papers.get_paper_catalog(db=db),
                 papers.get_papers(page=1, per_page=20, subject=None, university=None, stream=None,
                                   specialization=None, year=None, semester=None, q=None,
                                   paper_status=PaperStatus.APPROVED, current_user=None, db=db)):
        with pytest.raises(HTTPException) as ex:
            await call
        assert ex.value.status_code == 503 and 'private SQL' not in ex.value.detail


@pytest.mark.asyncio
async def test_staging_read_only_guard(monkeypatch):
    from fastapi import FastAPI
    from httpx import AsyncClient
    from app.main import StagingReadOnlyMiddleware, settings
    mini = FastAPI()
    mini.add_middleware(StagingReadOnlyMiddleware)

    @mini.get('/fixture')
    async def fixture():
        return {'read': True}

    @mini.post('/fixture')
    async def mutation():
        return {'write': True}

    monkeypatch.setattr(settings, 'ENV', 'staging')
    async with AsyncClient(app=mini, base_url='http://test') as client:
        assert (await client.get('/fixture')).status_code == 200
        assert (await client.post('/fixture', json={})).status_code == 403
        monkeypatch.setattr(settings, 'ENV', 'production')
        assert (await client.post('/fixture', json={})).status_code == 200

@pytest.mark.asyncio
async def test_repeated_questions_excludes_sample_members(client, db_session, historical_question_group):
    from app.models.question import QuestionGroupMember
    members = (await db_session.execute(select(QuestionGroupMember).where(
        QuestionGroupMember.group_id == historical_question_group.id
    ))).scalars().all()
    for member in members[1:]:
        question = await db_session.get(Question, member.question_id)
        paper = await db_session.get(Paper, question.paper_id)
        paper.tags = ['demo']
    await db_session.commit()
    response = await client.get('/api/v1/analysis/repeated-questions')
    assert response.status_code == 200 and response.json() == []
    detail = await client.get(f'/api/v1/analysis/repeated-questions/{historical_question_group.id}')
    assert detail.status_code == 404

@pytest.mark.asyncio
async def test_years_database_failure_distinguishes_retry_and_empty(client, db_session, monkeypatch):
    from sqlalchemy.exc import OperationalError
    from app.main import app
    from app.core.database import get_db
    original_execute = db_session.execute
    async def override_db():
        yield db_session
    monkeypatch.setitem(app.dependency_overrides, get_db, override_db)
    async def failing_execute(*args, **kwargs):
        raise OperationalError("synthetic statement", {}, RuntimeError("private connection details"))
    monkeypatch.setattr(db_session, 'execute', failing_execute)
    failed = await client.get('/api/v1/papers/years')
    assert failed.status_code == 503 and "private connection" not in failed.text
    monkeypatch.setattr(db_session, 'execute', original_execute)
    retry = await client.get('/api/v1/papers/years')
    assert retry.status_code == 200 and retry.json()['years'] == []
