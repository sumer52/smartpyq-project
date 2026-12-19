"""Live PDF audit: generate sample study PDFs and check their rendered pages.

Needs the backend running on 127.0.0.1:8000 with a real AI key, and fitz (PyMuPDF).

    .venv/Scripts/python.exe scripts/pdf_audit.py

Outputs:
  reports/pdf_samples/*.pdf          the generated PDFs
  reports/pdf_samples/pages/*.png    rendered page images for visual review
  reports/pdf_audit_results.json/.md pass/fail evidence
"""

from __future__ import annotations

import json
import re
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import fitz
import httpx

BASE = "http://127.0.0.1:8000"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
OUT = Path("reports/pdf_samples")
PAGES = OUT / "pages"
DB_PATH = Path("smartpyq.db")
A4_W, A4_H, MARGIN = 595, 842, 56

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DEVANAGARI = re.compile(r"[\u0900-\u097F]")
TELUGU = re.compile(r"[\u0C00-\u0C7F]")


def db_all(query: str) -> List[tuple]:
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    try:
        return conn.execute(query).fetchall()
    finally:
        conn.close()


DBMS_QUESTIONS = [r[0] for r in db_all(
    "select distinct question_text from questions where paper_id = 10 order by id"
)]
REPEAT_GROUPS = db_all(
    "select representative_text, subject, frequency from question_groups where subject = 'Computer Science' order by frequency desc limit 8"
)


