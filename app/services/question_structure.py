"""Question-paper structure extraction.

The original extractor matched one question-number style and treated the rest
of the page as loose paragraphs. Real OU papers are less tidy: Part A and Part B
with different mark schemes, sub-questions ``(a)``/``(i)``, internal ``OR``
choices where numbering restarts, and questions that continue onto the next
page. This module turns the transcribed text into ordered question records that
keep those relationships.

It is pure text processing: no OCR, no database, no network. Math stays exactly
as the transcriber wrote it (``$...$`` / LaTeX), so the review screen can show
the original wording and equations rather than a mangled plain-text version.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional

# "SECTION A", "Section - B", "PART I", "PART – II", "PART-A"
SECTION_RE = re.compile(
    r"^\s*(?P<kind>section|part)\s*[-–—:.]?\s*(?P<label>[A-Za-z]|I{1,3}V?|IV|V)\b"
    r"(?:\s*[\(\[]\s*[\dx×*=+\s]+(?:marks?|mks?)?\s*[\)\]])?\s*$",
    re.I,
)

# "1.", "1)", "Q1.", "Q. 1", "1 -" (OCR often reads a dash for a dot)
QUESTION_RE = re.compile(
    r"^\s*(?:Q(?:uestion|ues)?\.?\s*)?(?P<num>\d{1,2})\s*[\.\)\]:\-–—]\s*(?P<rest>.*)$",
    re.I,
)

# "(a) ...", "a) ...", "(iv) ...", "ii. ..."  Case-sensitive: an uppercase
# letter followed by a dot is an abbreviation ("B.Sc."), not a sub-question.
SUBLABEL_RE = re.compile(
    r"^\s*(?:\(\s*(?P<label1>[a-h]|i{1,3}|iv|v|vi{0,3}|ix|x)\s*\)"
    r"|(?P<label2>[a-h]|iv|v|vi{0,3}|ix|x)\s*[\.\)])\s*(?P<rest>\S.*)$"
)

OR_RE = re.compile(r"^\s*[\(\[]?\s*(?:or|/)\s*[\)\]]?\s*$", re.I)

MARKS_PATTERNS = [
    re.compile(r"\(\s*(?P<m>\d{1,3})\s*(?:marks?|mks?|m)\s*\)", re.I),
    re.compile(r"\[\s*(?P<m>\d{1,3})\s*(?:marks?|mks?|m)?\s*\]", re.I),
    re.compile(r"(?P<m>\d{1,3})\s*marks?\b", re.I),
]

PAGE_NOISE_RE = re.compile(
    r"^\s*(?:page\s*\d+(?:\s*(?:of|/)\s*\d+)?|turn\s*over|p\.?\s*t\.?\s*o\.?|\d{1,3})\s*$",
    re.I,
)

LATEX_RE = re.compile(
    r"\$[^$]{1,200}\$|\\\([^)]{1,200}\\\)|\\\[[^\]]{1,200}\\\]|"
    r"\\(?:frac|sqrt|int|sum|prod|lim|vec|hat|bar|begin|end|alpha|beta|gamma|"
    r"delta|theta|lambda|mu|sigma|pi|phi|omega|times|cdot|pm|leq?|geq?|neq?|"
    r"infty|partial|nabla|left|right)\b[^\n]{0,120}"
)


@dataclass
class StructuredQuestion:
    """One question or sub-question, in reading order."""

    number: str
    text: str
    section: str = ""
    marks: Optional[int] = None
    parent_number: str = ""
    sub_label: str = ""
    choice_group: str = ""
    option_label: str = ""
    latex: List[str] = field(default_factory=list)

    @property
    def is_subquestion(self) -> bool:
        return bool(self.sub_label)

    def to_dict(self) -> dict:
        return {
            "question_number": self.number,
            "question_text": self.text,
            "section": self.section,
            "marks": self.marks,
            "parent_number": self.parent_number,
            "sub_label": self.sub_label,
            "choice_group": self.choice_group,
            "option_label": self.option_label,
            "latex": self.latex,
        }


@dataclass
class StructureResult:
    questions: List[StructuredQuestion] = field(default_factory=list)
    sections: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


def normalize_label(raw: str) -> str:
    """Normalise a section label to its conventional form."""
    label = raw.strip().upper().rstrip(".")
    return label


def expand_inline_or(text: str) -> str:
    """Put internal choices on their own line.

    Papers write choices as ``... OR ...`` or ``(OR)`` on one line; the parser
    works line by line, so those separators are isolated first.
    """
    # "(OR)" and "[OR]" are unambiguous separators.
    text = re.sub(r"[\(\[]\s*or\s*[\)\]]", "\nOR\n", text, flags=re.I)
    # A bare " OR " only when another question/sub-question marker follows.
    text = re.sub(
        r"\s+OR\s+(?=(?:\(?[a-h]\)|[ivx]+[\)\.]|\d{1,2}\s*[\.\)]))",
        "\nOR\n",
        text,
        flags=re.I,
    )
    return text


def _section_name(match: re.Match) -> str:
    kind = "Section" if match.group("kind").lower() == "section" else "Part"
    return f"{kind} {normalize_label(match.group('label'))}"


def extract_marks(text: str) -> Optional[int]:
    for pattern in MARKS_PATTERNS:
        m = pattern.search(text or "")
        if m:
            try:
                value = int(m.group("m"))
            except (TypeError, ValueError):
                continue
            if 0 < value <= 200:
                return value
    return None


def extract_latex(text: str) -> List[str]:
    seen: List[str] = []
    for match in LATEX_RE.finditer(text or ""):
        snippet = match.group(0).strip()
        if snippet and snippet not in seen:
            seen.append(snippet)
    return seen


def _looks_like_new_question(rest: str) -> bool:
    """Guard against treating "2023." or "2 x 5 = 10" as question numbers."""
    stripped = rest.strip()
    if not stripped:
        return True
    # A line that is only a number/dash sequence is a part scheme, not a question.
    if re.fullmatch(r"[\d\sx×*+=.\-–—/]+", stripped):
        return False
    return True


def _join(current: StructuredQuestion, line: str) -> None:
    if not line:
        return
    if not current.text:
        current.text = line
        return
    # Hyphenated line breaks: join without a space.
    if current.text.endswith("-") and line[:1].islower():
        current.text = current.text[:-1] + line
    else:
        current.text = f"{current.text} {line}"


def parse_question_paper(text: str) -> StructureResult:
    """Parse transcribed question-paper text into ordered question records."""
    result = StructureResult()
    if not text or not text.strip():
        return result

    lines = expand_inline_or(text).splitlines()

    section = ""
    pending_or = False
    group_seq = 0
    open_groups: dict[str, str] = {}
    seen_sections: List[str] = []
    current: Optional[StructuredQuestion] = None
    last_parent: str = ""

    def note(msg: str) -> None:
        if msg not in result.warnings:
            result.warnings.append(msg)

    def attach_choice(q: StructuredQuestion, parent: str) -> None:
        """Apply a pending OR to this record and to its earlier sibling."""
        nonlocal pending_or, group_seq
        if not pending_or:
            parent_key = f"{section}|{parent}"
            if parent_key in open_groups:
                q.choice_group = open_groups[parent_key]
                q.option_label = "B"
            return
        parent_key = f"{section}|{parent}"
        group = open_groups.get(parent_key)
        if not group:
            group_seq += 1
            group = f"choice-{group_seq}"
            open_groups[parent_key] = group
        for prev in result.questions:
            if (prev.parent_number == parent and prev.section == section
                    and not prev.choice_group):
                prev.choice_group = group
                prev.option_label = "A"
        q.choice_group = group
        q.option_label = "B"
        pending_or = False

    def add_question(q: StructuredQuestion, parent: str) -> StructuredQuestion:
        attach_choice(q, parent)
        result.questions.append(q)
        return q

    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            continue
        if PAGE_NOISE_RE.match(line):
            continue

        section_match = SECTION_RE.match(line)
        if section_match:
            section = _section_name(section_match)
            if section not in seen_sections:
                seen_sections.append(section)
            current = None
            last_parent = ""
            pending_or = False
            continue

        if OR_RE.match(line):
            pending_or = True
            current = None
            continue

        # Section instructions are not question content. Without this guard a
        # missing section header made "Note: Answer the following questions"
        # join the previous question and contaminate its text.
        if re.match(r"^\s*(?:note|instructions?)\b", line, re.I):
            current = None
            continue

        q_match = QUESTION_RE.match(line)
        if q_match and _looks_like_new_question(q_match.group("rest")):
            number = q_match.group("num")
            rest = q_match.group("rest").strip()
            # "4. (a) ..." is question 4's sub-question, not its opening text.
            inline_sub = SUBLABEL_RE.match(rest)
            if inline_sub:
                label = (inline_sub.group("label1") or inline_sub.group("label2") or "").lower()
                sub_rest = inline_sub.group("rest").strip()
                display = f"{number}({label})"
                q = StructuredQuestion(
                    number=display,
                    text=sub_rest,
                    section=section,
                    marks=extract_marks(sub_rest),
                    parent_number=number,
                    sub_label=label,
                    latex=extract_latex(sub_rest),
                )
                current = add_question(q, number)
                last_parent = number
                continue
            q = StructuredQuestion(
                number=number,
                text=rest,
                section=section,
                marks=extract_marks(rest),
                parent_number=number,
                latex=extract_latex(rest),
            )
            current = add_question(q, number)
            last_parent = number
            continue

        sub_match = SUBLABEL_RE.match(line)
        if sub_match:
            label = (sub_match.group("label1") or sub_match.group("label2") or "").lower()
            rest = sub_match.group("rest").strip()
            parent = current.parent_number if current else last_parent
            display = f"{parent}({label})" if parent else f"({label})"
            q = StructuredQuestion(
                number=display,
                text=rest,
                section=section,
                marks=extract_marks(rest),
                parent_number=parent or label,
                sub_label=label,
                latex=extract_latex(rest),
            )
            current = add_question(q, parent or label)
            if parent:
                last_parent = parent
            continue

        if current is not None:
            _join(current, line)
            current.marks = current.marks or extract_marks(line)
            for snippet in extract_latex(line):
                if snippet not in current.latex:
                    current.latex.append(snippet)
        # Text before the first recognised question (university header,
        # instructions) is intentionally ignored here; metadata extraction reads
        # the full page text separately.

    result.sections = seen_sections
    if result.questions and not any(q.section for q in result.questions):
        note("no section headings found; questions are ungrouped")
    if pending_or:
        note("trailing OR without a following choice; ignored")
    if result.questions and all(q.marks is None for q in result.questions):
        note("no marks found in any question")
    return result
