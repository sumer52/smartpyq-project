"""Study report building blocks.

Shared by the assistant router (direct answers and PDF) and by the durable
report job worker:

* ``write_answer`` / ``write_answers`` -> marks-aware exam answers
* ``build_report_pdf``                -> a real A4 PDF built with PyMuPDF

Nothing here invents facts. When the AI is unavailable the answer stays empty
and the PDF says so.
"""

import asyncio
import io
import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

A4 = (595, 842)  # points
MARGIN = 56
LINE = 15
BODY = 10.5

SYSTEM_PROMPT = (
    "You are the SmartPYQ AI Study Assistant for university students. "
    "Use simple English and short sentences. Use the supplied library evidence "
    "for any claim about papers, years, repetitions or counts. Never invent a "
    "paper, year or statistic. If the evidence is empty, say so. Ask only for "
    "the academic details you still need (course, semester, subject, year). "
    "When a subject has no papers in the library, do not ask for course, "
    "stream, semester, university or year details that will not help. "
    "Instead, state clearly that the library has no papers for that subject, "
    "and list the subjects the library does have. "
    "Reply in the language of the question (for example Hindi, Telugu or English). "
    "For exam answers, match the depth to the marks: about 2 marks = a short "
    "direct answer; 4 marks = about one A4 page; 8 marks = about two A4 pages "
    "with steps, an example and a conclusion. Show formulas and steps for "
    "maths. Mark AI explanations as study help, not an official answer key."
)


def context_line(context: Dict[str, Any]) -> str:
    """One readable line describing the academic context."""
    parts = []
    for key in ("university", "course", "stream", "semester", "subject", "year"):
        if context.get(key):
            parts.append(f"{key}={context[key]}")
    return ", ".join(parts) if parts else "no academic context yet"


def marks_target(marks: Optional[int]) -> str:
    """How long an answer should be for a given mark value."""
    if not marks:
        return "Give a clear answer of about half an A4 page."
    if marks <= 2:
        return "Give a short, direct answer (2 to 4 sentences)."
    if marks <= 4:
        return "Write about one A4 page: definition, key points, explanation, one example, and a short conclusion."
    if marks <= 8:
        return "Write about two A4 pages: introduction, definition, detailed explanation, steps or derivation, a worked example, and a conclusion."
    return "Write a detailed answer of about two to three A4 pages with headings, full working, and an example."


def verify_answer(question: str, answer: str, marks: Optional[int] = None) -> Dict[str, Any]:
    """Cheap, deterministic sanity checks for one generated answer.

    This is not a correctness proof. It flags the failure modes we can see
    without a second model call: empty output, no overlap with the question,
    a missing sub-question part, and an answer far too short for its marks.
    """
    flags: List[str] = []
    text = (answer or "").strip()
    if not text:
        return {"ok": False, "flags": ["empty answer"], "word_overlap": 0.0, "length": 0}

    stop = {"the", "and", "for", "with", "what", "is", "are", "of", "to", "in", "a", "an", "on", "how", "why", "explain", "define", "list", "give", "example", "examples"}
    q_words = {w for w in re.findall(r"[a-z]{3,}", (question or "").lower()) if w not in stop}
    a_words = set(re.findall(r"[a-z]{3,}", text.lower()))
    overlap = (len(q_words & a_words) / len(q_words)) if q_words else 1.0
    if overlap < 0.15:
        flags.append("answer may not match the question")

    # Sub-question parts such as (a)/(b) or (i)/(ii) must appear in the answer.
    parts = re.findall(r"\(([a-h]|i{1,3}|iv|v)\)", (question or "").lower())
    missing = [p for p in set(parts) if f"({p})" not in text.lower()]
    if missing:
        flags.append("missing sub-question part(s): " + ", ".join(sorted(missing)))

    if marks and marks >= 4 and len(text) < 350:
        flags.append("answer is short for the requested marks")

    return {
        "ok": not flags,
        "flags": flags,
        "word_overlap": round(overlap, 2),
        "length": len(text),
    }


