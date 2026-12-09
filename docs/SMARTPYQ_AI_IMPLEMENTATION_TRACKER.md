# SmartPYQ AI Implementation Tracker

Source: `SmartPYQ_AI_Feature_Upgrade_Roadmap_2027.pdf` (22 pages, 26 sections).
Verification date: 9 December 2026.
Status values: NOT_STARTED / IN_PROGRESS / IMPLEMENTED / VERIFIED / PARTIAL / BLOCKED / DEFERRED.

"VERIFIED" means a command was run and its output recorded in `reports/ai/latest.json`
or the pytest output. Planning targets from the PDF are not claims of achieved results.

| PDF § | Feature / requirement | Priority | Existing before | Required work | Files affected | Verification | Status |
|---|---|---|---|---|---|---|---|
| 1 | Project outcome and definition of done | P0 | Partial analysis dashboard | Question-level extraction, repeat evidence, search, benchmark | `app/ai/*`, `app/routers/ai.py`, `QuestionIntelligencePage.jsx` | `reports/ai/latest.json` | PARTIAL |
| 2 | Priority matrix | P0/P1 | None tracked | Implement P0, evaluate P1, record DEFER decisions | this file | table reviewed | IMPLEMENTED |
| 3 | Narrow MVP slice | P0 | Demo DB, no verified slice | One reviewed paper + 18 transcribed questions | `benchmarks/ai/reviewed_questions.jsonl`, `data/ai/corpus_manifest.json` | manifest | PARTIAL (1 paper, target 10–20) |
| 4 | AI-only architecture and module layout | P0 | No packages | Add importable modules, keep FastAPI/React | `app/ai/` | imports, tests | IMPLEMENTED |
| 5 | Extraction (PDF text, OCR, page provenance, errors) | P0 | `document_analyzer`, `vision_ocr`, `question_extractor` | Page-level adapter, error reasons, CEV/WER report | `app/ai/segmentation`, `app/ai/evaluation` | CER 0.0621, WER 0.0695, recall 0.9444 | VERIFIED (1 page) |
| 6 | Segmentation: section → question → subpart → OR | P0 | `question_structure.py` | Fix section headers with mark schemes, instruction guard, fixtures | `app/services/question_structure.py`, `app/ai/segmentation` | 5 segmentation tests | VERIFIED with known defects |
| 7 | Normalization without destroying meaning | P0 | `normalize_question` regex | Three text forms, operator/number/verb/concept guards | `app/ai/normalization/core.py` | `tests/ai/test_normalization.py` | VERIFIED |
| 8 | Repeated-question detection (EXACT / NEAR / SAME_TOPIC / UNRELATED) | P0 | Exact + TF-IDF union-find | Four-label explainable classifier + complete-link grouping | `app/ai/repetition/*` | held-out precision 1.0, recall 0.9, F1 0.9474 on 22 pairs | VERIFIED (small benchmark) |
| 9 | Year-wise occurrence engine and evidence | P0 | Frequency counts only | Distinct paper/year/occurrence + citations + coverage note | `app/ai/analytics/repetition.py` | count tests; endpoint | PARTIAL — BLOCKED for gate G5 (one paper) |
| 10 | Keyword search baseline (BM25) | P0 | ILIKE ranking | Reproducible BM25 over reviewed questions | `app/ai/retrieval/lexical.py` | Recall@5 1.0, MRR 1.0, nDCG 0.988 | VERIFIED (ceiling effect on 18 questions) |
| 11 | Semantic search with embeddings | P0 | None | Dense index, model id, cache-free deterministic build | `app/ai/retrieval/semantic.py` | Recall@5 1.0, nDCG 0.9837 | VERIFIED — LSA, not Sentence Transformers |
| 12 | Hybrid retrieval + reranking | P1 | None | RRF; cross-encoder only if measured gain | `app/ai/retrieval/hybrid.py` | nDCG 0.9837, p95 5.25 ms | IMPLEMENTED; reranker DEFERRED (no measured gain) |
| 13 | Topic and exam-pattern intelligence | P1 | Keyword topic map | Topic coverage, task distribution, coverage note | `app/ai/analytics`, `app/services/question_extractor.py` | endpoint test | PARTIAL (rule-based labels only) |
| 14 | AI Analyze page (A–F) | P0/P1 | AnalysisPage only | New page with repeats, similar, topics, years, summary, proof | `smartpyq-frontend/src/pages/QuestionIntelligencePage.jsx`, `App.jsx`, `navItems.js`, `lib/api.js` | production build | IMPLEMENTED, NOT VISUALLY VERIFIED |
| 15 | Source-grounded RAG | P1 | None | Extract + cite + abstain, no LLM | `app/ai/rag/grounded.py` | status accuracy 1.0, citation validity 1.0 on 10 prompts | VERIFIED (deterministic, not generative) |
| 16 | Practice and revision sets | P1 | Existing practice page | AI practice sets | — | — | DEFERRED (corpus too small to be truthful) |
| 17 | AI data contracts and derived tables | P1 | None | `AIExperimentRun` table + Pydantic contracts | `app/models/ai.py`, `alembic/versions/009_ai_experiment_runs.py`, `app/ai/schemas` | migration file; tests create table | IMPLEMENTED |
| 18 | FastAPI endpoints | P0 | None | 7 endpoints + empty states + citations | `app/routers/ai.py`, `app/main.py` | `tests/ai/test_api.py` | VERIFIED |
| 19 | Evaluation framework | P0 | None | Metrics, fixtures, reports, runtime | `app/ai/evaluation/*`, `benchmarks/ai/*` | `reports/ai/*.md` | VERIFIED |
| 20 | AI test suite and reproducibility | P0 | None | Unit + integration + fixtures | `tests/ai/*` | 45 passed (with structure tests) | VERIFIED |
| 21 | 12-week schedule | — | n/a | Executed as dependency order in one session | — | — | IMPLEMENTED (compressed) |
| 22 | First 14 days checklist | — | n/a | Corpus, transcription, extraction, segmentation, pairs, demo | artifacts above | — | PARTIAL |
| 23 | Quality gates G1–G8 | P0 | None | Gate evidence | `reports/ai/latest.json` | see below | 4 pass, 3 partial, 1 blocked |
| 24 | Demo script and interview questions | — | None | 7-minute walkthrough | `docs/AI_USAGE.md` | — | IMPLEMENTED |
| 25 | Paste-ready prompt | — | n/a | Followed in this implementation | — | — | IMPLEMENTED |
| 26 | Official references | — | n/a | No new service added | `requirements.txt` unchanged | — | IMPLEMENTED |

