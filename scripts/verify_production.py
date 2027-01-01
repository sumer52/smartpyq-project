#!/usr/bin/env python3
"""Read-only production verification for SmartPYQ (ECC verification pass).

Checks the live site and backend without changing anything: page status,
theme, security headers, backend health/version, catalog real/sample split,
and the structured AI components (pdf_preview / math_graph / flowchart /
localized labels / sample warning). Exits non-zero if any check fails.

Usage: python3 scripts/verify_production.py [--site URL] [--api URL]
"""

import argparse
import json
import sys
import urllib.error
import urllib.request

SITE = "https://smartpyq-project.vercel.app"
API = "https://smartpyq-backend.onrender.com"

failures = []


def check(name, ok, detail=""):
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""))
    if not ok:
        failures.append(name)


def fetch(url, payload=None):
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode() if payload is not None else None,
        headers={"Content-Type": "application/json", "User-Agent": "smartpyq-verify"},
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.status, resp.headers, resp.read().decode(errors="replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers, exc.read().decode(errors="replace")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--site", default=SITE)
    parser.add_argument("--api", default=API)
    args = parser.parse_args()

    for path in ("/", "/ai"):
        status, headers, body = fetch(args.site + path)
        check(f"site {path} 200", status == 200, str(status))
        if path == "/":
            check("theme-color #15121B", 'content="#15121B"' in body)
            for header in ("Content-Security-Policy", "X-Frame-Options",
                           "X-Content-Type-Options", "Strict-Transport-Security"):
                check(f"header {header}", bool(headers.get(header)))

    status, _, body = fetch(args.api + "/health")
    check("backend /health", status == 200 and json.loads(body).get("status") == "healthy")
    status, _, body = fetch(args.api + "/version")
    version = json.loads(body) if status == 200 else {}
    check("backend /version git_commit", bool(version.get("git_commit")),
          str(version.get("git_commit"))[:7])

    status, _, body = fetch(args.api + "/api/v1/papers/catalog")
    streams = json.loads(body).get("streams", []) if status == 200 else []
    total = sum(s["paper_count"] for s in streams)
    real = sum(s["real_paper_count"] for s in streams)
    sample = sum(s["demo_paper_count"] for s in streams)
    check("catalog split adds up", total == real + sample and total > 0,
          f"total={total} real={real} sample={sample}")

    cases = [
        ("pdf_preview", {"query": "show paper pdf",
                         "subject": "Database Management Systems", "language": "hi"}),
        ("math_graph", {"query": "year wise graph"}),
        ("flowchart", {"query": "7-day revision plan"}),
        ("predicted_paper", {"query": "predicted paper", "language": "te"}),
    ]
    for component, payload in cases:
        status, _, body = fetch(args.api + "/api/v1/ai/structured", payload)
        data = json.loads(body) if status == 200 else {}
        types = [c.get("type") for c in data.get("components", [])]
        check(f"structured {component}", status == 200 and component in types,
              ",".join(types))
        check(f"structured {component} sample warning", "warning" in types)

    print("\n" + ("ALL CHECKS PASSED" if not failures else f"FAILED: {failures}"))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
