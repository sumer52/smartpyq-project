"""Recognize the project's generated demo papers without claiming authenticity.

Demo papers exist so every subject/year slot in the library can be browsed
before a real paper is contributed. They must never look like genuine
Osmania University papers: every surface (title, description, tags, API
``is_demo``, UI badge, detail notice, download/PDF) carries the demo label,
real papers always rank before them, and they are never counted as approved
real papers.
"""

# One small, honest notice (user asked to drop repeated big "Demo paper"
# labelling, 2027-01-01; compromise: a small "Sample" tag + this notice).
# API fields stay is_demo/demo_notice so honesty is machine-readable.
DEMO_NOTICE = "Sample paper — not a real Osmania University paper."
SAMPLE_NOTICE = DEMO_NOTICE
DEMO_TAGS = {"demo", "sample", "synthetic", "demo-catalog"}
DEMO_CATALOG_TAG = "demo-catalog"


def _tags(paper) -> list:
    tags = getattr(paper, "tags", None) or []
    return [str(tag).strip().casefold() for tag in tags]


def is_demo_paper(paper) -> bool:
    if paper is None:
        return False
    return (
        any(tag in DEMO_TAGS for tag in _tags(paper))
        or str(getattr(paper, "file_name", "") or "").casefold().startswith("demo_pyq_")
        or str(getattr(paper, "file_name", "") or "").casefold().startswith("demo-paper-")
        or str(getattr(paper, "file_name", "") or "").casefold().startswith("sample-paper-")
        or str(getattr(paper, "file_name", "") or "").casefold().startswith("sample_pyq_")
        or str(getattr(paper, "title", "") or "").casefold().startswith("demo paper")
        or str(getattr(paper, "description", "") or "").casefold().startswith("demo paper")
        or str(getattr(paper, "description", "") or "").casefold().startswith(
            "demo previous-year question paper"
        )
        or str(getattr(paper, "description", "") or "").casefold().startswith(
            "sample paper"
        )
    )


def is_demo_catalog_paper(paper) -> bool:
    """True only for the generated all-subjects demo catalog rows.

    These carry placeholder format text only (no questions), are generated
    as a PDF on download, and are removable in one operation by tag. The
    three legacy Computer Science demo papers are demo but not catalog rows.
    """
    if paper is None:
        return False
    return DEMO_CATALOG_TAG in _tags(paper)


def demo_sql_condition(model):
    """SQL condition matching is_demo_paper() for ordering/count queries.

    Tags are stored as JSON; casting to text works on PostgreSQL (json) and
    SQLite (text) alike. The title/description/file_name prefixes mirror the
    Python checks so legacy rows without tags still sort/count as demo.
    """
    from sqlalchemy import String, cast, func, or_

    tags_text = func.lower(cast(model.tags, String))
    return or_(
        tags_text.like('%"demo"%'),
        tags_text.like('%"sample"%'),
        tags_text.like('%"synthetic"%'),
        tags_text.like('%"demo-catalog"%'),
        func.lower(func.coalesce(model.title, "")).like("demo paper%"),
        func.lower(func.coalesce(model.description, "")).like("demo paper%"),
        func.lower(func.coalesce(model.description, "")).like(
            "demo previous-year question paper%"
        ),
        func.lower(func.coalesce(model.file_name, "")).like("demo_pyq_%"),
        func.lower(func.coalesce(model.file_name, "")).like("demo-paper-%"),
        func.lower(func.coalesce(model.file_name, "")).like("sample-paper-%"),
        func.lower(func.coalesce(model.file_name, "")).like("sample_pyq_%"),
        func.lower(func.coalesce(model.description, "")).like("sample paper%"),
    )


def real_first_order(model):
    """ORDER BY term putting real papers before demo papers (0 before 1)."""
    from sqlalchemy import case

    return case((demo_sql_condition(model), 1), else_=0)


def demo_catalog_sql_condition(model):
    """SQL condition matching only generated demo-catalog rows."""
    from sqlalchemy import String, cast, func

    return func.lower(cast(model.tags, String)).like('%"demo-catalog"%')