async def write_answer(
    question: str,
    marks: Optional[int],
    context: Dict[str, Any],
    semaphore: Optional[asyncio.Semaphore] = None,
) -> Dict[str, Any]:
    """Write one exam answer. Returns an error note instead of raising."""
    from app.utils.ai import AIMessage, ai_service

    async def _run() -> Dict[str, Any]:
        prompt = (
            f"Academic context: {context_line(context)}.\n"
            f"Question: {question}\n"
            f"Marks: {marks or 'not given'}.\n"
            f"{marks_target(marks)}\n"
            "Answer in the same language as the question. Use simple words and short sentences. Show formulas and steps where needed. "
            "Do not invent facts. This is study help, not an official answer key."
        )
        try:
            response = await ai_service.chat_completion(
                [AIMessage(role="system", content=SYSTEM_PROMPT), AIMessage(role="user", content=prompt)],
                max_tokens=1600,
            )
            answer = (getattr(response, "content", "") or "").strip()
            if not answer:
                raise ValueError("empty answer")
            return {
                "question": question,
                "marks": marks,
                "answer": answer,
                "verification": verify_answer(question, answer, marks),
            }
        except Exception:
            logger.warning("answer generation failed for one question", exc_info=True)
            return {
                "question": question,
                "marks": marks,
                "answer": "",
                "error": "The AI could not write this answer. Try again.",
            }

    if semaphore is None:
        return await _run()
    async with semaphore:
        return await _run()


async def write_answers(
    questions: List[Dict[str, Any]],
    context: Dict[str, Any],
    concurrency: int = 3,
) -> List[Dict[str, Any]]:
    """Write answers for several questions, a few at a time."""
    semaphore = asyncio.Semaphore(max(1, concurrency))
    return await asyncio.gather(*[
        write_answer(item.get("question", ""), item.get("marks"), context, semaphore)
        for item in questions
    ])


# ---------------------------------------------------------------------------
# A4 PDF (PyMuPDF is already a dependency)
# ---------------------------------------------------------------------------

FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"
FONT_FILES = {
    ("latin", False): "NotoSans-Regular.ttf",
    ("latin", True): "NotoSans-Bold.ttf",
    ("devanagari", False): "NotoSansDevanagari-Regular.ttf",
    ("devanagari", True): "NotoSansDevanagari-Bold.ttf",
    ("telugu", False): "NotoSansTelugu-Regular.ttf",
    ("telugu", True): "NotoSansTelugu-Bold.ttf",
}
_FONT_CACHE: Dict[tuple, Any] = {}
_JOINERS = "\u200c\u200d"


def _load_font(script: str, bold: bool):
    """Load a bundled Noto font. Fall back to a built-in font if it is missing."""
    import fitz

    key = (script, bold)
    if key not in _FONT_CACHE:
        path = FONT_DIR / FONT_FILES[key]
        if path.exists():
            _FONT_CACHE[key] = fitz.Font(fontfile=str(path))
        elif script == "latin":
            _FONT_CACHE[key] = fitz.Font("hebo" if bold else "helv")
        else:
            _FONT_CACHE[key] = _FONT_CACHE.get(("latin", bold)) or fitz.Font("hebo" if bold else "helv")
    return _FONT_CACHE[key]


def _script_of(char: str, current: Optional[str] = None) -> str:
    if char in _JOINERS and current:
        return current
    code = ord(char)
    if 0x0900 <= code <= 0x097F:
        return "devanagari"
    if 0x0C00 <= code <= 0x0C7F:
        return "telugu"
    return "latin"


def _runs(text: str, bold: bool = False) -> List[tuple]:
    """Split text into (font, part) runs so each script gets a font that has its glyphs."""
    runs: List[tuple] = []
    buffer = ""
    script: Optional[str] = None
    for char in text:
        char_script = _script_of(char, script)
        if script is not None and char_script != script and buffer:
            runs.append((_load_font(script, bold), buffer))
            buffer = ""
        script = char_script
        buffer += char
    if buffer:
        runs.append((_load_font(script or "latin", bold), buffer))
    return runs


def _runs_width(runs: List[tuple], size: float) -> float:
    return sum(font.text_length(part, fontsize=size) for font, part in runs)


def _text_width(text: str, size: float, bold: bool = False) -> float:
    return _runs_width(_runs(text, bold), size)


