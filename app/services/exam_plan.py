"""Guided, live-corpus exam preparation and evidence-backed model papers."""
from __future__ import annotations

import asyncio
import re
from collections import Counter, defaultdict
from sqlalchemy import select

from app.ai.analytics.repetition import load_corpus, repeat_groups
from app.models.paper import Paper, PaperStatus
from app.services.insights_service import history_priority, PRIORITY_LABELS
from app.services.paper_provenance import is_demo_paper

MAX_SUBJECTS = 8
MAX_PAPERS_PER_SUBJECT = 6
DISCLAIMER = "**Important:** These are historical revision suggestions and a practice model paper, not an official or guaranteed prediction. Any syllabus question may appear in the actual exam."


def compact(text):
    return re.sub(r"[^\w]", "", (text or "").casefold())


def option_match(query, options):
    from app.services.study_chat import contains
    q = compact(query)
    if q:
        exact = next((x for x in options if compact(x) == q), None)
        if exact:
            return exact
    return next((x for x in sorted(options, key=len, reverse=True) if contains(query, x) or (compact(x) and len(compact(x)) >= 3 and compact(x) in q)), "")


def section_key(section):
    match = re.search(r"\b(?:section|part)\s*[-:]?\s*([a-z])\b", section or "", re.I)
    return "Section " + match.group(1).upper() if match else (section or "Section not identified")


def plan_rows(corpus):
    """Fresh, conservative repeat groups — never rely on stale persisted counts."""
    by_id = {q.question_id: q for q in corpus.questions}
    groups = repeat_groups(corpus)
    used = set()
    rows = defaultdict(list)
    total_papers = corpus.papers_total
    for group in groups:
        members = [by_id[m["question_id"]] for m in group["members"] if m["question_id"] in by_id]
        if len({m.paper_id for m in members}) < 2:
            continue
        used.update(m.question_id for m in members)
        by_section = defaultdict(list)
        for m in members:
            by_section[section_key(m.section)].append(m)
        for section, section_members in by_section.items():
            rows[section].append((members, section_members, group["relation"]))
    for q in corpus.questions:
        if q.question_id not in used:
            rows[section_key(q.section)].append(([q], [q], "SINGLE"))
    for section, entries in rows.items():
        entries.sort(key=lambda r: (-len({m.paper_id for m in r[0]}), -len(r[0]), -(max((m.year or 0) for m in r[0])), r[1][0].db_id))
    return rows


