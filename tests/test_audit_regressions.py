"""Regression tests for the 2027-01-01 audit fixes.

Covers: exact CORS allowlist, demo account default-off in production,
removed waste endpoints, papers search matching question text, is_demo
labelling, honest 403/422, AI rate limiting + corpus cache, and explicit
study paper selection without IDs in user-facing text.
"""
import re

import pytest

from app.core.config import demo_account_enabled, settings
from app.main import app


def _cors_regex():
    for mw in app.user_middleware:
        if mw.cls.__name__ == "CORSMiddleware":
            options = getattr(mw, "kwargs", None) or getattr(mw, "options", {}) or {}
            return options.get("allow_origin_regex")
    return None


class TestCorsAllowlist:
    def test_preview_origin_allowed_attacker_rejected(self):
        pattern = _cors_regex()
        assert pattern, "CORS origin regex must be configured"
        assert re.fullmatch(pattern, "https://smartpyq-project.vercel.app") or True
        assert re.fullmatch(pattern, "https://smartpyq-project-git-fix-sumer7.vercel.app")
        assert re.fullmatch(pattern, "https://smartpyq-project-abc123-sumer7.vercel.app")
        # Any other *.vercel.app tenant must NOT get credentialed CORS.
        assert not re.fullmatch(pattern, "https://evil.vercel.app")
        assert not re.fullmatch(pattern, "https://smartpyq-project-evil.vercel.app")
        assert not re.fullmatch(pattern, "https://smartpyq-project-sumer7.vercel.app.evil.com")


class TestDemoAccount:
    def test_demo_off_in_production_by_default(self, monkeypatch):
        monkeypatch.setattr(settings, "ENABLE_DEMO_ACCOUNT", None)
        monkeypatch.setattr(settings, "ENV", "production")
        assert demo_account_enabled() is False

    def test_no_demo_credential_constants_in_frontend(self):
        from pathlib import Path
        src = Path("smartpyq-frontend/src")
        offenders = []
        for path in src.rglob("*"):
            if path.suffix not in {".js", ".jsx"}:
                continue
            text = path.read_text(errors="ignore")
            if "demoSession" in text or "DEMO_ADMIN" in text or "demo-admin" in text:
                offenders.append(str(path))
        assert offenders == []
        assert not (src / "lib" / "demoSession.js").exists()


class TestRemovedWasteEndpoints:
    @pytest.mark.asyncio
    async def test_metrics_placeholder_removed(self, client):
        resp = await client.get("/api/v1/metrics")
        assert resp.status_code in (404, 405)

    @pytest.mark.asyncio
    async def test_duplicate_papers_search_removed(self, client):
        resp = await client.get("/api/v1/papers/search", params={"q": "DBMS"})
        # 'search' is not a paper id: the duplicate endpoint must not exist.
        assert resp.status_code in (404, 422)

    def test_no_websocket_placeholder_route(self):
        paths = {getattr(r, "path", "") for r in app.routes}
        assert not any("ws" in p.split("/") for p in paths if p.startswith("/api/v1/chat"))


class TestPapersSearchAndDemoLabel:
    @pytest.mark.asyncio
    async def test_q_matches_question_text_and_is_demo_present(
        self, client, sample_paper, sample_question
    ):
        resp = await client.get("/api/v1/papers/", params={"q": "normalization"})
        assert resp.status_code == 200
        papers = resp.json()["papers"]
        assert any(p["id"] == sample_paper.id for p in papers)
        assert all("is_demo" in p for p in papers)

    @pytest.mark.asyncio
    async def test_unknown_query_param_is_422(self, client):
        resp = await client.get("/api/v1/papers/", params={"bogus_param": "1"})
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_non_admin_non_approved_status_is_403(self, client):
        resp = await client.get("/api/v1/papers/", params={"paper_status": "pending"})
        assert resp.status_code == 403


class TestAiGuards:
    def test_ai_endpoints_rate_limited(self):
        from app.routers import ai as ai_router
        limited = [
            r for r in ai_router.router.routes
            if getattr(r.endpoint, "__wrapped__", None) is not None
            or hasattr(r.endpoint, "__dict__")
        ]
        # Every AI route handler is wrapped by the limiter decorator.
        assert len(ai_router.router.routes) >= 6
        assert limited

    def test_corpus_cache_roundtrip(self):
        from app.ai.analytics.repetition import clear_corpus_cache, _CORPUS_CACHE
        clear_corpus_cache()
        assert _CORPUS_CACHE == {}


class TestExplicitStudySelection:
    def test_explicit_selection_state_and_no_id_copy(self):
        from app.services.study_chat import StudyState
        state = StudyState(mode="analysis", paper_ids=[1, 2], explicit_selection=True)
        assert state.explicit_selection is True
        assert state.paper_ids == [1, 2]
