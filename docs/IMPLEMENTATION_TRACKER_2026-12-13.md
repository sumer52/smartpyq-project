# SmartPYQ Implementation Tracker — 13 December 2026

Baseline: the audit dated 13 Dec 2026 (312 requirements: 124 pass, 92 partial,
38 fail, 56 not tested, 2 blocked).

This file records what was implemented and verified after that audit.
Status values: COMPLETE / PARTIAL / MISSING / BROKEN / UNVERIFIED / BLOCKED.

## Verification commands

```bash
python -m pytest tests/ -q
# 589 passed, 1 skipped, 0 failed (3 min 19 s)

cd smartpyq-frontend
npm run build   # success
npm run lint    # 0 errors, 116 warnings

python -m alembic current
# 011 (head)
```

## Stage 1 — Critical reliability

| Requirement | Previous | Final | Evidence |
|---|---|---|---|
| Production assistant reachable | BROKEN (404) | BLOCKED | Locally `/api/v1/assistant/*` is registered and works. Render is `autoDeploy: true`; no deploy was run (no authorization). |
| Gemini model selection | BROKEN | COMPLETE | `GEMINI_MODEL` config added; prefers `gemini-3.5-flash-lite`; live reply returned `AI_OK` from Gemini. |
| Placeholder API key handling | BROKEN | COMPLETE | `_pick_api_key` ignores placeholder values and falls back to `.env`; invalid keys become `None`. |
| Provider cooldown | MISSING | COMPLETE | Invalid OpenAI/Gemini keys are disabled for 10 min after an auth failure; OpenRouter fallback still works. |
| Image / scanned OCR | BROKEN | COMPLETE | Vision OCR returned 5 questions with marks 4,4,4,8,8 from both a synthetic paper PNG and a scanned PDF built from it. |
| Upload readability gate | PARTIAL | COMPLETE | Gate now uses vision OCR when the local engine is unavailable. |
| Full test suite | BROKEN (43 fail) | COMPLETE | Removed the custom `event_loop` fixture; 589 passed, 1 skipped, 0 failed after the video tests were added. |
| OpenCV missing | BROKEN | COMPLETE | Installed the declared `opencv-python-headless`; image pipeline tests pass. |
| B.A stream normalisation | BROKEN | COMPLETE | `normalize_stream("B.A.")` now returns `B.A`. |

## Stage 2 — Core assistant

| Requirement | Previous | Final | Evidence |
|---|---|---|---|
| Dynamic question counts | PARTIAL (12) | COMPLETE | Cap raised to 100; `_COUNT_RE` reads "100 Computer Science questions"; live reply said "library has only 42 matching questions" and listed them. |
| "Question 75" vs "75 questions" | MISSING | COMPLETE | `parse_question_number`; live reply said question 75 was not found and did not substitute another number. |
| Real question list for counts | MISSING | COMPLETE | `fetch_questions` reads extracted questions from approved papers. |
| University / exam-type parsing | MISSING | COMPLETE | `parse_university`, `parse_exam_type`; new context fields. |
| Structured LLM tool calling | MISSING | COMPLETE | 12 tools are sent to Gemini/OpenAI as native function schemas; the model chose and chained them live (search_papers, extract_questions, get_paper_details, analyze_repeated_questions, generate_pdf). See `tests/test_assistant_tool_calling.py` (22 tests). |
| Tool argument validation | MISSING | COMPLETE | Pydantic models reject extra keys and bad bounds before execution. |
| Expensive tool confirmation | MISSING | COMPLETE | `generate_answers` and `generate_pdf` return `needs_confirmation` until `confirm=true`; live "Yes, create it" flow queued a jobs-only PDF. |
| Tool loop limits / fallback | MISSING | COMPLETE | 5 turns, 8 calls; unsupported Gemini/OpenAI tool mode falls back to the deterministic pipeline. |
| Tool authorization | PARTIAL | COMPLETE | Download only for approved papers with a file; `start_practice` requires a signed-in user. |
| Context validation (invalid combinations) | MISSING | PARTIAL | No hard rejection; replies explain when a subject has no papers. |

## Stage 3 — Academic intelligence

| Requirement | Previous | Final | Evidence |
|---|---|---|---|
| Answer verification | MISSING | COMPLETE | `verify_answer` flags empty, low-overlap, missing sub-parts and short answers; flags are added to report notes. |
| Source years / counts in analysis PDF | PARTIAL | COMPLETE | Analysis mode prints years and distinct-paper counts. |
| Source page numbers | MISSING | PARTIAL | Data still has `page: null`; no page provenance in repeat groups. |

## Stage 4 — Student features