async def subject_plan(db, subject, papers, full):
    from app.services.study_chat import question_text, safe_text
    # Prefer real approved documents when present. A demo-only selection is
    # visibly a sample, not genuine history.
    actual = [p for p in papers if not is_demo_paper(p)]
    source = actual or papers
    selected = source[:MAX_PAPERS_PER_SUBJECT]
    ids = [p.id for p in selected]
    corpus = await load_corpus(db, paper_ids=ids)
    heading = f"## {safe_text(subject)}"
    if corpus.empty:
        if not actual:
            return [heading,
                    "**Demo only — no real papers yet for this subject.** Demo papers are sample format only, not real Osmania University papers, so there are no real questions or exam patterns to plan from yet.",
                    *[f"- [{safe_text(p.title, 120)}](/paper/{p.id}) ({p.year})" for p in selected]]
        return [heading, "No indexed questions yet. Approved PDFs are being indexed automatically; try again after processing.", *[f"- [{safe_text(p.title, 120)}](/paper/{p.id}) ({p.year})" for p in selected]]
    lines = [heading, f"{corpus.papers_total}/{len(selected)} selected papers indexed · {len(corpus.questions)} questions · years: {', '.join(map(str, sorted({q.year for q in corpus.questions if q.year}))) or 'unknown'}."]
    if not actual:
        lines.append("**Demo/sample data only — not genuine university exam history.**")
    if len(source) > len(selected):
        lines.append(f"Using the latest {len(selected)} of {len(source)} available papers.")
    if corpus.truncated:
        lines.append("Question corpus was capped for this request; results are partial.")
    if corpus.papers_total < 2:
        lines.append("Only one indexed paper: recurrence-based predictions are not supported.")
    topics = Counter(q.topic for q in corpus.questions if q.topic)
    if topics:
        lines.append("**Observed topics:** " + ", ".join(f"{safe_text(t)} ({c})" for t,c in topics.most_common(6)) + ".")
    ranked = await asyncio.to_thread(plan_rows, corpus)
    # Most recent indexed paper determines the observed number of offered
    # questions; not assumed to be the university's current exam rules.
    latest = max(corpus.questions, key=lambda q: (q.year or 0, q.paper_id)).paper_id
    observed_sections = Counter(section_key(q.section) for q in corpus.questions if q.paper_id == latest)
    lines.append("**Latest indexed paper's observed sections:** " + ", ".join(f"{s}: {c} offered" for s,c in sorted(observed_sections.items())) + ".")
    if not full:
        lines.append("Top revision questions by section. Select this subject for a fuller model paper.")
    for section, entries in sorted(ranked.items()):
        count = observed_sections.get(section, len(entries))
        limit = min(12, count) if full else min(4, count)
        lines += ["", f"### {section} — {'model paper / important questions' if full else 'important questions'}"]
        for i, (members, section_members, relation) in enumerate(entries[:limit], 1):
            distinct = {q.paper_id for q in members}
            years = sorted({q.year for q in members if q.year})
            q = max(section_members, key=lambda x: (x.year or 0, x.paper_id))
            priority = PRIORITY_LABELS[history_priority(len(distinct)/max(1, corpus.papers_total), len(members))] if len(distinct) >= 2 else "Single-paper evidence"
            links = ", ".join(f"[{m.year or 'paper'}](/paper/{m.paper_id})" for m in sorted({m.paper_id: m for m in members}.values(), key=lambda m:(m.year or 0,m.paper_id)))
            marks = f" · {q.marks} marks in source" if q.marks is not None else ""
            label = ("exact repeat" if relation == "EXACT" else "similar wording") if len(distinct)>=2 else "not a validated repeat"
            lines.append(f"{i}. {question_text(q.text)}{marks}. **{len(distinct)}/{corpus.papers_total} papers**, {label}; {priority}. Sources: {links}. (question ID {q.db_id})")
        if full and len(entries) < count:
            lines.append("Not enough distinct indexed questions to match the full observed section; no questions were invented.")
    if not any(s in ranked for s in ("Section A", "Section B")):
        lines.append("Section A/B labels are not present in the extracted source data; the questions above have not been assigned invented sections.")
    lines += ["", f"[Open PYQ analysis](/analyze?papers={','.join(map(str,ids))}) · [Practice this subject](/practice?papers={','.join(map(str,ids))})"]
    return lines


