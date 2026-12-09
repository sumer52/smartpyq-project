# AI Retrieval Evaluation

18 reviewed questions, 21 labeled queries.

| System | Recall@5 | MRR@10 | nDCG@10 | p50 ms | p95 ms | Out-of-corpus abstention |
|---|---|---|---|---|---|---|
| keyword (`bm25-k1.5-b0.75`) | 1.0 | 1.0 | 0.988 | 0.06 | 0.09 | 1.0 |
| semantic (`lsa-tfidf-svd-17`) | 1.0 | 1.0 | 0.9837 | 1.49 | 2.59 | 1.0 |
| hybrid (`rrf(bm25-k1.5-b0.75+lsa-tfidf-svd-17)`) | 1.0 | 1.0 | 0.9837 | 1.73 | 2.81 | 1.0 |

Note: semantic retrieval is LSA (TF-IDF + SVD), not Sentence Transformers. Cosine/BM25 scores are rankings, not probabilities.
