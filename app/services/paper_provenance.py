"""Recognize the project's generated demo papers without claiming authenticity."""
def is_demo_paper(paper) -> bool:
    tags = getattr(paper, "tags", None) or []
    return (
        any(str(tag).strip().casefold() in {"demo", "sample", "synthetic"} for tag in tags)
        or str(getattr(paper, "file_name", "") or "").casefold().startswith("demo_pyq_")
        or str(getattr(paper, "description", "") or "").casefold().startswith("demo previous-year question paper")
    )
