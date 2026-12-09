"""SmartPYQ AI Question Intelligence modules.

Pure-Python building blocks used by the ``/api/v1/ai`` router and by the
offline evaluation scripts:

- ``extraction``   page-level document text/OCR extraction adapters
- ``segmentation`` question/subpart structure
- ``normalization`` conservative text normalisation + meaning guards
- ``repetition``   EXACT / NEAR_DUPLICATE / SAME_TOPIC / UNRELATED classification
- ``retrieval``    BM25 keyword baseline, LSA semantic index, reciprocal-rank fusion
- ``analytics``    repeat groups, distinct paper/year counts, topic coverage
- ``rag``          deterministic source-grounded summaries with abstention
- ``evaluation``   reproducible benchmark runner and metrics
- ``schemas``      request/response contracts

No module in this package writes to the database. The router reads the existing
``papers``/``questions`` tables and returns evidence; experiment results are
stored through the optional ``ai_experiment_runs`` table.
"""

__all__ = [
    "normalization",
    "segmentation",
    "repetition",
    "retrieval",
    "analytics",
    "rag",
    "evaluation",
    "schemas",
]
