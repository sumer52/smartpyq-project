# Deployment Readiness — 13 December 2026

Status: **ready to deploy, waiting for authorization. Nothing was pushed or deployed.**

## Verified state

| Check | Result |
|---|---|
| Branch | `main`, 1 commit ahead of `origin/main` (`fbb7341` is already local) |
| Working tree | 17 changed/new files, all listed below |
| Backend suite | 569 passed, 1 skipped, 0 failed (200 s) |
| Frontend build | passes |
| Frontend lint | 0 errors |
| Alembic | head `010`, local DB at `010`; **no new migration in this change** |
| `.env` | git-ignored (`.gitignore:31`); no key material in the diff |
| Render config | `autoDeploy: true`, health check `/health`, start runs `alembic upgrade head` |
| Production `/health` | 200, `environment=production` |
| Production `/ready` | 200: database healthy, Supabase storage configured, Gemini OCR configured (old model `gemini-2.0-flash`) |
| Production `/api/v1/assistant/papers` | **404 — old code is live** |
| Production `/api/v1/assistant/report` | **404 — old code is live** |

## Why production returns 404

The Render service deploys `main` automatically, but the local `main` is one
commit ahead and this work is uncommitted. The live service does not have the
`assistant` router. A push to `main` is the deploy trigger.

## Required environment variables (names only)

Render (already set unless marked):
- `DATABASE_URL` (from `smartpyq-db`)
- `JWT_SECRET` (generated)
- `ALLOWED_HOSTS=.onrender.com`
- `ALLOWED_ORIGINS`, `CORS_ORIGINS`, `FRONTEND_URL` = `https://smartpyq-project.vercel.app`
- `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`
- `SUPABASE_STORAGE_BUCKET=question-papers`
- `SUPABASE_REPORT_BUCKET=study-reports`
- `USE_SUPABASE_STORAGE=true`
- `ENABLE_OCR=false` (keep off on the 512 MB plan)
- `ENABLE_VISION_OCR=true`
- `VISION_OCR_PROVIDER=gemini`
- **`GEMINI_API_KEY`** — verify it is present in the dashboard (never in Git)
- Optional: `GEMINI_MODEL` (the code probes available models when unset)
- Optional: `OPENROUTER_API_KEY` (fallback provider)

Vercel:
- `VITE_BACKEND_URL=https://smartpyq-backend.onrender.com` (no `/api/v1`, no trailing slash)

Never commit these values. The `.env` file stays local.

## Deploy steps (only after authorization)

1. `git add` the files below; do **not** add `.env`, `smartpyq.db`, `tmp/`.
2. Commit with a message covering tool calling, PDF modes and reliability fixes.
3. `git push origin main` (Render auto-deploys).
4. Wait for the Render build. Check `https://smartpyq-backend.onrender.com/health` and `/ready`.
5. Verify the new routes:
   - `GET /api/v1/assistant/papers?subject=Computer%20Science`
   - `POST /api/v1/assistant/report` (JSON) returns a PDF
   - `POST /api/v1/assistant/stream` returns frames and a `tool` frame
6. Test Gemini: ask for Computer Science papers and confirm real titles/years.
7. Test OCR: upload a scanned paper image to `/api/v1/papers/analyze`.
8. Test PDF: queue a `questions` report and download the signed link.
9. Redeploy Vercel only if `VITE_BACKEND_URL` is missing or wrong.
10. Record the live results in the tracker. Do not call deployment complete before steps 5–8 pass.

## Rollback

- Render keeps previous deploys: **Deploys → Rollback** to the last working commit.
- The change adds no migration, so rollback has no schema step.
- Report jobs use the existing `study_report_jobs` table.

## Files in this change

Backend:
- `app/services/assistant_tools.py` (new): tool schemas, Pydantic validation, dispatcher, confirmation gates.
- `app/services/tool_calling.py` (new): Gemini/OpenAI tool loop, thought-signature replay, limits, fallback.
- `app/routers/assistant.py`: optional auth, tool-loop frames, counts/question lookup, PDF modes, verification notes.
- `app/services/report_jobs.py`: report mode and section support in the worker.
- `app/services/study_report.py`: cover page, PDF modes, `verify_answer`.
- `app/core/config.py`, `app/utils/ai.py`, `app/services/vision_ocr.py`, `app/services/document_analyzer.py`, `app/utils/upload_text_check.py`, `app/utils/metadata_normalizer.py`.
- `tests/conftest.py`, `tests/test_assistant.py`, `tests/test_assistant_tool_calling.py` (new).
- `README.md`, `docs/IMPLEMENTATION_TRACKER_2026-12-13.md`.

Frontend:
- `smartpyq-frontend/src/pages/AIAssistantPage.jsx` (session, New chat, PDF modes).
- `smartpyq-frontend/src/pages/AIPage.jsx` (deleted; unused and broke lint).

## Known limits

- The corpus has 9 approved papers; only Computer Science has 3 years.
- AI practice mode and per-user server-side chat history are still missing.
- The free Render instance sleeps; the first request can take 30–60 s.
