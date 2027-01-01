"""Demo catalog: all streams/subjects/years, clearly labelled, never real.

User decision 2027-01-01: demo papers for all streams, all subjects, all
years, clearly labelled. These tests pin the guardrails: exact taxonomy
counts, labelling on every surface, idempotent opt-in seeding, real papers
ranked/counted separately, and no demo-derived question evidence.
"""
import pytest
from sqlalchemy import func, select

from app.models.paper import ExamType, Paper, PaperStatus, ProcessingStatus
from app.models.question import Question
from app.scripts.seed_demo_catalog import (
    remove_demo_catalog,
    seed_demo_catalog,
    update_demo_catalog,
)
from app.services.demo_catalog import (
    DEMO_YEARS,
    build_demo_pdf_bytes,
    iter_demo_slots,
    taxonomy_counts,
)
from app.services.paper_provenance import DEMO_NOTICE, is_demo_catalog_paper, is_demo_paper


def _paper(**overrides):
    base = dict(
        title="Mathematics Final 2025",
        subject="Mathematics",
        university="Osmania University",
        stream="BCA",
        specialization="General",
        semester="sem1",
        year=2025,
        exam_type=ExamType.FINAL,
        status=PaperStatus.APPROVED,
        processing_status=ProcessingStatus.COMPLETED,
        tags=[],
    )
    base.update(overrides)
    return Paper(**base)


class TestTaxonomyCounts:
    def test_exact_counts_all_streams_all_years(self):
        counts = taxonomy_counts()
        assert counts["streams"] == 4
        assert counts["specializations"] == 16
        assert counts["subject_slots"] == 459
        assert counts["years"] == [2023, 2024, 2025, 2026, 2027]
        assert counts["demo_papers"] == 2295
        assert counts["per_stream"] == {
            "B.Sc": {"subject_slots": 150, "demo_papers": 750},
            "B.Com": {"subject_slots": 129, "demo_papers": 645},
            "BCA": {"subject_slots": 72, "demo_papers": 360},
            "BBA": {"subject_slots": 108, "demo_papers": 540},
        }
        slots = list(iter_demo_slots())
        assert len(slots) == 2295
        assert len({slot.key for slot in slots}) == 2295

    def test_every_slot_is_labelled_demo_everywhere(self):
        # Normal subject title + one small sample notice (2027-01-01);
        # internal demo tags keep is_demo/counts honest.
        for slot in iter_demo_slots(years=(2025,)):
            assert slot.title.startswith(slot.subject + " (")
            assert "Demo" not in slot.title and "demo" not in slot.title
            assert slot.description.startswith(DEMO_NOTICE)
            assert "demo" in slot.tags and "demo-catalog" in slot.tags
            assert slot.file_name.startswith("sample-paper-")
            assert slot.placeholder_text.count(DEMO_NOTICE) == 1
            assert "Main Examination" not in slot.placeholder_text

    def test_ou_pattern_all_streams(self):
        from app.services.exam_pattern import (
            PART_A_ANSWER, PART_A_GIVEN, PART_A_MARKS_EACH, PART_A_TOTAL,
            PART_B_ANSWER, PART_B_GIVEN, PART_B_MARKS_EACH, PART_B_TOTAL,
            TOTAL_ANSWER, TOTAL_GIVEN, TOTAL_MARKS,
        )

        assert (PART_A_GIVEN, PART_A_ANSWER, PART_A_MARKS_EACH, PART_A_TOTAL) == (8, 5, 4, 20)
        assert (PART_B_GIVEN, PART_B_ANSWER, PART_B_MARKS_EACH, PART_B_TOTAL) == (10, 5, 12, 60)
        assert (TOTAL_GIVEN, TOTAL_ANSWER, TOTAL_MARKS) == (18, 10, 80)
        seen_streams = set()
        for slot in iter_demo_slots(years=(2025,)):
            seen_streams.add(slot.stream)
            text = slot.placeholder_text
            assert "Osmania University" in text
            assert slot.subject in text and slot.stream in text
            assert "PART A" in text and "answer any 5" in text
            assert "PART B" in text and "internal choice" in text
            assert "Max. Marks: 80" in text
            assert "may vary by subject and regulation" in text
            assert "not real exam questions" in text
            # 18 numbered placeholder slots, honest unit/type labels.
            for n in range(1, 19):
                assert f"\n{n}. [Unit " in text
            assert text.count("placeholder") >= 18
        assert seen_streams == {"B.Sc", "B.Com", "BCA", "BBA"}

    def test_generated_pdf_is_labelled_demo(self):
        import fitz

        slot = next(iter(iter_demo_slots(years=(2025,))))
        doc = fitz.open(stream=build_demo_pdf_bytes(slot), filetype="pdf")
        text = doc[0].get_text()
        assert "DEMO PAPER" not in text
        assert "not a real Osmania University paper" in text
        assert "PART A" in text and "PART B" in text
        assert "Max. Marks: 80" in text
        assert "Main Examination" not in text
        assert doc.metadata["title"].startswith(slot.subject)


