# AI Question Intelligence — usage and demo

## Run the benchmark

```bash
python -m app.ai.evaluation.run_benchmarks
```

Outputs:

- `reports/ai/latest.json` — metrics read by `GET /api/v1/ai/evaluation/latest`
- `reports/ai/extraction.md`
- `reports/ai/repetition.md`
- `reports/ai/retrieval.md`
- `reports/ai/analytics_review.md`
- `reports/ai/optional_rag.md`

Run the AI tests:

```bash
pytest -q tests/ai
```

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v1/ai/questions/search?q=&subject=&semester=&strategy=&k=` | BM25, dense or hybrid search with source refs |
| GET | `/api/v1/ai/questions/{id}/similar` | relation labels + evidence for one question |
| GET | `/api/v1/ai/repeats?subject=&semester=&years=` | repeat groups, paper/year counts |
| GET | `/api/v1/ai/topics/coverage` | observed topics, tasks, coverage note |
| POST | `/api/v1/ai/analysis/summary` | structured historical summary (+ optional year comparison) |
| POST | `/api/v1/ai/ask` | grounded answer or explicit abstention |
| GET | `/api/v1/ai/evaluation/latest` | recorded benchmark metrics |
| GET | `/api/v1/ai/corpus/coverage` | corpus size and limits |

`strategy` accepts `keyword`, `semantic`, `hybrid`. Unknown values return 422.

## UI

`/intelligence` shows: corpus limits, repeat groups, similar-question finder,
topic coverage, year comparison, grounded ask, and the evaluation report. It is
linked from the header as **AI Lab**.

## Seven-minute demo

1. **0:00–0:45** — Problem and corpus: one OU General English paper, 18 reviewed
   questions, source URL in `data/ai/corpus_manifest.json`.
2. **0:45–1:30** — Open `benchmarks/ai/reviewed_questions.jsonl` and the
   extraction report. Show CER/WER and the one missed question boundary.
3. **1:30–2:40** — `/intelligence` search. Open a result, press **Related**.
   Show one `EXACT`, one `NEAR_DUPLICATE` and one `SAME_TOPIC` with a conflict
   such as `Differentiate x^2` vs `Integrate x^2`.
4. **2:40–3:30** — Most repeated: distinct papers and distinct years, and the
   "Based on available and verified question papers" note.
5. **3:30–4:45** — Compare keyword, dense and hybrid on the same query, then
   show the retrieval table in the evaluation card. Say that all three reach
   Recall@5 1.0 on this small corpus (ceiling effect).
6. **4:45–5:45** — Repeat engine held-out precision 1.0 / recall 0.9 on 22 pairs;
   explain the author-written paraphrases and the missing double annotation.
7. **5:45–7:00** — Gate status: G5 blocked because there is one paper. State the
   next milestone: add 10 permitted papers and re-run the same command.
