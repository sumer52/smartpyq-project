"""Live chatbot audit: API failure handling (Phase 5).

Starts two throwaway local backends that share the real code and a copy of the
local study database, then sends real HTTP requests:

  * server A on 127.0.0.1:8001 - no AI provider configured at all
  * server B on 127.0.0.1:8002 - invalid AI keys (the provider call fails)

Checks that every endpoint fails cleanly: friendly messages, real library
results where possible, no stack trace, no leaked key, no crash.

    .venv/Scripts/python.exe scripts/chatbot_failure_audit.py

Writes reports/chatbot_failure_audit.json and .md and stops both servers.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import fitz
import httpx

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "tmp" / "fail_audit"
REPORTS = ROOT / "reports"
BASE_A = "http://127.0.0.1:8001"
BASE_B = "http://127.0.0.1:8002"

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

LEAK_MARKERS = ["invalid-test-key", "gsk_", "AIza", "sk-or-v1-", "Traceback (most recent call last)", "OPENAI_API_KEY=", "GEMINI_API_KEY="]

SERVER_A = '''import os
from app.core.config import settings

settings.DATABASE_URL = os.environ["TMP_FAIL_DB"]
settings.ENV = "development"
settings.GEMINI_API_KEY = None
settings.OPENAI_API_KEY = None
settings.OPENROUTER_API_KEY = None
settings.YOUTUBE_API_KEY = None

import app.main as main_module

app = main_module.app
'''

SERVER_B = '''import os
from app.core.config import settings

settings.DATABASE_URL = os.environ["TMP_FAIL_DB"]
settings.ENV = "development"
settings.GEMINI_API_KEY = "invalid-test-key"
settings.OPENAI_API_KEY = "invalid-test-key"
settings.OPENAI_BASE_URL = "https://api.groq.com/openai/v1"
settings.OPENAI_MODEL = "openai/gpt-oss-20b"
settings.OPENROUTER_API_KEY = None
settings.YOUTUBE_API_KEY = None

import app.main as main_module

app = main_module.app
'''


def parse_sse(raw: str) -> List[Dict[str, Any]]:
    frames: List[Dict[str, Any]] = []
    for chunk in (raw or "").replace("\r\n", "\n").split("\n\n"):
        for line in chunk.split("\n"):
            if line.startswith("data:"):
                try:
                    frames.append(json.loads(line[5:].strip()))
                except ValueError:
                    pass
    return frames


def do_ask(base: str, message: str) -> Dict[str, Any]:
    started = time.time()
    response = httpx.post(f"{base}/api/v1/chat/ask", json={"message": message}, timeout=120.0)
    frames = parse_sse(response.text)
    content = "".join(str(f.get("content") or "") for f in frames if f.get("type") == "content")
    return {
        "http": response.status_code,
        "raw": response.text[:5000],
        "frames": frames,
        "content": content,
        "text": content,
        "errors": [str(f.get("message") or "") for f in frames if f.get("type") == "error"],
        "done": any(f.get("type") == "done" for f in frames),
        "latency_ms": int((time.time() - started) * 1000),
    }


def do_stream(base: str, message: str) -> Dict[str, Any]:
    started = time.time()
    response = httpx.post(f"{base}/api/v1/assistant/stream", json={"message": message}, timeout=180.0)
    frames = parse_sse(response.text)
    content = "".join(str(f.get("content") or "") for f in frames if f.get("type") == "content")
    return {
        "http": response.status_code,
        "raw": response.text[:8000],
        "frames": frames,
        "content": content,
        "text": content,
        "errors": [str(f.get("message") or "") for f in frames if f.get("type") == "error"],
        "notices": [str(f.get("message") or "") for f in frames if f.get("type") == "notice"],
        "papers": next((f.get("papers") for f in reversed(frames) if f.get("type") == "papers"), []),
        "analysis": next((f.get("analysis") for f in reversed(frames) if f.get("type") == "analysis"), None) or {},
        "done": any(f.get("type") == "done" for f in frames),
        "latency_ms": int((time.time() - started) * 1000),
    }


def do_answers(base: str, question: str, marks: int = 2) -> Dict[str, Any]:
    started = time.time()
    response = httpx.post(
        f"{base}/api/v1/assistant/answers",
        json={"questions": [{"question": question, "marks": marks}]},
        timeout=180.0,
    )
    try:
        body = response.json()
    except ValueError:
        body = {}
    answers = body.get("answers") or []
    text = "\n".join(str(a.get("answer") or "") for a in answers)
    return {
        "http": response.status_code,
        "raw": response.text[:5000],
        "body": body,
        "available": body.get("available"),
        "message": str(body.get("message") or ""),
        "answers": answers,
        "content": text,
        "text": text + "\n" + str(body.get("message") or ""),
        "errors": [str(a.get("error")) for a in answers if a.get("error")],
        "done": response.status_code == 200,
        "latency_ms": int((time.time() - started) * 1000),
    }


def do_report(base: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    started = time.time()
    response = httpx.post(f"{base}/api/v1/assistant/report", json=payload, timeout=180.0)
    data = response.content
    text = ""
    is_pdf = data.startswith(b"%PDF")
    if is_pdf:
        try:
            doc = fitz.open(stream=data, filetype="pdf")
            text = "\n".join(page.get_text() for page in doc)
            doc.close()
        except Exception as exc:  # noqa: BLE001
            text = f"PDF_OPEN_ERROR: {exc}"
    return {
        "http": response.status_code,
        "raw": data[:200].decode("latin-1", "replace") if not is_pdf else "",
        "is_pdf": is_pdf,
        "pdf_text": text,
        "text": text,
        "content": text,
        "bytes": len(data),
        "errors": [],
        "done": response.status_code == 200 and is_pdf,
        "latency_ms": int((time.time() - started) * 1000),
    }


def no_leak(result: Dict[str, Any]) -> Optional[str]:
    raw = (result.get("raw") or "") + "\n" + (result.get("pdf_text") or "")
    for marker in LEAK_MARKERS:
        if marker.lower() in raw.lower():
            return f"leaked marker {marker!r} in the response"
    if "Traceback" in raw:
        return "stack trace leaked in the response"
    return None


def common(result: Dict[str, Any]) -> Optional[str]:
    if result.get("http") != 200:
        return f"HTTP {result.get('http')}"
    leak = no_leak(result)
    if leak:
        return leak
    return None


def check(fn: Callable[[Dict[str, Any]], tuple]) -> Callable[[Dict[str, Any]], tuple]:
    def wrapped(result: Dict[str, Any]) -> tuple:
        problem = common(result)
        if problem:
            return False, problem
        return fn(result)

    return wrapped


def has_only_clean_errors(result: Dict[str, Any]) -> tuple:
    errors = " ".join(result.get("errors") or [])
    if "Traceback" in errors:
        return False, "stack trace in error frame"
    return True, "ok"


# ---------------------------------------------------------------------------
# Cases
# ---------------------------------------------------------------------------

def case_health(_: Dict[str, Any]) -> tuple:
    return True, "ok"


def case_ask_no_ai(result: Dict[str, Any]) -> tuple:
    errors = " ".join(result.get("errors") or []).lower()
    if "not configured" not in errors:
        return False, f"expected a clean 'not configured' error frame, got errors={result.get('errors')!r}"
    if result.get("content"):
        return False, "no-AI ask should not produce answer text"
    return True, "ok"


def case_stream_no_ai(subject: str, want_repeats: bool = False) -> Callable[[Dict[str, Any]], tuple]:
    def inner(result: Dict[str, Any]) -> tuple:
        papers = result.get("papers") or []
        if want_repeats:
            if int((result.get("analysis") or {}).get("papers_analyzed") or 0) < 1:
                return False, f"papers_analyzed={(result.get('analysis') or {}).get('papers_analyzed')}"
            if not (result.get("analysis") or {}).get("groups"):
                return False, "no repeated groups returned without AI"
        else:
            if not papers:
                return False, "no real papers returned without AI"
            if any(str(p.get("subject") or "").lower() != subject.lower() for p in papers):
                return False, "papers from another subject returned"
        if not result.get("content", "").strip():
            return False, "no deterministic fallback text"
        if not result.get("done"):
            return False, "stream did not end with a done frame"
        notices = " ".join(result.get("notices") or []).lower()
        if "not configured" not in notices:
            return False, f"expected notice 'AI provider not configured.', got {result.get('notices')!r}"
        return True, "ok"

    return inner


def case_answers_no_ai(result: Dict[str, Any]) -> tuple:
    if result.get("available") is not False:
        return False, f"available={result.get('available')}"
    if "not configured" not in result.get("message", "").lower():
        return False, f"message is not the friendly not-configured text: {result.get('message')!r}"
    if not result.get("done"):
        return False, "answers endpoint did not return HTTP 200 JSON"
    return True, "ok"


def case_report_supplied_ok(result: Dict[str, Any]) -> tuple:
    text = result.get("pdf_text") or ""
    if not result.get("is_pdf"):
        return False, "response is not a PDF"
    if "Define DBMS." not in text or "DBMS stores data" not in text:
        return False, "supplied question or answer missing from the PDF"
    if "Answer not generated" in text:
        return False, "PDF shows an answer placeholder although an answer was supplied"
    return True, "ok"


def case_report_missing_ok(result: Dict[str, Any]) -> tuple:
    text = result.get("pdf_text") or ""
    if not result.get("is_pdf"):
        return False, "response is not a PDF"
    if "Answer not generated in this session." not in text:
        return False, "missing-answer placeholder not shown"
    if "could not be written" not in text.lower():
        return False, "note about the missing answer is absent"
    if "Explain indexing in databases." not in text:
        return False, "question missing from the PDF"
    return True, "ok"


def case_ask_invalid_key(result: Dict[str, Any]) -> tuple:
    errors = " ".join(result.get("errors") or []).lower()
    if not errors:
        return False, "no error frame for a failed provider"
    if not any(k in errors for k in ("something went wrong", "not configured", "empty response")):
        return False, f"error message is not the friendly one: {result.get('errors')!r}"
    if result.get("content"):
        return False, "failed provider should not yield answer text"
    return True, "ok"


def case_stream_invalid_key(result: Dict[str, Any]) -> tuple:
    if not result.get("done"):
        return False, "stream did not end with a done frame"
    if not result.get("content", "").strip():
        return False, "no fallback text when the provider failed"
    errors = " ".join(result.get("errors") or []).lower()
    if errors and "did not respond" not in errors and "something went wrong" not in errors:
        return False, f"unexpected error text: {result.get('errors')!r}"
    return True, "ok"


def case_stream_general_invalid_key(result: Dict[str, Any]) -> tuple:
    if not result.get("done"):
        return False, "stream did not end with a done frame"
    if len(result.get("content", "").strip()) < 5:
        return False, "no fallback text for a general question when the provider failed"
    return True, "ok"


def case_answers_invalid_key(result: Dict[str, Any]) -> tuple:
    if result.get("available") is not False:
        return False, f"available={result.get('available')}"
    msg = result.get("message", "").lower()
    if not any(k in msg for k in ("could not write", "not configured", "try again")):
        return False, f"message is not the friendly failure text: {result.get('message')!r}"
    if not result.get("done"):
        return False, "answers endpoint did not return HTTP 200 JSON"
    return True, "ok"


def build_cases() -> List[Dict[str, Any]]:
    cs_context = {"subject": "Computer Science", "semester": "sem5"}
    report_ok = {
        "title": "DBMS - define DBMS",
        "context": cs_context,
        "questions": [{"question": "Define DBMS.", "marks": 2, "answer": "DBMS stores data in tables and lets many users share it safely."}],
        "mode": "answers",
    }
    report_missing = {
        "title": "DBMS - indexing",
        "context": cs_context,
        "questions": [{"question": "Explain indexing in databases.", "marks": 8}],
        "mode": "answers",
    }
    return [
        {"id": "F1", "server": "A", "scenario": "No AI keys: health check", "endpoint": "GET /health", "input": "-", "expected": "Server starts and reports healthy without AI keys", "run": lambda: httpx.get(f"{BASE_A}/health", timeout=20).json() | {"http": 200}, "check": check(case_health)},
        {"id": "F2", "server": "A", "scenario": "No AI keys: general doubt (chat/ask)", "endpoint": "POST /api/v1/chat/ask", "input": "What is a Nash equilibrium?", "expected": "Friendly error frame 'The AI service is not configured right now', no crash, no answer text", "run": lambda: do_ask(BASE_A, "What is a Nash equilibrium?"), "check": check(case_ask_no_ai)},
        {"id": "F3", "server": "A", "scenario": "No AI keys: PYQ paper search still works", "endpoint": "POST /api/v1/assistant/stream", "input": "Show me Computer Science papers for semester 5", "expected": "Real Computer Science papers returned from DB + deterministic summary + notice 'AI provider not configured.'", "run": lambda: do_stream(BASE_A, "Show me Computer Science papers for semester 5"), "check": check(case_stream_no_ai("Computer Science"))},
        {"id": "F4", "server": "A", "scenario": "No AI keys: repeated-question analysis still works", "endpoint": "POST /api/v1/assistant/stream", "input": "List the repeated questions in Computer Science.", "expected": "Real repeated groups from DB + deterministic summary + 'not configured' notice", "run": lambda: do_stream(BASE_A, "List the repeated questions in Computer Science."), "check": check(case_stream_no_ai("Computer Science", want_repeats=True))},
        {"id": "F5", "server": "A", "scenario": "No AI keys: exam answer generation", "endpoint": "POST /api/v1/assistant/answers", "input": "Define DBMS. (2 marks)", "expected": "HTTP 200 JSON with available=false and friendly 'not configured' message", "run": lambda: do_answers(BASE_A, "Define DBMS.", 2), "check": check(case_answers_no_ai)},
        {"id": "F6", "server": "A", "scenario": "No AI keys: PDF with supplied answer", "endpoint": "POST /api/v1/assistant/report", "input": "1 question with a supplied answer", "expected": "PDF still builds with the supplied answer (no AI needed)", "run": lambda: do_report(BASE_A, report_ok), "check": check(case_report_supplied_ok)},
        {"id": "F7", "server": "A", "scenario": "No AI keys: PDF with a missing answer", "endpoint": "POST /api/v1/assistant/report", "input": "1 question without an answer", "expected": "PDF builds with 'Answer not generated in this session.' and a note", "run": lambda: do_report(BASE_A, report_missing), "check": check(case_report_missing_ok)},
        {"id": "F8", "server": "B", "scenario": "Invalid AI keys: general doubt (chat/ask)", "endpoint": "POST /api/v1/chat/ask", "input": "What is a Nash equilibrium?", "expected": "Friendly error frame 'Something went wrong while generating the answer', no stack trace, no key leak", "run": lambda: do_ask(BASE_B, "What is a Nash equilibrium?"), "check": check(case_ask_invalid_key)},
        {"id": "F9", "server": "B", "scenario": "Invalid AI keys: PYQ paper search", "endpoint": "POST /api/v1/assistant/stream", "input": "Show me Computer Science papers for semester 5", "expected": "HTTP 200, real CS papers returned from DB, non-empty fallback text, done frame, no stack trace or key leak", "run": lambda: do_stream(BASE_B, "Show me Computer Science papers for semester 5"), "check": check(case_stream_invalid_key)},
        {"id": "F10", "server": "B", "scenario": "Invalid AI keys: general question via assistant", "endpoint": "POST /api/v1/assistant/stream", "input": "Explain photosynthesis in simple terms.", "expected": "HTTP 200, done frame, non-empty fallback text, no stack trace or key leak", "run": lambda: do_stream(BASE_B, "Explain photosynthesis in simple terms."), "check": check(case_stream_general_invalid_key)},
        {"id": "F11", "server": "B", "scenario": "Invalid AI keys: exam answer generation", "endpoint": "POST /api/v1/assistant/answers", "input": "Define DBMS. (2 marks)", "expected": "HTTP 200 JSON with available=false and a friendly failure message", "run": lambda: do_answers(BASE_B, "Define DBMS.", 2), "check": check(case_answers_invalid_key)},
        {"id": "F12", "server": "B", "scenario": "Invalid AI keys: PDF with a missing answer", "endpoint": "POST /api/v1/assistant/report", "input": "1 question without an answer", "expected": "PDF still builds with the placeholder and note (no crash)", "run": lambda: do_report(BASE_B, report_missing), "check": check(case_report_missing_ok)},
    ]


def start_server(name: str, module: str, port: int, db_path: Path, log_path: Path) -> subprocess.Popen:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + str(WORK) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    env["TMP_FAIL_DB"] = f"sqlite+aiosqlite:///./tmp/fail_audit/{db_path.name}"
    env["PYTHONUNBUFFERED"] = "1"
    log = open(log_path, "w", encoding="utf-8")
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", module, "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"],
        cwd=str(ROOT), env=env, stdout=log, stderr=subprocess.STDOUT,
    )
    proc._audit_log = log  # type: ignore[attr-defined]
    return proc


def wait_health(base: str, proc: subprocess.Popen, log_path: Path, timeout: int = 75) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if proc.poll() is not None:
            print(f"server at {base} exited early ({proc.returncode}):\n{log_path.read_text(encoding='utf-8', errors='replace')[-1500:]}")
            return False
        try:
            response = httpx.get(f"{base}/health", timeout=3.0)
            if response.status_code == 200:
                return True
        except Exception:  # noqa: BLE001
            pass
        time.sleep(1.0)
    print(f"server at {base} did not become healthy; log tail:\n{log_path.read_text(encoding='utf-8', errors='replace')[-1500:]}")
    return False


def stop_server(proc: subprocess.Popen) -> None:
    try:
        proc.terminate()
        proc.wait(timeout=10)
    except Exception:  # noqa: BLE001
        try:
            proc.kill()
        except Exception:  # noqa: BLE001
            pass
    log = getattr(proc, "_audit_log", None)
    if log:
        log.close()


def main() -> int:
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / "noaiserver.py").write_text(SERVER_A, encoding="utf-8")
    (WORK / "badaiserver.py").write_text(SERVER_B, encoding="utf-8")
    source_db = ROOT / "smartpyq.db"
    if not source_db.exists():
        print("smartpyq.db not found; cannot run the failure audit")
        return 2
    shutil.copyfile(source_db, WORK / "noai.db")
    shutil.copyfile(source_db, WORK / "badai.db")

    procs: List[subprocess.Popen] = []
    log_a = WORK / "server_a.log"
    log_b = WORK / "server_b.log"
    try:
        proc_a = start_server("no-ai", "noaiserver:app", 8001, WORK / "noai.db", log_a)
        procs.append(proc_a)
        proc_b = start_server("bad-ai", "badaiserver:app", 8002, WORK / "badai.db", log_b)
        procs.append(proc_b)
        ready_a = wait_health(BASE_A, proc_a, log_a)
        ready_b = wait_health(BASE_B, proc_b, log_b)
        print(f"server A (no AI keys): {'ready' if ready_a else 'FAILED'}; server B (invalid keys): {'ready' if ready_b else 'FAILED'}", flush=True)

        records = []
        for case in build_cases():
            server_ready = ready_a if case["server"] == "A" else ready_b
            started = time.time()
            if not server_ready:
                records.append({**{k: case[k] for k in ("id", "server", "scenario", "endpoint", "input", "expected")}, "actual": "", "http": 0, "latency_ms": 0, "result": "FAIL", "reason": "throwaway server did not start", "errors": []})
                print(f"[FAIL] {case['id']} {case['scenario']} -> server did not start", flush=True)
                continue
            try:
                result = case["run"]()
            except Exception as exc:  # noqa: BLE001
                records.append({**{k: case[k] for k in ("id", "server", "scenario", "endpoint", "input", "expected")}, "actual": "", "http": 0, "latency_ms": int((time.time() - started) * 1000), "result": "FAIL", "reason": f"request failed: {type(exc).__name__}: {str(exc)[:160]}", "errors": []})
                print(f"[FAIL] {case['id']} {case['scenario']} -> request failed: {type(exc).__name__}", flush=True)
                continue
            passed, reason = case["check"](result)
            actual = str(result.get("content") or result.get("message") or "")[:900]
            if not actual and result.get("pdf_text"):
                actual = " ".join(result["pdf_text"].split())[:500]
            if not actual and case["endpoint"] == "GET /health":
                actual = json.dumps({k: v for k, v in result.items() if k != "http"})[:200]
            record = {
                **{k: case[k] for k in ("id", "server", "scenario", "endpoint", "input", "expected")},
                "actual": actual,
                "http": result.get("http"),
                "errors": result.get("errors") or [],
                "latency_ms": result.get("latency_ms", int((time.time() - started) * 1000)),
                "result": "PASS" if passed else "FAIL",
                "reason": reason,
            }
            records.append(record)
            print(f"[{record['result']}] {record['id']} {case['scenario']} ({record['latency_ms'] / 1000:.1f}s)" + ("" if passed else f" -> {reason}"), flush=True)
    finally:
        for proc in procs:
            stop_server(proc)

    passed = sum(1 for r in records if r["result"] == "PASS")
    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total": len(records),
        "passed": passed,
        "failed": len(records) - passed,
        "no_ai_server": BASE_A,
        "invalid_key_server": BASE_B,
        "results": records,
    }
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "chatbot_failure_audit.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# SmartPYQ chatbot audit — API failure handling (live)",
        "",
        f"Run at: {summary['generated_at']}",
        "Two throwaway local backends using the real code and a copy of the local study database:",
        f"- Server A `{BASE_A}`: no AI provider keys configured",
        f"- Server B `{BASE_B}`: invalid AI keys (provider calls fail)",
        "",
        f"Result: **{passed}/{len(records)} passed**",
        "",
        "| Id | Server | Scenario | Endpoint | Input | Expected | Actual (excerpt) | HTTP | Latency | Result | Notes |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in records:
        actual = str(r["actual"]).replace("|", "\\|").replace("\n", " ")[:110]
        lines.append(
            f"| {r['id']} | {r['server']} | {r['scenario']} | {r['endpoint']} | {r['input']} | {r['expected']} | {actual} | {r['http']} | "
            f"{r['latency_ms'] / 1000:.1f}s | {r['result']} | {r['reason'] if r['result'] == 'FAIL' else '-'} |"
        )
    (REPORTS / "chatbot_failure_audit.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nFAILURE AUDIT SUMMARY: {passed}/{len(records)} passed")
    for r in records:
        if r["result"] == "FAIL":
            print(f"FAIL {r['id']}: {r['reason']}")
            print("   actual:", str(r["actual"])[:250].replace("\n", " "))
    return 0 if passed == len(records) else 1


if __name__ == "__main__":
    sys.exit(main())