class TestSeedSafety:
    @pytest.mark.asyncio
    async def test_dry_run_writes_nothing_then_apply_is_idempotent(
        self, db_session, admin_user, tenant
    ):
        dry = await seed_demo_catalog(
            db_session, uploader_id=admin_user.id, tenant_id=tenant.id,
            years=(2025,), dry_run=True,
        )
        assert dry["would_create"] == 459 and dry["created"] == 0
        assert (await db_session.execute(select(func.count(Paper.id)))).scalar() == 0

        applied = await seed_demo_catalog(
            db_session, uploader_id=admin_user.id, tenant_id=tenant.id,
            years=(2025,), dry_run=False,
        )
        assert applied["created"] == 459
        rows = (await db_session.execute(select(Paper))).scalars().all()
        assert all(is_demo_paper(p) and is_demo_catalog_paper(p) for p in rows)
        assert all(p.max_marks == 80 and p.duration_minutes is None for p in rows)
        assert all(p.file_url is None for p in rows)
        # No question rows: demo placeholders cannot feed repeated/AI evidence.
        assert (await db_session.execute(select(func.count(Question.id)))).scalar() == 0

        again = await seed_demo_catalog(
            db_session, uploader_id=admin_user.id, tenant_id=tenant.id,
            years=(2025,), dry_run=False,
        )
        assert again["created"] == 0
        assert again["skipped_existing_demo"] == 459
        assert (await db_session.execute(select(func.count(Paper.id)))).scalar() == 459

    @pytest.mark.asyncio
    async def test_never_shadows_real_pending_or_rejected_slots(
        self, db_session, admin_user, tenant
    ):
        db_session.add_all([
            _paper(tenant_id=tenant.id, uploader_id=admin_user.id),
            _paper(subject="Programming Fundamentals", status=PaperStatus.PENDING,
                   tenant_id=tenant.id, uploader_id=admin_user.id),
            _paper(subject="Computer Fundamentals", status=PaperStatus.REJECTED,
                   tenant_id=tenant.id, uploader_id=admin_user.id),
        ])
        await db_session.commit()
        result = await seed_demo_catalog(
            db_session, uploader_id=admin_user.id, tenant_id=tenant.id,
            years=(2025,), dry_run=True,
        )
        assert result["skipped_real_or_pending"] == 3
        assert result["would_create"] == 456

    @pytest.mark.asyncio
    async def test_remove_deletes_only_demo_catalog_rows(
        self, db_session, admin_user, tenant
    ):
        legacy = _paper(
            title="Demo paper — Computer Science sample",
            subject="Computer Science", stream="B.Sc", specialization="MSCS",
            semester="sem5", tags=["demo", "pyq"], file_name="demo_pyq_2025.pdf",
            tenant_id=tenant.id, uploader_id=admin_user.id,
        )
        db_session.add(legacy)
        await db_session.commit()
        seeded = await seed_demo_catalog(
            db_session, uploader_id=admin_user.id, tenant_id=tenant.id,
            years=(2025,), dry_run=False,
        )
        # The legacy demo already occupies its slot: 458 catalog rows.
        assert seeded["created"] == 458
        assert seeded["skipped_existing_demo"] == 1
        removed = await remove_demo_catalog(db_session, dry_run=False)
        assert removed["removed"] == 458
        remaining = (await db_session.execute(select(Paper))).scalars().all()
        assert [p.id for p in remaining] == [legacy.id]

    @pytest.mark.asyncio
    async def test_update_refreshes_existing_rows_idempotently(
        self, db_session, admin_user, tenant
    ):
        await seed_demo_catalog(
            db_session, uploader_id=admin_user.id, tenant_id=tenant.id,
            years=(2025,), dry_run=False,
        )
        # Simulate pre-pattern production rows.
        rows = (await db_session.execute(select(Paper))).scalars().all()
        for row in rows:
            row.title = f"Demo paper — {row.subject} (old)"
            row.description = "Demo paper — sample format only."
            row.file_name = "demo-paper-old.pdf"
            row.extracted_text = "old placeholder"
            row.university = "Osmania University (demo slot — not a real paper)"
            row.max_marks = None
        await db_session.commit()

        dry = await update_demo_catalog(db_session, years=(2025,), dry_run=True)
        assert dry["matched_existing"] == 459
        assert dry["would_update"] == 459 and dry["updated"] == 0
        assert (await db_session.execute(select(Paper).limit(1))).scalars().first().title.startswith("Demo paper")

        applied = await update_demo_catalog(db_session, years=(2025,), dry_run=False)
        assert applied["updated"] == 459
        rows = (await db_session.execute(select(Paper))).scalars().all()
        assert all("Demo" not in r.title for r in rows)
        assert all(r.description.startswith(DEMO_NOTICE) for r in rows)
        assert all(r.file_name.startswith("sample-paper-") for r in rows)
        assert all("PART A" in r.extracted_text and "PART B" in r.extracted_text for r in rows)
        assert all(r.max_marks == 80 for r in rows)
        assert all(is_demo_paper(r) for r in rows)

        again = await update_demo_catalog(db_session, years=(2025,), dry_run=False)
        assert again["updated"] == 0 and again["unchanged"] == 459

    @pytest.mark.asyncio
    async def test_apply_refused_without_opt_in(self, monkeypatch):
        from app.core.config import settings
        from app.scripts.seed_demo_catalog import run

        monkeypatch.setattr(settings, "SEED_DEMO_CATALOG", False)
        assert await run(apply=True) == {"refused": "SEED_DEMO_CATALOG not enabled"}
        assert await run(remove=True) == {"refused": "SEED_DEMO_CATALOG not enabled"}
        assert await run(update=True) == {"refused": "SEED_DEMO_CATALOG not enabled"}

    def test_seed_flag_defaults_off(self):
        from app.core.config import Settings

        assert Settings.model_fields["SEED_DEMO_CATALOG"].default is False


