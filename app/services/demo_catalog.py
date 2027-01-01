"""Generated demo papers for every stream/subject/year slot in the taxonomy.

Scope (user decision 2027-01-01): all streams (B.Sc, B.Com, BCA, BBA), all
specializations, all semesters, all subjects, last five exam years in the
product's year range (pyqData pyqYears 2019-2027 -> 2023-2027), clearly
labelled demo.

Honesty rules enforced here:
- Titles read like normal subject papers; labelling is one small "Sample"
  tag in the UI plus one small sample notice in the description/PDF
  (user 2027-01-01 asked to drop repeated big "Demo paper" mentions).
  API is_demo/demo_notice and internal demo tags remain, counts stay split
  real/sample, and sample papers are never presented as authentic PYQs.
- Content follows the Osmania University pattern for ALL streams
  (app/services/exam_pattern.py): Part A 8 given / answer any 5 x 4 = 20,
  Part B 10 given / answer 5 x 12 = 60, total answer 10 / 80 marks, with
  the note that the exact structure may vary by subject/regulation.
  Question slots are honest unit/type placeholders — no invented subject
  questions, no duration/syllabus claims.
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

from app.services.exam_pattern import pattern_summary, sample_paper_lines
from app.services.paper_provenance import DEMO_CATALOG_TAG, DEMO_NOTICE

_TAXONOMY_PATH = Path(__file__).resolve().parent.parent / "data" / "demo_taxonomy.json"

# Last five exam years present in the product's existing year range
# (smartpyq-frontend/src/data/pyqData.js pyqYears = 2019..2027).
DEMO_YEARS = (2023, 2024, 2025, 2026, 2027)

UNIVERSITY_LABEL = "Osmania University (sample)"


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
        # Normal subject-paper title; the small "Sample" tag in the UI
        # (and demo_notice in the API) carries the honesty label.
        return (
            f"{self.subject} ({self.stream} {self.specialization}, "
            f"{self.semester_label}, {self.year})"
        )

    @property
    def description(self) -> str:
        return (
            f"{DEMO_NOTICE} {pattern_summary()} "
            "Question slots are placeholders by unit and type until a real "
            "paper for this slot is contributed and approved; the exact "
            "pattern may vary by subject and regulation."
        )

    @property
    def tags(self) -> list:
        return ["demo", DEMO_CATALOG_TAG, "sample-format-only", self.key]

    @property
    def file_name(self) -> str:
        slug = re.sub(r"[^a-z0-9]+", "-", self.subject.casefold()).strip("-")
        return f"sample-paper-{slug}-{self.year}.pdf"

    @property
    def placeholder_text(self) -> str:
        return chr(10).join(
            sample_paper_lines(
                subject=self.subject,
                stream=self.stream,
                specialization=self.specialization,
                semester_label=self.semester_label,
                year=self.year,
            )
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
    """Sample-pattern PDF generated on download (OU pattern, all streams).

    Header + instructions + Part A/B placeholder slots, with one small
    sample notice near the top instead of repeated big demo banners.
    """
    import fitz  # PyMuPDF, already a backend dependency

    doc = fitz.open()
    page = doc.new_page()
    y = 52
    lines = sample_paper_lines(
        subject=slot.subject,
        stream=slot.stream,
        specialization=slot.specialization,
        semester_label=slot.semester_label,
        year=slot.year,
    )
    import textwrap

    wrapped = []
    for line in lines:
        wrapped.extend(textwrap.wrap(line, width=92) or [""])
    lines = wrapped
    for i, line in enumerate(lines):
        if y > 800:
            page = doc.new_page()
            y = 52
        if line:
            size, font = 10.5, "helv"
            if i == 0:
                size, font = 16, "hebo"
            elif line.startswith("PART ") or line == "Instructions:":
                size, font = 12, "hebo"
            elif line == DEMO_NOTICE:
                size, font = 9.5, "hebo"
            page.insert_text((52, y), line, fontsize=size, fontname=font)
        y += 15 if line else 8
    doc.set_metadata(
        {
            "title": slot.title,
            "subject": DEMO_NOTICE,
            "keywords": "sample paper, not a real paper, Osmania University pattern",
        }
    )
    return doc.tobytes()
