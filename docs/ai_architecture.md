# AI Question Intelligence — architecture

## Shape

```
React (/intelligence)
        │  fetch /api/v1/ai/*
        ▼
FastAPI router  app/routers/ai.py
        │
        ├── app/ai/analytics   read approved papers + questions (SQLAlchemy)
        ├── app/ai/repetition  four-label classifier + complete-link grouping
        ├── app/ai/retrieval   BM25 | LSA dense | RRF hybrid
        ├── app/ai/rag         extractive answer + abstention
        └── app/ai/evaluation  offline benchmarks (no request path)
```

The AI package never writes to `papers` or `questions`. It reads them. The only
new table is `ai_experiment_runs`, which stores benchmark metadata.

## Data flow

1. `load_corpus` selects APPROVED papers and their extracted questions, capped at
   600 rows per request and marked `corpus_truncated` when the cap is hit.
2. Text is normalised conservatively. Numbers, operators, negations, command
   verbs and a small concept-group map stay meaning-bearing.
3. Pair classification returns a label and its evidence. Conflicts downgrade a
   pair to at most `SAME_TOPIC`.
4. Groups use complete linkage: a question joins only when it matches every
   member, which stops A–B–C chain merges.
5. Counts are computed from the group's members: occurrences, distinct papers,
   distinct years, first/last observed year. Missing years are not invented.
6. Retrieval builds an index per request from the same reviewed corpus, so a
   query can never cite an older corpus version.
7. The grounded answer keeps only references whose question id exists in the
   retrieval set; otherwise it returns `insufficient_evidence`.

## Why LSA and not Sentence Transformers

The deployed backend is a small CPU Render instance. Adding torch and a model
download would change cold-start and image size for an unmeasured benefit. The
dense route is TF-IDF → truncated SVD → cosine, with the model id recorded.
`app/ai/retrieval/semantic.py` will use `sentence-transformers` when the package
and `SMARTPYQ_SBERT_MODEL` are present; otherwise it reports the LSA model.

## Determinism

- No random sampling in the request path.
- SVD uses `random_state=42`.
- BM25 uses fixed `k1=1.5`, `b=0.75`.
- Group ids are renumbered after sorting, so the same corpus gives the same ids.

## Files

| Path | Role |
|---|---|
| `app/ai/normalization/core.py` | safe normalisation, meaning features, conflicts |
| `app/ai/segmentation/segmenter.py` | structure adapter + visual-review flag |
| `app/ai/repetition/detector.py` | pair labels, metrics |
| `app/ai/repetition/grouping.py` | complete-link clusters, counts |
| `app/ai/retrieval/lexical.py` | BM25 |
| `app/ai/retrieval/semantic.py` | LSA / optional SBERT |
| `app/ai/retrieval/hybrid.py` | RRF |
| `app/ai/analytics/repetition.py` | corpus loading, topics, year comparison |
| `app/ai/rag/grounded.py` | grounded answers and abstention |
| `app/ai/evaluation/run_benchmarks.py` | benchmark runner |
| `app/routers/ai.py` | HTTP contract |
| `app/models/ai.py` | experiment-run record |
