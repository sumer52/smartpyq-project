# AI limitations and honest claims

## Corpus

- One permitted Osmania University paper (General English, May/June 2025), one
  page, 18 transcribed questions. The roadmap target is 10–20 papers.
- The demo database has five small papers, but they are not a verified academic
  slice, so they are excluded from benchmark scores.
- Cross-year recurrence cannot be proven with one paper. Gate G5 is BLOCKED.

## Benchmark labels

- Pair labels and search gains were written once by the project author, from the
  real questions. Paraphrases are author-written variants, not independently
  collected papers.
- There is no second annotator and no inter-annotator agreement.
- 22 held-out pairs and 21 queries are small samples. A single wrong label moves
  a metric by several points.

## Extraction

- Scores come from the recorded pipeline output (`tmp/real-paper/analyze0.json`)
  compared with the author's transcription of the same page.
- CER 0.0621, WER 0.0695, question recall 0.9444. One question boundary is wrong.
- Part A section labels and per-question marks are missing in that recorded run.
- Only one scanned page was measured. No phone-photo conditions (perspective,
  shadow, low light) were tested.

## Repetition

- Thresholds were chosen on the development split of a small authored set and
  scored once on the held-out split. That is not a large-sample guarantee.
- The classifier uses lexical and LSA evidence. It can miss a paraphrase with
  almost no shared words. It can mark two different texts in the same coarse
  topic (`english literature`) as `SAME_TOPIC`; that label is never counted as a
  repeat.
- Concept groups (`binary tree` vs `binary search tree`, `quicksort` vs
  `mergesort`, operators, numbers, negation, task verbs) are hand-written. They
  cover common cases, not every subject.

## Retrieval

- Dense retrieval is LSA (TF-IDF + SVD), not Sentence Transformers. It is a real
  dense vector space, but it does not understand synonyms as well as a trained
  sentence encoder.
- All three systems reach Recall@5 1.0 on 18 questions. That is a ceiling
  effect, not evidence that hybrid search beats keyword search.
- Cosine and BM25 scores are ranking scores, never probabilities.

## Grounded answers

- Answers are extractive and deterministic. No LLM writes an explanation.
- A question paper proves a question appeared. It does not prove an answer is
  correct. No solution or teacher answer is generated.
- Status accuracy 1.0 on 10 prompts includes 4 abstentions. That sample is tiny.

## Not implemented

- Sentence Transformers weights, cross-encoder reranking, pgvector, LLM RAG,
  practice-set generation. Reasons are recorded in the tracker as DEFER.
- No deployment was performed in this session, so no production smoke test is
  claimed. The Vercel/Render/Supabase architecture is unchanged.
