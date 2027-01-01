"""Generated demo papers for every stream/subject/year slot in the taxonomy.

Scope (user decision 2027-01-01): all streams (B.Sc, B.Com, BCA, BBA), all
specializations, all semesters, all subjects, last five exam years in the
product's year range (pyqData pyqYears 2019-2027 -> 2023-2027), clearly
labelled demo.

Honesty rules enforced here:
- Title/description/tags/PDF all say "Demo paper — sample format only, not a
  real Osmania University paper".
- Content is placeholder exam-format text only. No invented subject
  questions, no marks/duration/syllabus claims, no university letterhead.
- No Question rows are ever created for catalog demo papers, so they cannot
  feed repeated-question or AI evidence.
- The PDF is generated on download (no thousands of stored files).
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from app.services.paper_provenance import DEMO_CATALOG_TAG, DEMO_NOTICE

_TAXONOMY_PATH = Path(__file__).resolve().parent.parent / "data" / "demo_taxonomy.json"

# Last five exam years present in the product's existing year range
# (smartpyq-frontend/src/data/pyqData.js pyqYears = 2019..2027).
DEMO_YEARS = (2023, 2024, 2025, 2026, 2027)

UNIVERSITY_LABEL = "Osmania University (demo slot — not a real paper)"


def load_taxonomy() -> dict:
    return json.loads(_TAXONOMY_PATH.read_text(encoding="utf-8"))


@dataclass(frozen=True)
class DemoSlot:
    stream: str
    specialization: str
    semester: str
    subject: str
    year: int

    @property
    def key(self) -> str:
        """Stable demo key: re-running the seed can never duplicate a slot."""
        raw = "|".join(
            [self.stream, self.specialization, self.semester, self.subject, str(self.year)]
        ).casefold()
        return "demo-catalog:v1:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]

    @property
    def checksum(self) -> str:
        return hashlib.sha256(self.key.encode("utf-8")).hexdigest()

    @property
    def semester_label(self) -> str:
        match = re.fullmatch(r"sem(\d+)", self.semester)
        return f"Semester {match.group(1)}" if match else self.semester

    @property
    def title(self) -> str:
        return (
            f"Demo paper — {self.subject} ({self.stream} {self.specialization}, "
            f"{self.semester_label}, {self.year} slot) — sample format only, "
            "not a real Osmania University paper"
        )

    @property
    def description(self) -> str:
        return (
            f"{DEMO_NOTICE} This placeholder shows the sample format for "
            f"{self.subject} ({self.stream} {self.specialization}, "
            f"{self.semester_label}, {self.year} slot) until a real paper is "
            "contributed and approved. It contains no real exam questions."
        )

    @property
    def tags(self) -> list:
        return ["demo", DEMO_CATALOG_TAG, "sample-format-only", self.key]

    @property
    def file_name(self) -> str:
        slug = re.sub(r"[^a-z0-9]+", "-", self.subject.casefold()).strip("-")
        return f"demo-paper-{slug}-{self.year}.pdf"

    @property
    def placeholder_text(self) -> str:
        return "\n".join(
            [
                DEMO_NOTICE,
                "",
                f"Subject slot: {self.subject}",
                f"Course slot: {self.stream} {self.specialization}, {self.semester_label}",
                f"Year slot: {self.year}",
                "",
                "This is a sample-format placeholder. It is not a real",
                "Osmania University question paper and contains no real",
                "exam questions, marks, duration or syllabus information.",
                "",
                "Section A — short-answer format (placeholder)",
                "Sample instruction text only. Real questions will appear",
                "here when a genuine paper for this slot is contributed",
                "and approved.",
                "",
                "Section B — long-answer format (placeholder)",
                "Sample instruction text only. Real questions will appear",
                "here when a genuine paper for this slot is contributed",
                "and approved.",
                "",
                DEMO_NOTICE,
            ]
        )


def iter_demo_slots(years=DEMO_YEARS):
    """Every stream x specialization x semester x subject x year slot."""
    taxonomy = load_taxonomy()
    for stream in taxonomy["streams"]:
        for spec in stream["specializations"]:
            for semester, subjects in spec["semesters"].items():
                for subject in subjects:
                    for year in years:
                        yield DemoSlot(
                            stream=stream["name"],
                            specialization=spec["name"],
                            semester=semester,
                            subject=subject,
                            year=int(year),
                        )


def taxonomy_counts(years=DEMO_YEARS) -> dict:
    taxonomy = load_taxonomy()
    per_stream = {}
    subject_slots = 0
    for stream in taxonomy["streams"]:
        count = sum(
            len(subjects)
            for spec in stream["specializations"]
            for subjects in spec["semesters"].values()
        )
        per_stream[stream["name"]] = {
            "subject_slots": count,
            "demo_papers": count * len(years),
        }
        subject_slots += count
    return {
        "streams": len(taxonomy["streams"]),
        "specializations": sum(
            len(stream["specializations"]) for stream in taxonomy["streams"]
        ),
        "subject_slots": subject_slots,
        "years": list(years),
        "demo_papers": subject_slots * len(years),
        "per_stream": per_stream,
    }


def build_demo_pdf_bytes(slot: DemoSlot) -> bytes:
    """One-page, clearly-labelled demo PDF generated on download."""
    import fitz  # PyMuPDF, already a backend dependency

    doc = fitz.open()
    page = doc.new_page()
    y = 56
    for line, size, font in [
        ("DEMO PAPER", 20, "hebo"),
        (DEMO_NOTICE, 11, "hebo"),
        ("", 11, "helv"),
        (f"Subject slot: {slot.subject}", 12, "helv"),
        (f"Course slot: {slot.stream} {slot.specialization}, {slot.semester_label}", 12, "helv"),
        (f"Year slot: {slot.year}", 12, "helv"),
        ("", 11, "helv"),
        ("This is a sample-format placeholder. It is not a real Osmania", 11, "helv"),
        ("University question paper and contains no real exam questions,", 11, "helv"),
        ("marks, duration or syllabus information.", 11, "helv"),
        ("", 11, "helv"),
        ("Section A - short-answer format (placeholder)", 12, "hebo"),
        ("Sample instruction text only. Real questions will appear here", 11, "helv"),
        ("when a genuine paper for this slot is contributed and approved.", 11, "helv"),
        ("", 11, "helv"),
        ("Section B - long-answer format (placeholder)", 12, "hebo"),
        ("Sample instruction text only. Real questions will appear here", 11, "helv"),
        ("when a genuine paper for this slot is contributed and approved.", 11, "helv"),
        ("", 11, "helv"),
        (DEMO_NOTICE, 11, "hebo"),
    ]:
        if line:
            page.insert_text((56, y), line, fontsize=size, fontname=font)
        y += size + 8
    doc.set_metadata(
        {
            "title": slot.title,
            "subject": DEMO_NOTICE,
            "keywords": "demo, sample format only, not a real paper",
        }
    )
    return doc.tobytes()
