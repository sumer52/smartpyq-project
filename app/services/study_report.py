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
            "Use simple English and short sentences. Show formulas and steps where needed. "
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

def _wrap(text: str, fontsize: float, width: float) -> List[str]:
    import fitz

    words = (text or "").replace("\r", "").split()
    if not words:
        return [""]
    lines: List[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if fitz.get_text_length(candidate, fontname="helv", fontsize=fontsize) <= width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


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
    """
    import fitz

    doc = fitz.open()
    width = A4[0] - 2 * MARGIN
    page_number = 0

    def new_page():
        nonlocal page_number
        page = doc.new_page(width=A4[0], height=A4[1])
        page_number += 1
        page.insert_text((MARGIN, 40), "SmartPYQ Study Report", fontname="hebo", fontsize=9, color=(0.5, 0.5, 0.5))
        page.insert_text((A4[0] - MARGIN - 30, A4[1] - 24), f"Page {page_number}", fontname="helv", fontsize=8, color=(0.5, 0.5, 0.5))
        return page

    def write_block(page, y, text, size=BODY, bold=False, color=(0.1, 0.1, 0.1), leading=LINE):
        font = "hebo" if bold else "helv"
        for line in _wrap(text, size, width):
            if y > A4[1] - MARGIN:
                page = new_page()
                y = MARGIN
            page.insert_text((MARGIN, y), line, fontname=font, fontsize=size, color=color)
            y += leading
        return page, y

    # ---- cover page -----------------------------------------------------
    cover = new_page()
    cy = 170
    cover.insert_text((MARGIN, cy), "SmartPYQ", fontname="hebo", fontsize=13, color=(0.35, 0.35, 0.35))
    cy += 18
    for line in _wrap(title or "Study Report", 24, width):
        cover.insert_text((MARGIN, cy), line, fontname="hebo", fontsize=24, color=(0.08, 0.08, 0.08))
        cy += 28
    cy += 14
    cover.insert_text((MARGIN, cy), "AI Study Report", fontname="helv", fontsize=12, color=(0.45, 0.45, 0.45))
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
        cover.insert_text((MARGIN, cy), f"{label}: {value}", fontname="helv", fontsize=11, color=(0.2, 0.2, 0.2))
        cy += 20

    cover.insert_text(
        (MARGIN, A4[1] - 110),
        "AI-generated study help. This is not an official university answer key.",
        fontname="helv", fontsize=9, color=(0.4, 0.4, 0.4),
    )
    cover.insert_text(
        (MARGIN, A4[1] - 92),
        "Verify important facts against the source papers in the library.",
        fontname="helv", fontsize=9, color=(0.4, 0.4, 0.4),
    )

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
            size=BODY, color=(0.35, 0.35, 0.35),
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
        marks = f" ({item.get('marks')} marks)" if item.get("marks") else ""
        page, y = write_block(page, y, f"{index}. {item.get('question', '')}{marks}", size=11, bold=True, leading=16)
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
            page, y = write_block(page, y, evidence, size=9.5, color=(0.35, 0.35, 0.35))
        y += 8

    if notes:
        page, y = write_block(page, y, "Notes and limitations", size=13, bold=True, leading=18)
        for note in notes:
            page, y = write_block(page, y, f"- {note}", size=9.5, color=(0.35, 0.35, 0.35))

    buffer = io.BytesIO()
    doc.save(buffer)
    doc.close()
    return buffer.getvalue()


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

    # Drop fenced code blocks but keep their contents.
    text = re.sub(r"```[a-zA-Z0-9_+-]*\n?", "", text)
    text = text.replace("```", "")

    # Markdown links and images: keep the visible text.
    text = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)

    # Bold and italic markers.
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text, flags=re.S)
    text = re.sub(r"__(.+?)__", r"\1", text, flags=re.S)
    text = re.sub(r"(?<!\*)\*(?!\*)(\S(?:.*?\S)?)\*(?!\*)", r"\1", text, flags=re.S)
    text = re.sub(r"(?<!_)_(?!_)(\S(?:.*?\S)?)_(?!_)", r"\1", text, flags=re.S)

    # Inline code.
    text = re.sub(r"`([^`]*)`", r"\1", text)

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

    # Tidy spacing.
    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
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