def sample_defs() -> List[Dict[str, Any]]:
    cs = {"subject": "Computer Science", "course": "B.Sc", "semester": "sem5", "university": "Osmania University"}
    return [
        {
            "id": 1, "slug": "01_dbms_4mark", "via": "http",
            "title": "DBMS - Define DBMS and its advantages",
            "context": cs,
            "questions": [{"question": "Define DBMS and list its advantages.", "marks": 4}],
            "mode": "answers",
            "expect_all": ["database management", "advantages"],
            "expect_any": [],
        },
        {
            "id": 2, "slug": "02_normalization_8mark", "via": "http",
            "title": "DBMS - Normalization and normal forms",
            "context": cs,
            "questions": [{"question": "Discuss the concept of normalization and the various normal forms in a database.", "marks": 8}],
            "mode": "answers",
            "expect_any": ["normal", "1nf", "first normal form"],
            "expect_all": [],
        },
        {
            "id": 3, "slug": "03_acid_8mark", "via": "http",
            "title": "DBMS - Transaction and ACID properties",
            "context": cs,
            "questions": [{"question": "What is a transaction? Explain ACID properties with examples.", "marks": 8}],
            "mode": "answers",
            "expect_all": ["atomicity", "consistency", "isolation", "durability"],
            "expect_any": [],
        },
        {
            "id": 4, "slug": "04_quadratic_math_4mark", "via": "http",
            "title": "Mathematics - Quadratic equations (worked steps)",
            "context": {"subject": "Mathematics", "semester": "sem1"},
            "questions": [{"question": "Find the roots of x^2 - 7x + 12 = 0 and show each step.", "marks": 4}],
            "mode": "answers",
            "expect_any": ["x = 3", "x=3", "3 and 4", "4 and 3", "(x - 3)", "x - 3"],
            "expect_all": [],
        },
        {
            "id": 5, "slug": "05_statistics_4mark", "via": "http",
            "title": "Statistics - Mean, median and mode",
            "context": {"subject": "Statistics", "semester": "sem2"},
            "questions": [{"question": "Find the mean, median and mode of 2, 4, 4, 6, 9 and explain each.", "marks": 4}],
            "mode": "answers",
            "expect_all": ["mean", "median", "mode"],
            "expect_any": [],
        },
        {
            "id": 6, "slug": "06_code_bubble_sort_8mark", "via": "http",
            "title": "Programming - Bubble sort with Python code",
            "context": cs,
            "questions": [{"question": "Write a Python program for bubble sort and explain its time complexity.", "marks": 8}],
            "mode": "answers",
            "expect_all": ["def ", "for"],
            "expect_any": ["o(n", "o(n^2)", "n^2", "n²"],
        },
        {
            "id": 7, "slug": "07_osi_model_8mark_long", "via": "http",
            "title": "Computer Networks - OSI model (seven layers)",
            "context": {"subject": "Computer Networks", "semester": "sem5"},
            "questions": [{"question": "Explain the OSI model and describe all seven layers with examples.", "marks": 8}],
            "mode": "answers",
            "expect_all": ["physical", "data link", "network", "transport", "session", "presentation", "application"],
            "expect_any": [],
        },
        {
            "id": 8, "slug": "08_hindi_newton_4mark", "via": "http",
            "title": "भौतिक विज्ञान - न्यूटन का दूसरा नियम",
            "context": {"subject": "Physics", "semester": "sem1"},
            "questions": [{"question": "न्यूटन के गति के दूसरे नियम को उदाहरण सहित समझाइए।", "marks": 4}],
            "mode": "answers",
            "expect_script": "devanagari",
            "expect_any": ["न्यूटन", "बल"],
            "expect_all": [],
        },
        {
            "id": 9, "slug": "09_telugu_dbms_4mark", "via": "http",
            "title": "డేటాబేస్ - DBMS పరిచయం",
            "context": {"subject": "Computer Science", "semester": "sem5"},
            "questions": [{"question": "డేటాబేస్ మేనేజ్‌మెంట్ సిస్టమ్ (DBMS) అంటే ఏమిటి? దాని ప్రయోజనాలు రాయండి.", "marks": 4}],
            "mode": "answers",
            "expect_script": "telugu",
            "expect_any": ["డేటాబేస్", "DBMS"],
            "expect_all": [],
        },
        {
            "id": 10, "slug": "10_questions_only_sem5", "via": "http",
            "title": "Computer Science - Semester V important questions (questions only)",
            "context": cs,
            "questions": [{"question": q, "marks": 8 if "(8 marks)" in q else 4} for q in DBMS_QUESTIONS[:10]],
            "mode": "questions",
            "expect_all": ["Questions", "Discuss the concept of normalization"],
            "expect_any": [],
        },
        {
            "id": 11, "slug": "11_analysis_repeats", "via": "http",
            "title": "Computer Science - Repeated questions analysis",
            "context": cs,
            "questions": [
                {"question": text, "years": [2024, 2025], "distinct_papers": 2, "marks": None}
                for text, subject, freq in REPEAT_GROUPS
            ],
            "mode": "analysis",
            "expect_all": ["Previous-year analysis", "Seen in", "years"],
            "expect_any": [],
        },
        {
            "id": 12, "slug": "12_sections_filter_B", "via": "http",
            "title": "Computer Science - Section B only",
            "context": cs,
            "questions": [
                {"question": "Define DBMS and list its advantages.", "marks": 4, "section": "A", "answer": "Section A model answer about DBMS."},
                {"question": "Differentiate between primary key and foreign key.", "marks": 4, "section": "B", "answer": "Section B model answer. A primary key uniquely identifies a row. A foreign key links to another table."},
            ],
            "mode": "answers",
            "sections": ["B"],
            "expect_all": ["Section B", "primary key"],
            "expect_any": [],
            "forbid": ["Section A model answer", "Define DBMS and list its advantages"],
        },
        {
            "id": 13, "slug": "13_missing_answer_direct", "via": "direct",
            "title": "Computer Science - Missing answer fallback",
            "context": cs,
            "questions": [{"question": "Explain indexing in databases.", "marks": 8, "answer": ""}],
            "mode": "answers",
            "allow_missing_answers": True,
            "notes": ["Some answers could not be written. Ask again later to fill them."],
            "expect_all": ["Answer not generated in this session.", "Notes and limitations"],
            "expect_any": [],
        },
        {
            "id": 14, "slug": "14_special_title_cover", "via": "http",
            "title": "DBMS — Important Questions (2023–25) & Answers: 100% Guide for Osmania University Semester V Students",
            "context": cs,
            "questions": [{"question": "What is a trigger in SQL?", "marks": 4, "answer": "A trigger is a stored block of SQL that runs automatically when a table event (insert, update or delete) happens."}],
            "mode": "answers",
            "expect_all": ["DBMS", "Osmania", "100%"],
            "expect_any": [],
        },
        {
            "id": 15, "slug": "15_long_report_12_questions", "via": "http",
            "title": "Computer Science - Semester V full study booklet",
            "context": cs,
            "questions": [
                {"question": q, "marks": 8 if "(8 marks)" in q else 4, "section": "A" if i < 9 else "B"}
                for i, q in enumerate(DBMS_QUESTIONS[:12])
            ],
            "mode": "answers",
            "expect_all": ["Section A", "Section B", "Page 1", "Page 2"],
            "expect_any": [],
        },
        {
            "id": 16, "slug": "16_markdown_latex_cleanup", "via": "http",
            "title": "Mathematics - Formula and derivation (markdown cleanup)",
            "context": {"subject": "Mathematics", "semester": "sem2"},
            "questions": [{"question": "Derive the formula for the area of a circle and show the steps using formulas.", "marks": 4}],
            "mode": "answers",
            "expect_any": ["pi", "π", "r²", "r^2"],
            "expect_all": [],
        },
        {
            "id": 17, "slug": "17_long_question_wrap", "via": "http",
            "title": "Long question wrap check",
            "context": cs,
            "questions": [{
                "question": (
                    "Read the following carefully and answer in detail: a university department stores previous year "
                    "question papers in an online library at https://example-university.edu/department/computer-science/"
                    "previous-year-question-papers/semester-5/database-management-systems-2024 and wants to compare repeated "
                    "questions across the 2023, 2024 and 2025 papers. Explain how normalization helps remove redundancy in "
                    "such a library and list the normal forms with one short example for each."
                ),
                "marks": 4,
                "answer": "Normalization organizes tables to remove redundant data. First normal form removes repeating groups. Second normal form removes partial dependencies. Third normal form removes transitive dependencies.",
            }],
            "mode": "answers",
            "expect_all": ["https://example-university.edu", "normalization"],
            "expect_any": [],
        },
    ]