class TestApiOrderingAndCounts:
    @pytest.mark.asyncio
    async def test_real_first_and_split_counts(
        self, client, db_session, admin_user, tenant
    ):
        # Demo seeded first (newer), real paper added after: real must
        # still rank first and counts must split.
        await seed_demo_catalog(
            db_session, uploader_id=admin_user.id, tenant_id=tenant.id,
            years=(2025,), dry_run=False,
        )
        real = _paper(
            title="Mathematics — Semester 1 PYQ 2025",
            subject="Mathematics", stream="B.Sc", specialization="MSCS",
            semester="sem1", tenant_id=tenant.id, uploader_id=admin_user.id,
        )
        db_session.add(real)
        await db_session.commit()

        resp = await client.get(
            "/api/v1/papers/",
            params={"subject": "Mathematics", "stream": "B.Sc",
                    "specialization": "MSCS", "semester": "sem1", "year": 2025},
        )
        assert resp.status_code == 200
        papers = resp.json()["papers"]
        assert papers[0]["id"] == real.id and papers[0]["is_demo"] is False
        assert papers[1]["is_demo"] is True
        assert papers[1]["demo_notice"] == DEMO_NOTICE
        assert "Demo" not in papers[1]["title"]

        catalog = (await client.get("/api/v1/papers/catalog")).json()
        assert catalog["paper_count"] == 460
        assert catalog["real_paper_count"] == 1
        assert catalog["demo_paper_count"] == 459
        bsc = next(s for s in catalog["streams"] if s["name"] == "B.Sc")
        assert bsc["real_paper_count"] == 1 and bsc["demo_paper_count"] == 150

        years = (await client.get(
            "/api/v1/papers/years", params={"subject": "Mathematics"}
        )).json()
        entry = next(y for y in years["year_counts"] if y["year"] == 2025)
        assert entry["real_paper_count"] == 1
        assert entry["demo_paper_count"] >= 1
        assert entry["paper_count"] == entry["real_paper_count"] + entry["demo_paper_count"]

        search = (await client.get(
            "/api/v1/search", params={"q": "Mathematics 2025"}
        )).json()
        assert search["papers"][0]["is_demo"] is False
        assert search["counts"]["real_papers"] >= 1
        assert search["counts"]["demo_papers"] >= 1

    @pytest.mark.asyncio
    async def test_demo_detail_and_download_are_labelled(
        self, client, db_session, admin_user, tenant
    ):
        await seed_demo_catalog(
            db_session, uploader_id=admin_user.id, tenant_id=tenant.id,
            years=(2025,), dry_run=False,
        )
        demo = (await db_session.execute(
            select(Paper).where(Paper.subject == "Auditing").limit(1)
        )).scalars().first()

        detail = (await client.get(f"/api/v1/papers/{demo.id}/detail")).json()
        assert detail["paper"]["is_demo"] is True
        assert detail["paper"]["demo_notice"] == DEMO_NOTICE
        assert detail["questions"] == []

        download = await client.get(f"/api/v1/papers/{demo.id}/download")
        assert download.status_code == 200
        assert download.headers["content-type"].startswith("application/pdf")
        assert "sample-paper-" in download.headers["content-disposition"]
        import fitz

        text = fitz.open(stream=download.content, filetype="pdf")[0].get_text()
        assert "DEMO PAPER" not in text
        assert "not a real Osmania University paper" in text
        assert "PART A" in text and "PART B" in text

    @pytest.mark.asyncio
    async def test_demo_catalog_never_becomes_question_rows(
        self, db_session, admin_user, tenant
    ):
        from app.services.analysis_service import store_question_rows

        await seed_demo_catalog(
            db_session, uploader_id=admin_user.id, tenant_id=tenant.id,
            years=(2025,), dry_run=False,
        )
        demo = (await db_session.execute(select(Paper).limit(1))).scalars().first()

        class FakeQuestion:
            question_number = "1"
            original_text = "Sample instruction text only."
            normalized_text = "sample instruction text only"
            section = "Section A"
            marks = None
            question_type = "descriptive"
            topic = None

        assert await store_question_rows(db_session, demo, [FakeQuestion()]) == 0
        assert (await db_session.execute(select(func.count(Question.id)))).scalar() == 0


class TestLegacyDemoLabelling:
    def test_legacy_titles_carry_demo_label(self):
        from app.scripts.seed_demo_papers import (
            PART_A_HEADER, PART_B_HEADER, _demo_description, _demo_title,
        )

        for year in (2023, 2024, 2025):
            assert _demo_title(year).startswith("Computer Science (")
            assert "Demo" not in _demo_title(year)
            assert _demo_description(year).startswith(DEMO_NOTICE)
            assert "answer any 5 of 8" in _demo_description(year)
            assert "answer 5 of 10" in _demo_description(year)
        assert "Answer any 5 of 8" in PART_A_HEADER and "20 marks" in PART_A_HEADER
        assert "Answer 5 of 10" in PART_B_HEADER and "60 marks" in PART_B_HEADER

    def test_years_are_last_five_of_product_range(self):
        assert DEMO_YEARS == (2023, 2024, 2025, 2026, 2027)