def _wrap_line(text: str, size: float, width: float, bold: bool = False) -> List[str]:
    """Wrap one physical line to the page width. Long words are hard-broken."""
    if not text.strip():
        return [""]
    words = [w for w in text.split(" ") if w]
    lines: List[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip() if current else word
        if _text_width(candidate, size, bold) <= width:
            current = candidate
            continue
        if current:
            lines.append(current)
            current = ""
        if _text_width(word, size, bold) <= width:
            current = word
            continue
        # Hard-break a token that is wider than the text column.
        piece = ""
        for char in word:
            if piece and _text_width(piece + char, size, bold) > width:
                lines.append(piece)
                piece = ""
            piece += char
        current = piece
    if current:
        lines.append(current)
    return lines or [""]


def _wrap(text: str, fontsize: float, width: float, bold: bool = False) -> List[str]:
    return _wrap_line((text or "").replace("\r", " ").replace("\n", " "), fontsize, width, bold)


def _layout(text: Any, size: float, width: float, bold: bool = False) -> List[tuple]:
    """Lay out multi-line text. Returns (indent, line) pairs.

    Blank lines are kept as spacing. Leading spaces are kept so code samples
    and list indentation stay readable on paper.
    """
    out: List[tuple] = []
    raw = "" if text is None else str(text).replace("\r", "")
    for raw_line in raw.split("\n"):
        if not raw_line.strip():
            out.append((0, ""))
            continue
        lead = len(raw_line) - len(raw_line.lstrip(" "))
        indent = " " * min(lead, 16)
        indent_width = _text_width(indent, size, bold)
        for wrapped in _wrap_line(raw_line.strip(), size, max(40.0, width - indent_width), bold):
            if wrapped:
                out.append((lead and len(indent), wrapped))
            else:
                out.append((0, ""))
    return out or [(0, "")]


def build_report_pdf(
    title: str,
    context: Dict[str, Any],
    questions: List[Dict[str, Any]],
    notes: Optional[List[str]] = None,
    mode: str = "answers",
    sections: Optional[List[str]] = None,
) -> bytes:
    """Build a real A4 PDF.

    ``mode``: ``answers`` (questions + answers), ``questions`` (questions
    only), or ``analysis`` (previous-year evidence, no answers). ``sections``
    limits the report to matching section labels (e.g. ["A"], ["Part B"]).

    Text is drawn with bundled Noto Sans fonts (Latin, Devanagari, Telugu) via
    TextWriter, so Hindi and Telugu answers stay readable and searchable.
    """
    import fitz

    doc = fitz.open()
    width = A4[0] - 2 * MARGIN
    state: Dict[str, Any] = {"page": None, "tw": None, "color": None, "number": 0}
    body_color = (0.1, 0.1, 0.1)
    muted = (0.38, 0.38, 0.38)
    footer_y = A4[1] - 24

    def flush():
        if state["tw"] is not None and state["page"] is not None:
            state["tw"].write_text(state["page"], color=state["color"] or body_color)
        state["tw"] = None

    def draw(x: float, y: float, text: str, size: float, bold: bool = False, color=body_color):
        if not text:
            return x
        if state["tw"] is None or state["color"] != color:
            flush()
            state["tw"] = fitz.TextWriter(state["page"].rect)
            state["color"] = color
        tw = state["tw"]
        cursor = x
        for font, part in _runs(text, bold):
            if not part:
                continue
            tw.append((cursor, y), part, font=font, fontsize=size)
            cursor += font.text_length(part, fontsize=size)
        return cursor

    def new_page():
        flush()
        page = doc.new_page(width=A4[0], height=A4[1])
        state["page"] = page
        state["number"] += 1
        draw(MARGIN, 40, "SmartPYQ Study Report", 9, bold=True, color=(0.5, 0.5, 0.5))
        draw(A4[0] - MARGIN - 36, footer_y, f"Page {state['number']}", 8, color=(0.5, 0.5, 0.5))
        return page

    def write_block(page, y, text, size=BODY, bold=False, color=body_color, leading=LINE):
        for indent, line in _layout(text, size, width, bold):
            if y > A4[1] - MARGIN:
                page = new_page()
                y = MARGIN + 14
            if line:
                draw(MARGIN + _text_width(" " * indent, size, bold), y, line, size, bold=bold, color=color)
            y += leading
        return page, y

    # ---- cover page -----------------------------------------------------
    new_page()
    cy = 164
    draw(MARGIN, cy, "SmartPYQ", 13, bold=True, color=(0.35, 0.35, 0.35))
    cy += 36
    for line in _wrap_line((title or "Study Report").strip() or "Study Report", 24, width, bold=True):
        draw(MARGIN, cy, line, 24, bold=True, color=(0.08, 0.08, 0.08))
        cy += 34
    cy += 14
    draw(MARGIN, cy, "AI Study Report", 12, color=(0.45, 0.45, 0.45))
    cy += 44

    facts = [
        ("University", context.get("university")),
        ("Course / stream", context.get("course") or context.get("stream")),
        ("Semester", context.get("semester")),
        ("Subject", context.get("subject")),
        ("Exam year", context.get("year")),
        ("Report type", {"answers": "Questions with answers", "questions": "Questions only", "analysis": "Previous-year analysis"}.get(mode, mode)),
        ("Questions", len(questions)),
    ]
    for label, value in facts:
        if value in (None, ""):
            continue
        for offset, line in enumerate(_wrap_line(f"{label}: {value}", 11, width)):
            draw(MARGIN, cy, line, 11, color=(0.2, 0.2, 0.2))
            cy += 18
    draw(MARGIN, A4[1] - 110, "AI-generated study help. This is not an official university answer key.", 9, color=(0.4, 0.4, 0.4))
    draw(MARGIN, A4[1] - 92, "Verify important facts against the source papers in the library.", 9, color=(0.4, 0.4, 0.4))

    # ---- content --------------------------------------------------------
    selected = [
        q for q in questions
        if not sections or any(
            s.strip().lower() in (q.get("section") or "").lower() for s in sections if s.strip()
        )
    ]

    page = new_page()
    y = MARGIN + 10
    heading = {
        "answers": "Questions and answers",
        "questions": "Questions",
        "analysis": "Previous-year analysis",
    }.get(mode, "Questions and answers")
    page, y = write_block(page, y, heading, size=16, bold=True, leading=22)
    if mode == "analysis":
        y += 4
        page, y = write_block(
            page, y,
            "Repeated questions with their source years. Historical frequency does not predict a future exam question.",
            size=BODY, color=muted,
        )
    y += 8
    if not selected:
        page, y = write_block(page, y, "No questions were selected for this report.", size=10.5)

    last_section = None
    for index, item in enumerate(selected, start=1):
        section = (item.get("section") or "").strip()
        if section and section.lower() != (last_section or "").lower():
            page, y = write_block(page, y, f"Section {section}", size=12, bold=True, leading=18)
            last_section = section
        question_text = str(item.get("question", "") or "").rstrip()
        marks = f" ({item.get('marks')} marks)" if item.get("marks") else ""
        if marks and re.search(r"\(\s*\d+(?:\.\d+)?\s*marks?\s*\)\s*$", question_text, re.I):
            # Library questions often store "(4 marks)" inside the question text.
            marks = ""
        page, y = write_block(page, y, f"{index}. {question_text}{marks}", size=11, bold=True, leading=16)
        if mode == "answers":
            if item.get("answer"):
                cleaned = clean_answer_text(item["answer"])
                page, y = write_block(page, y, cleaned if cleaned else item["answer"], size=BODY, leading=LINE)
            else:
                page, y = write_block(page, y, "Answer not generated in this session.", size=BODY, color=(0.45, 0.45, 0.45))
        elif mode == "analysis":
            years = item.get("years") or []
            evidence = f"Seen in {item.get('distinct_papers', '?')} papers"
            if years:
                evidence += ": years " + ", ".join(str(y) for y in years)
            page, y = write_block(page, y, evidence, size=9.5, color=muted)
        y += 8

    if notes:
        page, y = write_block(page, y, "Notes and limitations", size=13, bold=True, leading=18)
        for note in notes:
            page, y = write_block(page, y, f"- {note}", size=9.5, color=muted)

    flush()
    buffer = io.BytesIO()
    doc.save(buffer)
    doc.close()
    return buffer.getvalue()


def _convert_markdown_tables(text: str) -> str:
    """Turn markdown table rows into one readable bullet per row.

    The PDF draws plain text without table borders, so a raw ``| a | b |`` grid
    reads badly on paper. Header cells become labels ("Feature: Indexing;
    Hashing: ..."). Tables without a header separator line are left alone.
    """
    lines = text.split("\n")
    separator = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)+\|?\s*$")
    plain_header = {"#", "no", "no.", "s.no", "s. no", "s.no.", "sr", "sr.", "sr.no"}

    def is_row(line: str) -> bool:
        stripped = line.strip()
        return stripped.startswith("|") and stripped.endswith("|") and stripped.count("|") >= 2

    def cells(line: str) -> List[str]:
        return [cell.strip() for cell in line.strip().strip("|").split("|")]

    out: List[str] = []
    index = 0
    while index < len(lines):
        if is_row(lines[index]) and index + 1 < len(lines) and separator.match(lines[index + 1]):
            header = cells(lines[index])
            index += 2
            rows: List[List[str]] = []
            while index < len(lines) and is_row(lines[index]):
                rows.append(cells(lines[index]))
                index += 1
            for row in rows:
                parts: List[str] = []
                for column, cell in enumerate(row):
                    if not cell:
                        continue
                    label = header[column] if column < len(header) else ""
                    if label and label.lower() not in plain_header and label != cell:
                        parts.append(f"{label}: {cell}")
                    else:
                        parts.append(cell)
                if parts:
                    out.append("• " + "; ".join(parts))
            out.append("")
            continue
        out.append(lines[index])
        index += 1
    return "\n".join(out)