async def exam_plan_reply(db, query, previous):
    from app.services.study_chat import StudyReply, StudyState, SEM, semester_number, match_subject, norm, question_text
    state = previous.model_copy(deep=True) if previous and previous.mode == "plan" else StudyState(mode="plan")
    state.mode = "plan"
    state.awaiting_selection = True
    # Metadata only from the current approved library, refreshed each turn.
    from sqlalchemy.orm import load_only

    papers = (await db.execute(
        select(Paper)
        .options(load_only(Paper.id, Paper.title, Paper.subject, Paper.stream,
                           Paper.specialization, Paper.semester, Paper.year,
                           Paper.tags, Paper.file_name, Paper.description))
        .where(Paper.status == PaperStatus.APPROVED)
        .order_by(Paper.year.desc(), Paper.id.desc())
    )).scalars().all()
    if not papers:
        return StudyReply("No approved papers are available yet. You can still use Ask AI for general doubts. Once PDF contributions are approved and indexed, exam plans will appear here.", state)
    if re.fullmatch(r"(?:restart|reset|start over|new plan)", query.strip(), re.I):
        state = StudyState(mode="plan")
        state.awaiting_selection = True
    if re.search(r"[\u0900-\u097f]|\b(?:in hindi|hindi me|hindi mein)\b", query, re.I):
        state.language = "hi"
    elif re.search(r"\b(?:in english|english only)\b", query, re.I):
        state.language = "en"
    # Accept a numbered choice displayed in the immediately previous guidance.
    if re.fullmatch(r"\d{1,2}", query.strip()) and state.guide_options:
        i = int(query.strip())-1
        if 0 <= i < len(state.guide_options):
            query = state.guide_options[i]
    if previous and previous.mode in ("analysis", "search", "practice") and previous.paper_ids:
        chosen = [p for p in papers if p.id in previous.paper_ids]
        if chosen and len({p.stream for p in chosen}) == 1 and len({p.semester for p in chosen}) == 1:
            state.stream = chosen[0].stream or ""
            state.specialization = chosen[0].specialization or "Unspecified"
            state.semester = str(semester_number(chosen[0].semester) or "")
            if len({p.subject for p in chosen}) == 1:
                state.subject = chosen[0].subject
    def choose(step, options, en, hi):
        state.guide_step = step
        state.guide_options = options[:30]
        title = hi if state.language == "hi" else en
        return StudyReply(title + "\n\n" + "\n".join(f"{i}. {x}" for i,x in enumerate(state.guide_options,1)), state)
    streams = sorted({p.stream for p in papers if p.stream}, key=str.casefold)
    stream = option_match(query, streams)
    if stream and stream != state.stream:
        state.stream, state.specialization, state.semester, state.subject = stream, "", "", ""
    if not state.stream:
        return choose("stream", streams, "Which stream are you studying? Choose a stream from the approved paper library (or type its name).", "आप किस स्ट्रीम में पढ़ते हैं? उपलब्ध स्ट्रीम चुनें या नाम लिखें।")
    scoped = [p for p in papers if p.stream == state.stream]
    if not scoped:
        state.stream = ""
        return choose("stream", streams, "That stream has no approved papers. Choose an available stream.", "इस स्ट्रीम में approved papers नहीं हैं। उपलब्ध स्ट्रीम चुनें।")
    specializations = sorted({p.specialization or "Unspecified" for p in scoped}, key=str.casefold)
    if len(specializations) > 1:
        specializations.append("All specializations")
    spec = option_match(query, specializations)
    if spec and spec != state.specialization:
        state.specialization, state.semester, state.subject = spec, "", ""
    if not state.specialization:
        if len(specializations) == 1:
            state.specialization = specializations[0]
        elif len(specializations) > 1:
            return choose("specialization", specializations, f"Which {state.stream} specialization/course?", f"{state.stream} में कौन सा specialization/course है?")
    if state.specialization and state.specialization != "All specializations":
        scoped = [p for p in scoped if (p.specialization or "Unspecified") == state.specialization]
    semesters = sorted({semester_number(p.semester) for p in scoped if semester_number(p.semester)})
    sem = semester_number(query) if SEM.search(query) or state.guide_step == "semester" else None
    if sem and str(sem) != state.semester:
        state.semester, state.subject = str(sem), ""
    if not state.semester:
        if not semesters:
            return StudyReply("These papers don't have semester metadata. Choose a different course or search by subject.", state)
        return choose("semester", [f"Semester {s}" for s in semesters], f"Which semester in {state.stream} {state.specialization}?", f"{state.stream} {state.specialization} का कौन सा semester है?")
    scoped = [p for p in scoped if semester_number(p.semester) == int(state.semester)]
    if not scoped:
        state.semester = ""
        return choose("semester", [f"Semester {s}" for s in semesters], "No approved papers for that semester. Choose an available one.", "उस semester के approved papers उपलब्ध नहीं हैं।")
    subjects = sorted({p.subject for p in scoped if p.subject}, key=str.casefold)
    subject = match_subject(query, subjects)
    if not subject:
        subject = option_match(query, subjects)
    if re.search(r"\b(?:all subjects|all papers|every subject)\b|सभी विषय", query, re.I):
        state.subject = ""
    elif subject:
        state.subject = subject
    selected_subjects = [state.subject] if state.subject in subjects else subjects[:MAX_SUBJECTS]
    state.guide_step = "subject"
    state.guide_options = [*subjects[:28], "All subjects", "Restart"]
    state.awaiting_selection = False
    state.paper_ids = []
    lines = [f"# Exam preparation — {state.stream} {state.specialization} · Semester {state.semester}"]
    if state.language == "hi":
        lines.append("ये सूची उपलब्ध approved PYQ से बनाई गई है। विषय चुनकर पूरा Section A/B model paper प्राप्त करें।")
    if len(subjects) > MAX_SUBJECTS and not state.subject:
        lines.append(f"Showing {MAX_SUBJECTS} of {len(subjects)} subjects. Choose any single subject to prepare it in detail.")
    for sub in selected_subjects:
        selected = [p for p in scoped if p.subject == sub]
        lines += ["", *(await subject_plan(db, sub, selected, full=len(selected_subjects)==1))]
    if state.subject:
        chosen = [p for p in scoped if p.subject == state.subject]
        actual = [p for p in chosen if not is_demo_paper(p)]
        state.paper_ids = [p.id for p in (actual or chosen)[:MAX_PAPERS_PER_SUBJECT]]
    lines += ["", DISCLAIMER]
    if state.language == "hi":
        lines.append("**नोट:** ये महत्वपूर्ण प्रश्न पिछले वर्षों के उपलब्ध पेपर पर आधारित हैं। परीक्षा में यही प्रश्न आएँगे, इसकी कोई गारंटी नहीं है।")
    lines += ["", "Choose a subject for a detailed model paper, or ask for explanations in Hindi or English using Ask AI."]
    return StudyReply("\n".join(lines), state)