## Quality gate status

| Gate | Requirement | Evidence | Status |
|---|---|---|---|
| G1 Corpus | Realistic documented corpus | 1 OU paper, 18 questions, manifest + source URL | PARTIAL (below 10–20 target) |
| G2 Extraction | Page-specific extraction with reviewed sample | extraction report, author transcription | PASS (one page) |
| G3 Segmentation | Inspectable question/subpart structure | 5 fixtures + OR choice groups | PARTIAL (Part A section/marks defects) |
| G4 Repeat engine | Exact/near/topic distinct, conservative | held-out precision 1.0, recall 0.9 | PASS (22 held-out pairs) |
| G5 Historical truth | Counts from real reviewed papers across years | count tests + live endpoint | BLOCKED (one year, one paper) |
| G6 Retrieval | Keyword vs dense on same labels | 21 queries, 3 systems | PASS |
| G7 User proof | AI page shows evidence and limits | `/intelligence` page + endpoints | PASS (page not visually reviewed in a browser) |
| G8 Reproducibility | Another developer can run the benchmark | one command, committed fixtures | PASS |

## Explicit DEFER decisions

- **Sentence Transformers weights**: not added. No torch in the deployment image, no measured benefit yet. The dense route is LSA and reports its model id.
- **Cross-encoder reranker**: no measured gain over RRF on 21 queries; not added.
- **LLM answer generation**: not added. The roadmap makes RAG optional; a deterministic extractive answer avoids fabricated solutions.
- **Practice sets**: no verified multi-year corpus, so generated sets would be filler.
- **pgvector**: corpus is small; in-memory exact cosine is sufficient.

## Known defects still open

1. Part A section labels are empty in the recorded OCR run (the fix to `SECTION_RE` affects new runs; the recorded output is not rewritten).
2. Per-question marks are missing except the Part B total that bleeds into question 8.
3. Front-matter metadata (`university`, `semester`, `duration_minutes`) is not detected.
4. Orientation confidence stays low and the 180° image is left uncorrected.
5. `B.A` stream normalises to `BCA` (`app/utils/metadata_normalizer.py`, fuzzy threshold 0.6).