_CODE_FENCE_RE = re.compile(r"```[A-Za-z0-9_+.\-]*[ \t]*\n?(.*?)```", re.S)


def _protect_code(text: str) -> tuple:
    """Park fenced code blocks behind tokens so prose cleanup cannot touch them.

    Code keeps its indentation and its own characters (``*ptr``, ``*args``,
    ``a * b``, braces, backslashes). Tabs become four spaces so indentation
    survives the PDF layout.
    """
    blocks: List[str] = []

    def keep(match: "re.Match[str]") -> str:
        body = (match.group(1) or "").replace("\r", "")
        lines = [line.rstrip().replace("\t", "    ") for line in body.split("\n")]
        while lines and not lines[0].strip():
            lines.pop(0)
        while lines and not lines[-1].strip():
            lines.pop()
        blocks.append("\n".join(lines))
        return f"\n@@CODEBLOCK{len(blocks) - 1}@@\n"

    protected = _CODE_FENCE_RE.sub(keep, text)
    # An unclosed fence marker must not reach the page.
    protected = protected.replace("```", "")
    return protected, blocks


def _protect_inline_code(text: str) -> tuple:
    """Park `inline code` behind tokens so `*ptr` or `a_b` inside it stays exact."""
    spans: List[str] = []

    def keep(match: "re.Match[str]") -> str:
        spans.append(match.group(1))
        return f"@@INLINECODE{len(spans) - 1}@@"

    return re.sub(r"`([^`\n]*)`", keep, text), spans


