"""Standalone tests of the staging CORS policy; no database or secrets."""
import unittest

from httpx import ASGITransport, AsyncClient
from starlette.applications import Starlette
from starlette.middleware.cors import CORSMiddleware
from starlette.responses import JSONResponse
from starlette.routing import Route

from app.core.staging_cors import with_staging_preview_origin

PREVIEW = "https://smartpyq-project-git-work-interaction-motion-upgrade-sumer7.vercel.app"
EXISTING = "https://existing-staging.vercel.app"


class StagingPreviewCorsTests(unittest.IsolatedAsyncioTestCase):
    def test_preserves_existing_and_limits_to_staging(self):
        original = [EXISTING]
        self.assertEqual(with_staging_preview_origin(original, "staging", PREVIEW), [EXISTING, PREVIEW])
        self.assertEqual(original, [EXISTING])
        self.assertEqual(with_staging_preview_origin(original, "production", PREVIEW), original)
        self.assertEqual(with_staging_preview_origin(original, "development", PREVIEW), original)
        self.assertEqual(with_staging_preview_origin([EXISTING, PREVIEW], "staging", PREVIEW), [EXISTING, PREVIEW])

    def test_rejects_non_exact_origins(self):
        for invalid in ("*", "https://*.vercel.app", "http://test.vercel.app", PREVIEW + "/path",
                        PREVIEW + "?x=1", PREVIEW + ".evil.test", "https://user@test.vercel.app"):
            self.assertEqual(with_staging_preview_origin([EXISTING], "staging", invalid), [EXISTING])

    async def test_preflight_and_get_accept_only_existing_or_new_origin(self):
        async def fixture(_request):
            return JSONResponse({"synthetic": True})

        app = Starlette(routes=[Route("/fixture", fixture)])
        app.add_middleware(CORSMiddleware,
                           allow_origins=with_staging_preview_origin([EXISTING], "staging", PREVIEW),
                           allow_credentials=True, allow_methods=["GET"], allow_headers=["*"])
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            for origin in (EXISTING, PREVIEW):
                preflight = await client.options("/fixture", headers={"Origin": origin, "Access-Control-Request-Method": "GET"})
                self.assertEqual(preflight.status_code, 200)
                self.assertEqual(preflight.headers.get("access-control-allow-origin"), origin)
                response = await client.get("/fixture", headers={"Origin": origin})
                self.assertEqual(response.headers.get("access-control-allow-origin"), origin)
            denied = await client.options("/fixture", headers={"Origin": "https://unrelated.vercel.app", "Access-Control-Request-Method": "GET"})
            self.assertEqual(denied.status_code, 400)
            self.assertIsNone(denied.headers.get("access-control-allow-origin"))
