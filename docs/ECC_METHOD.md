# ECC method applied to SmartPYQ (2027-01-01)

Source reviewed read-only: https://github.com/affaan-m/ECC (MIT License,
Copyright (c) 2026 Affaan Mustafa). No ECC code, installers, hooks, skills or
MCP configs were copied or run. Only the working method was adopted, in our
own words, because the useful parts are discipline, not code.

## Adopted

- **Specialized review passes instead of one general look.** Separate passes
  for security, tests, performance/accessibility and dead code, each with its
  own evidence list before any fix.
- **Security scanning as a habit.** Grep-level sink scan (deserialization,
  shell, raw SQL, HTML sinks, hardcoded secrets) on every change; findings
  fixed with a regression test, safe patterns recorded as safe so they are not
  re-litigated (KaTeX `trust: false`, list-form subprocess, parameterized SQL
  placeholders).
- **Automated verification before claiming done.** Full backend suite +
  frontend tests + production build, then `scripts/verify_production.py`
  against the live site after any promotion.
- **Persistent project memory.** `AGENTS.md` in the repo root records the
  rules and landmines a future session must not rediscover the hard way.
- **Token/scope discipline.** One sequenced queue, smallest evidence-based
  fix, no drive-by refactors, report exact test counts.

## Rejected (with reasons)

- **ECC installers / plugin / hooks** — untrusted code execution in this repo
  for no SmartPYQ benefit; the method works without them.
- **Wholesale MCP configs and agent/skill packs** — large unreviewed surface,
  mostly for other harnesses (Claude Code/Codex/Cursor); copying them would
  add waste the user asked to remove, not value.
- **Instincts/continuous-learning automation** — opaque state that changes
  behaviour between sessions; explicit `AGENTS.md` notes are reviewable.
- **Paid ECC Pro / GitHub App** — user stays on free infrastructure.

## Findings from the first pass (this branch)

1. Redis cache used `pickle.loads` on stored values — a writable/compromised
   cache would mean code execution. Now JSON-only; non-JSON entries are a
   cache miss. Regression tests in `tests/test_cache_security.py`.
2. Cache keys used Python `hash()`, which is randomized per process, so chat
   and search caches never hit across restarts/workers. Now SHA-256 based
   `stable_cache_key`.
3. Two bare `except:` blocks narrowed to `except Exception`.
4. Added `scripts/verify_production.py` (read-only live checks) and
   `AGENTS.md` project rules.
5. Checked and already safe: KaTeX rendering (`trust: false`, bounded
   expansion), virus-scan subprocess (list form, timeouts), duplicate-group
   SQL (bound parameters), footer external links (`rel="noopener
   noreferrer"`), intro image (decorative `alt=""`, aria-hidden), skip link,
   focus-visible outlines, lazy routes, backend preconnect.
6. Not run: `npm audit` (registry policy in this environment returns 403 for
   the audit endpoint) — run it in CI or locally before the next release.
