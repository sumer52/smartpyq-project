# Annotation guide (repetition and search)

## Unit

Annotate a **question as printed**, not a topic and not an answer. Use the
reviewed text, not raw OCR noise.

## Labels

| Label | Rule | Counterexample |
|---|---|---|
| `EXACT` | Same words after case, quotes, punctuation, whitespace and harmless formatting changes. | `Define a binary search tree` vs `Define binary search tree` |
| `NEAR_DUPLICATE` | Different wording, but a student would prepare the same answer. No change of number, operator, requested task or named entity. | `Relationship between Swami and his grandmother` vs `Describe the relationship between Swami and his grandmother` |
| `SAME_TOPIC` | Same chapter/concept, but a materially different answer is required. | `Differentiate x^2` vs `Integrate x^2`; `Define a binary tree` vs `Define a binary search tree` |
| `UNRELATED` | No useful topic or solution relation. | `Consonant sounds` vs `Significance of the statue in Lawley Road` |

## Hard-negative checklist

Before assigning `EXACT`/`NEAR_DUPLICATE`, check:

1. Numbers and exponents (`x^2` vs `x^3`).
2. Operators (`+` vs `-`, `*` vs `/`).
3. Command verb (`define` vs `explain`, `prove` vs `state`, `differentiate` vs `integrate`).
4. Named entity (`quicksort` vs `mergesort`, `binary tree` vs `binary search tree`).
5. Negation (`is` vs `is not`).

Any difference in these makes the pair at most `SAME_TOPIC`.

## Splits

Assign a pair to `dev` or `test` before looking at model output. Keep members of
the same question family on one side. Never move a pair after seeing an error.

## Search judgments

Grade each question for a query:

- 3 = directly answers the query.
- 2 = same text/theme, useful but not the exact ask.
- 1 = weak topical relation.
- 0 = not relevant (omit from `gains`).

A query with no relevant question must be marked `out_of_corpus`.