def _strip_stray_asterisks(text: str) -> str:
    """Remove markdown asterisks the model left stuck to a word.

    Examples fixed: "Let *n be ...", "there are n* elements".
    Kept on purpose: "a * b", "2*x", "O(n*log n)" and anything inside code
    (code is protected before this runs).
    """
    text = re.sub(r"(^|[\s(\[{'" + '"' + r"“‘])\*(?=[A-Za-z0-9])", r"\1", text, flags=re.M)
    text = re.sub(r"(?<=[A-Za-z0-9])\*(?=$|[\s.,;:)!?\]}" + '"' + r"”’])", "", text, flags=re.M)
    return text


def clean_answer_text(text: Any) -> str:
    """Remove markdown and LaTeX markup so an answer reads well on paper.

    The PDF renderer is plain text, so bold markers, math delimiters and
    backslash commands are turned into readable words and symbols.
    """
    if text is None:
        return ""
    text = str(text)
    if not text.strip():
        return ""

    # Park fenced code and inline code so the prose cleanup below leaves them exact.
    text, code_blocks = _protect_code(text)
    text, inline_code = _protect_inline_code(text)

    # Markdown links and images: keep the visible text.
    text = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)

    # Bold and italic markers.
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text, flags=re.S)
    text = re.sub(r"__(.+?)__", r"\1", text, flags=re.S)
    # Single-asterisk italics only inside one line and away from maths/code such
    # as 2*x or O(n*log n), where the two stars belong to different expressions.
    text = re.sub(r"(?<![\w*])\*(?![*\s])([^*\n]+?)(?<![\s*])\*(?![\w*])", r"\1", text)
    text = re.sub(r"(?<!_)_(?!_)(\S(?:.*?\S)?)_(?!_)", r"\1", text, flags=re.S)

    # Inline code is parked; only an unmatched stray backtick is removed here.
    text = text.replace("`", "")

    # Markdown tables become bullet rows (the PDF has no table grid).
    text = _convert_markdown_tables(text)

    # Headings and horizontal rules.
    text = re.sub(r"(?m)^#{1,6}\s*", "", text)
    text = re.sub(r"(?m)^\s*[-*_]{3,}\s*$", "", text)

    # Bullet markers become a plain bullet glyph.
    text = re.sub(r"(?m)^\s*[-*+]\s+", "• ", text)

    # LaTeX delimiters: keep the inner text.
    text = text.replace("\\(", "").replace("\\)", "")
    text = text.replace("\\[", "").replace("\\]", "")
    text = re.sub(r"\$\$(.+?)\$\$", r"\1", text, flags=re.S)
    text = re.sub(r"\$(.+?)\$", r"\1", text, flags=re.S)

    # Common LaTeX commands to readable form.
    latex_symbols = {
        "\\cdot": "·", "\\times": "×", "\\div": "÷", "\\pm": "±",
        "\\leq": "≤", "\\geq": "≥", "\\neq": "≠", "\\approx": "≈",
        "\\theta": "θ", "\\alpha": "α", "\\beta": "β", "\\gamma": "γ",
        "\\delta": "δ", "\\pi": "π", "\\sigma": "σ", "\\lambda": "λ",
        "\\mu": "μ", "\\rho": "ρ", "\\omega": "ω", "\\infty": "∞",
        "\\sum": "Σ", "\\int": "∫", "\\partial": "∂",
        "\\propto": "∝", "\\Rightarrow": "⇒", "\\rightarrow": "→", "\\to": "→",
        "\\leftarrow": "←", "\\equiv": "≡", "\\ldots": "...", "\\dots": "...",
        "\\quad": " ", "\\qquad": " ", "\\,": " ", "\\;": " ", "\\:": " ", "\\!": "",
    }
    for command, symbol in latex_symbols.items():
        text = text.replace(command, symbol)

    text = re.sub(r"\\frac\{([^{}]*)\}\{([^{}]*)\}", r"(\1)/(\2)", text)
    text = re.sub(r"\\sqrt\{([^{}]*)\}", r"sqrt(\1)", text)
    text = re.sub(r"\\sqrt\(([^()]*)\)", r"sqrt(\1)", text)

    # Remove any remaining backslash before a command name.
    text = re.sub(r"\\([A-Za-z]+)", r"\1", text)

    # Drop leftover braces.
    text = text.replace("{", "").replace("}", "")

    # Stray asterisks stuck to words ("Let *n be", "n* items").
    text = _strip_stray_asterisks(text)

    # Tidy spacing.
    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)

    # Put parked inline code and fenced code back, untouched.
    for index, span in enumerate(inline_code):
        text = text.replace(f"@@INLINECODE{index}@@", span)
    for index, block in enumerate(code_blocks):
        text = text.replace(f"@@CODEBLOCK{index}@@", block)
    return text.strip()


clean_answer_for_pdf = clean_answer_text
clean_markdown = clean_answer_text
strip_markdown = clean_answer_text
clean_text = clean_answer_text
clean_answer = clean_answer_text
sanitize_answer_text = clean_answer_text
prepare_answer_for_pdf = clean_answer_text


def report_filename(title: str) -> str:
    """A safe download filename for a report title."""
    return (re.sub(r"[^A-Za-z0-9_-]+", "_", title or "")[:60] or "smartpyq_report") + ".pdf"