def generate(sample: Dict[str, Any]) -> tuple:
    started = time.time()
    if sample["via"] == "direct":
        from app.services.study_report import build_report_pdf

        pdf = build_report_pdf(
            sample["title"], sample["context"], sample["questions"], sample.get("notes"),
            sample.get("mode", "answers"), sample.get("sections"),
        )
        return pdf, int((time.time() - started) * 1000), "direct"
    payload = {
        "title": sample["title"],
        "context": sample["context"],
        "questions": sample["questions"],
        "notes": sample.get("notes", []),
        "mode": sample.get("mode", "answers"),
        "sections": sample.get("sections", []),
    }
    response = httpx.post(f"{BASE}/api/v1/assistant/report", json=payload, timeout=420.0)
    if response.status_code != 200 or not response.content.startswith(b"%PDF"):
        raise RuntimeError(f"HTTP {response.status_code}: {response.text[:300]}")
    return response.content, int((time.time() - started) * 1000), "http"


def _norm(text: Any) -> str:
    return " ".join(str(text or "").split())


def inspect_pdf(sample: Dict[str, Any], data: bytes, path: Path) -> Dict[str, Any]:
    doc = fitz.open(stream=data, filetype="pdf")
    pages = []
    issues: List[str] = []
    all_text_parts = []
    mode = sample.get("mode", "answers")
    for index, page in enumerate(doc, start=1):
        rect = page.rect
        if round(rect.width) != A4_W or round(rect.height) != A4_H:
            issues.append(f"page {index} is {rect.width}x{rect.height}, not A4")
        text = page.get_text()
        all_text_parts.append(text)
        span_list = []
        for block in page.get_text("dict").get("blocks", []):
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    if (span.get("text") or "").strip():
                        span_list.append((span["bbox"], span["text"]))
        spans_out = []
        for bbox, span_text in span_list:
            x0, y0, x1, y1 = bbox
            if x0 < MARGIN - 3 or x1 > A4_W - MARGIN + 3 or y1 > A4_H - 8 or y0 < 18:
                spans_out.append({"text": span_text[:40], "bbox": [round(v, 1) for v in bbox]})
        if spans_out:
            issues.append(f"page {index}: {len(spans_out)} span(s) outside margins: {spans_out[:2]}")

        # Overlap check: two written spans must not cover the same area.
        overlaps = []
        for a in range(len(span_list)):
            ax0, ay0, ax1, ay1 = span_list[a][0]
            for b in range(a + 1, len(span_list)):
                bx0, by0, bx1, by1 = span_list[b][0]
                overlap_w = min(ax1, bx1) - max(ax0, bx0)
                overlap_h = min(ay1, by1) - max(ay0, by0)
                if overlap_w > 1.5 and overlap_h > 1.5:
                    overlaps.append((span_list[a][1][:24], span_list[b][1][:24]))
        if overlaps:
            issues.append(f"page {index}: overlapping text: {overlaps[:2]}")

        # Blank page check: after removing header and page number, real content must exist.
        content = text.replace("SmartPYQ Study Report", "")
        content = re.sub(rf"Page {index}\b", "", content).strip()
        if len(content) < 20:
            issues.append(f"page {index} has no real content (blank page after removing header/footer)")

        if f"Page {index}" not in text:
            issues.append(f"page {index}: page number missing")
        if "SmartPYQ Study Report" not in text:
            issues.append(f"page {index}: header missing")
        pages.append({
            "page": index,
            "chars": len(text),
            "lines": len(text.splitlines()),
            "content_chars": len(content),
            "last_line": (text.strip().splitlines() or [""])[-1][:80],
        })
    doc.close()
    full = "\n".join(all_text_parts)
    full_norm = _norm(full)
    lower = full.lower()

    for word in sample.get("expect_all", []):
        if word.lower() not in lower:
            issues.append(f"missing expected text: {word!r}")
    if sample.get("expect_any") and not any(w.lower() in lower for w in sample["expect_any"]):
        issues.append(f"missing any of: {sample['expect_any']}")
    for word in sample.get("forbid", []):
        if word.lower() in lower:
            issues.append(f"forbidden text present: {word!r}")
    script_checked = "n/a"
    if sample.get("expect_script") == "devanagari":
        script_checked = "devanagari"
        if not DEVANAGARI.search(full):
            issues.append("no Devanagari text found in the PDF (answer likely came back in English or was dropped)")
    if sample.get("expect_script") == "telugu":
        script_checked = "telugu"
        if not TELUGU.search(full):
            issues.append("no Telugu text found in the PDF")

    # Markup that should never survive clean_answer_text on the rendered page.
    leftovers = {}
    for marker in ["**", "```", "\\frac", "\\sqrt"]:
        count = full.count(marker)
        if count:
            leftovers[marker] = count
    if re.search(r"\$[^$\n]{1,80}\$", full) or "$$" in full:
        leftovers["$...$"] = 1
    if leftovers:
        issues.append(f"markup leftovers: {leftovers}")
    if "\ufffd" in full:
        issues.append("replacement character found (missing glyph)")

    if mode == "questions" and "Questions and answers" in full:
        issues.append("questions-only report shows the answers heading")
    if mode == "analysis":
        if "Answer not generated" in full:
            issues.append("analysis report shows answer placeholders")
        seen_count = full.count("Seen in ")
        if seen_count < len(sample.get("questions", [])):
            issues.append(f"analysis evidence missing for some groups: {seen_count} 'Seen in' lines for {len(sample.get('questions', []))} questions")

    long_lines = []
    for index, page_text in enumerate(all_text_parts, start=1):
        for line in page_text.splitlines():
            if len(line) > 125:
                long_lines.append({"page": index, "len": len(line), "line": line[:60]})
    if long_lines:
        issues.append(f"very long un-wrapped lines: {long_lines[:2]}")

    # Content coverage: every question must appear in full (nothing dropped/truncated).
    questions = sample.get("questions", [])
    section_filter = [x.strip().lower() for x in (sample.get("sections") or []) if x and x.strip()]
    included = [
        item for item in questions
        if not section_filter or any(s in (item.get("section") or "").lower() for s in section_filter)
    ]
    missing_questions = 0
    for item in included:
        q = _norm(item.get("question", ""))
        if len(q) >= 12 and q not in full_norm and q[:40] not in full_norm:
            missing_questions += 1
    if missing_questions:
        issues.append(f"{missing_questions} of {len(included)} included questions are missing from the PDF text")

    # Answer completeness: written answers must be present in full and not cut off.
    answer_checks = {"checked": 0, "missing_tail": 0, "too_short": 0}
    if mode == "answers" and not sample.get("allow_missing_answers"):
        sections = [s.strip().lower() for s in (sample.get("sections") or []) if s and s.strip()]
        for item in questions:
            if sections and not any(s in (item.get("section") or "").lower() for s in sections):
                continue
            answer = _norm(item.get("answer", ""))
            if answer:
                answer_checks["checked"] += 1
                tail = answer[-25:]
                if tail not in full_norm:
                    answer_checks["missing_tail"] += 1
        # Each question that made it into the PDF must be followed by answer text.
        positions = []
        for item in questions:
            q = _norm(item.get("question", ""))
            if sections and not any(s in (item.get("section") or "").lower() for s in sections):
                continue
            pos = full_norm.find(q[:40]) if q else -1
            if pos >= 0:
                positions.append((pos, q[:40]))
        positions.sort()
        for i, (pos, label) in enumerate(positions):
            end = positions[i + 1][0] if i + 1 < len(positions) else len(full_norm)
            segment = full_norm[pos + len(label):end]
            segment = segment.replace("SmartPYQ Study Report", "").strip()
            if len(segment) < 40:
                answer_checks["too_short"] += 1
    if answer_checks["missing_tail"]:
        issues.append(f"{answer_checks['missing_tail']} supplied answer(s) are incomplete in the PDF (tail text missing)")
    if answer_checks["too_short"]:
        issues.append(f"{answer_checks['too_short']} question(s) have no answer text after them")

    return {
        "id": sample["id"],
        "slug": sample["slug"],
        "title": sample["title"],
        "mode": mode,
        "pages": len(pages),
        "bytes": len(data),
        "file": str(path),
        "script_checked": script_checked,
        "answer_checks": answer_checks,
        "page_stats": pages,
        "text_sample": full[:600],
        "issues": issues,
        "result": "PASS" if not issues else "FAIL",
    }


