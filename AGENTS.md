# SmartPYQ — project rules for agents and developers

Persistent project memory (ECC method, see docs/ECC_METHOD.md). Keep short;
update when a rule or landmine changes.

## Product honesty (non-negotiable)

- Sample papers are labelled with one small "Sample" badge + the notice
  "Sample paper — not a real Osmania University paper." Never remove the
  label, never present sample/predicted content as real, never fabricate
  papers, questions, citations or reviews.
- Real papers rank before sample papers everywhere; repeated-question and AI
  evidence excludes sample papers (warning shown when sample evidence is in
  view). Predicted paper always carries its not-a-guarantee label, including
  in exports and every language (en/hi/hinglish/te).
- Structured AI components are a closed registry, validated on both sides.
  No HTML/JS/eval from model or user input; KaTeX stays `trust: false`.

## Design decisions (user-set, do not re-litigate)

- Copper & Brass matte neutral dark theme `#151515`; copper actions `#C18B6B`, champagne selected navigation `#B9AA91`, brass academic icons `#C6A35F`. Lucide icons, matte surfaces, no decorative glow. Mineral graphite canvas: neutral gray (#2B2B2B) without brown, blue or purple undertones and very faint edge-only dot ruling on desktop; solid quiet reading surfaces, mobile texture disabled. One font everywhere: IBM Plex Sans Variable.
- Practice section removed (`/practice` redirects to `/pyq`). First-visit
  intro: ~1s, first visit only, reduced-motion skips it.

## Production safety

- Branch + preview first; production merge/deploy only with explicit user
  approval. Record rollback (Vercel deployment id, Render deploy id, main
  SHA, catalog counts) before merging.
- Catalog today: 2,297 papers = 2 real + 2,295 sample, 66 questions.
  `SEED_DEMO_CATALOG=false` and `ENABLE_DEMO_ACCOUNT=false` in production;
  seeding/updating sample data is a separate approved step, never a side
  effect of a deploy.
- No production data deletion, no DB migration, no paid service without
  explicit approval. pgvector/semantic search is pending that approval.
- After promotion run `python3 scripts/verify_production.py` and report
  exact results; label visual/Lighthouse checks honestly if not run.

## Code rules

- Cache values are JSON only (never pickle); cache keys use
  `stable_cache_key`, never built-in `hash()`.
- No bare `except:`; subprocess in list form with timeouts; SQL always bound
  parameters.
- Every fix gets a regression test; run the full backend suite
  (`python -m pytest -q`) and frontend tests (`npm test`) + build, and
  report the exact counts a run produced.
- Secrets only via environment/secure entry, never in code, docs or chat.