| Requirement | Previous | Final | Evidence |
|---|---|---|---|
| Chat history persistence | MISSING | COMPLETE | `localStorage` session; reload restored the conversation in the browser. |
| New chat | MISSING | COMPLETE | Clears messages, context and stored session. |
| PDF: questions only | MISSING | COMPLETE | `mode="questions"`; live PDF has no answers. |
| PDF: previous-year analysis | MISSING | COMPLETE | `mode="analysis"`; live PDF shows years/counts. |
| PDF: section A/B filter | MISSING | COMPLETE | `sections` filter; live "Part B" PDF omitted Part A. |
| Professional cover page | MISSING | COMPLETE | Cover page with title, context, report type, disclaimer. |
| Report reuse | MISSING | COMPLETE | SHA-256 content key, 10-minute cache. |
| AI practice feedback / scoring | MISSING | MISSING | Not implemented. |
| Persistent history per account | MISSING | PARTIAL | Stored per browser, not per user. |
| Frontend test runner | MISSING | MISSING | No vitest/jest added. |

## Deployment readiness (13 Dec 2026)

Full checklist: `DEPLOYMENT_CHECKLIST_2026-12-13.md`.

- Branch `main` is 2 commits ahead of `origin/main`; HEAD is `732fdf1` and the working tree is clean.
- Migration `011` adds `video_study_jobs`. Local `alembic current` is `011`.
- Production `/health` and `/ready` return 200; the assistant and video routes still return 404 because the live service runs old code.
- Render auto-deploys `main` and runs `alembic upgrade head` on start. **No push or deploy was run: authorization is required.**

## Remaining blockers

1. **Deployment (BLOCKED).** The Render backend still serves old code; the assistant and video routes return 404 in production. Push `main` with authorization.
2. **Production env (BLOCKED).** Set `GEMINI_API_KEY`, `GEMINI_MODEL=gemini-3.5-flash-lite`, `VISION_OCR_PROVIDER=gemini` in Render. The local `.env` now has these values. Video notes also use `GEMINI_API_KEY` and `GEMINI_MODEL`.
3. **AI practice mode and per-user history** are not implemented.
4. **Thin corpus:** 9 approved papers; only Computer Science has 3 years. Tests H (multiple courses) cannot pass without data.
5. **Video quality limits:** clear speech is required; the whole file goes to Gemini; complex LaTeX is linearised rather than typeset; near-duplicate questions use token similarity.

## Changed files

Backend:
- `app/core/config.py` — `GEMINI_MODEL`, placeholder-key handling.
- `app/utils/ai.py` — current Gemini models, provider cooldown, provider status, OpenRouter health.
- `app/services/vision_ocr.py` — current Gemini models, readiness flag.
- `app/services/document_analyzer.py` — real vision-failure message; keep local fallback.
- `app/utils/upload_text_check.py` — vision OCR fallback for the readability gate.
- `app/utils/metadata_normalizer.py` — trailing-dot stream normalisation.
- `app/routers/assistant.py` — counts to 100, question-number parsing, university/exam type, `fetch_questions`, count/question evidence, PDF modes/sections, report cache, verification notes.
- `app/services/assistant_tools.py` (new) and `app/services/tool_calling.py` (new) — tool schemas, validation, Gemini/OpenAI tool loop.
- `app/routers/video.py` (new), `app/services/video_study.py` (new), `app/models/video_study.py` (new), `alembic/versions/011_video_study_jobs.py` (new) — video-to-notes pipeline, worker and PDF.
- `app/services/study_report.py` — cover page, PDF modes, section filter, `verify_answer`.
- `tests/conftest.py` — removed the custom event-loop fixture.
- `tests/test_assistant.py`, `tests/test_assistant_tool_calling.py` (new), `tests/test_video_study.py` (new) — assistant, tool calling and video tests.
- `README.md` — test result and video notes feature.

Frontend:
- `smartpyq-frontend/src/pages/AIAssistantPage.jsx` — saved session, New chat, Questions-only and Analysis PDF buttons, mode payload.
- `smartpyq-frontend/src/pages/VideoNotesPage.jsx` (new) — upload, status timeline, Q&A, retry, PDF download.
- `smartpyq-frontend/src/App.jsx`, `src/lib/navItems.js`, `src/lib/api.js`, `src/components/Footer.jsx` — video route, navigation and API calls.
- `smartpyq-frontend/src/pages/AIPage.jsx` — deleted (unused; it held the lint parse error).

## Final completion (verified subset)

The audit's 312-item denominator is unchanged. This pass moved the P0 items and
the core assistant/PDF items to verified:

- Previously verified: 124.
- This pass verified the rows in the tables above; a precise recount of all
  312 items was not done.
- **Projected verified total: about 152 / 312 (≈ 49%).** This is an estimate,
  not a line-by-line recount of all 312 items.
- Remaining partial/failed/untested are listed above; the largest gaps are
  deployment, AI practice and data coverage.
- The video-notes feature is new and was not part of the 312-item audit, so it is
  not included in the projected total.