def main() -> int:
    import os

    OUT.mkdir(parents=True, exist_ok=True)
    PAGES.mkdir(parents=True, exist_ok=True)
    only = {int(x) for x in os.environ.get("ONLY_IDS", "").replace(" ", "").split(",") if x}
    samples = [s for s in sample_defs() if not only or s["id"] in only]
    fresh = []
    for sample in samples:
        slug = sample["slug"]
        print(f"Generating {slug} ...", flush=True)
        try:
            data, ms, via = generate(sample)
        except Exception as exc:
            fresh.append({"id": sample["id"], "slug": slug, "title": sample["title"], "mode": sample.get("mode", "answers"), "result": "FAIL", "issues": [f"generation failed: {type(exc).__name__}: {str(exc)[:240]}"]})
            print(f"  FAIL generation: {type(exc).__name__}: {str(exc)[:200]}", flush=True)
            continue
        path = OUT / f"{slug}.pdf"
        path.write_bytes(data)
        record = inspect_pdf(sample, data, path)
        record["latency_ms"] = ms
        record["via"] = via
        # Render every page to PNG (for visual review) and keep a count.
        doc = fitz.open(stream=data, filetype="pdf")
        for number, page in enumerate(doc, start=1):
            page.get_pixmap(dpi=96).save(str(PAGES / f"{slug}-page{number:02d}.png"))
        doc.close()
        fresh.append(record)
        print(f"  [{record['result']}] {record['pages']} page(s), {len(data) / 1024:.0f} KB, {ms / 1000:.1f}s" + ("" if record["result"] == "PASS" else f" -> {'; '.join(record['issues'])}"), flush=True)

    json_path = Path("reports") / "pdf_audit_results.json"
    if only and json_path.exists():
        previous = json.loads(json_path.read_text(encoding="utf-8")).get("results", [])
        merged = {r["id"]: r for r in previous}
        for record in fresh:
            merged[record["id"]] = record
        results = [merged[k] for k in sorted(merged)]
    else:
        results = fresh

    passed = sum(1 for r in results if r["result"] == "PASS")
    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "total_pages": sum(int(r.get("pages") or 0) for r in results),
        "results": results,
    }
    json_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# SmartPYQ PDF audit — sample generation and rendered-page checks",
        "",
        f"Run at: {summary['generated_at']}",
        f"Generated: {len(results)} PDFs, {summary['total_pages']} pages. Passed: **{passed}/{len(results)}**.",
        "",
        "| Id | Sample | Mode | Pages | Size (KB) | Result | Issues |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in results:
        issues = "; ".join(r.get("issues") or []) or "-"
        lines.append(f"| {r['id']} | {r['slug']} | {r.get('mode', '')} | {r.get('pages', 0)} | {round((r.get('bytes') or 0) / 1024)} | {r['result']} | {issues} |")
    (Path("reports") / "pdf_audit_results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nPDF SUMMARY: {passed}/{len(results)} passed, {summary['total_pages']} pages")
    for r in results:
        if r["result"] == "FAIL":
            print(f"FAIL {r['slug']}: {r.get('issues')}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
