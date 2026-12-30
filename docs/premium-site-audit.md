# SmartPYQ premium interaction audit

Scope: public and admin frontend shell, source review, local production bundle,
and read-only baseline inspection of https://smartpyq-project.vercel.app.
Base revision: `e420df70dde118c2402fd37186eb223fee5f163e`.
Workflow: [premium-site-audit](../.agents/skills/premium-site-audit/SKILL.md)
(MIT, upstream acknowledgement in UPSTREAM.md).

## Findings and fixes

The upstream static scan reported **9/9 hints across 101 frontend source
files** before changes. It detects presence rather than correctness. The
live Profile baseline had two nested main landmarks, zero linked tab panels,
four tab stops, and no ArrowRight tab navigation.

| Area | Before | After | Evidence / qualification |
|---|---:|---:|---|
| Press feedback | 1 | 2 | Shared lightweight 120 ms press and focus treatment; no new moving decorative controls. |
| Loading | 1 | 1 | Labelled route loader, matching recent-paper skeletons, repeated-question loading placeholders; no full CLS measurement. |
| Async actions | 1 | 2 | Persistent support feedback, busy status, history delete progress, duplicate-action guard. |
| Destructive actions | 1 | 2 | Confirmation for chat resets, saved-paper removal/bulk clear and local practice history. No server data removed by tests. |
| Menus/dialogs | 1 | 2 | PDF preview uses existing Radix dialog (Escape, outside dismissal, focus trap and return); floating chat Escape. Admin dropdown listener scoped to trigger; admin account not exercised. |
| Tabs/navigation | 1 | 2 | Profile and insights use reusable roving-tabindex tabs, linked panels, Arrow keys/Home/End, existing sliding indicator. |
| Page changes | 1 | 1 | One main landmark across routes and focus/scroll management; existing route transitions preserved. |
| Lists | 1 | 1 | Feedback and selection reflect live results, no unsupported drag/reorder animation. |
| Numbers | 1 | 2 | Tabular digits and short real-value changes, reduced-motion shows final value. |
| Empty/error | 1 | 2 | Distinguish fetch errors from empty history; retry groups/details/search in place. |
| Typography/spacing | 2 | 2 | Preserved SmartPYQ design tokens, typography and brand. |
| Accessibility/speed | 1 | 1 | Landmark/keyboard fixes, reduced-motion policy, no new runtime deps; full assistive technology, contrast, CLS and performance lab audit still pending. |
| **Provisional total** | **13/24** | **20/24** | Qualitative engineering score for reviewed interactions, not a Lighthouse or accessibility compliance score. |

The three most visible improvements: keyboard-accessible sliding section tabs;
stable loading and actionable error feedback; safe paper previews and destructive
actions. The violet theme, academic workflow, AI model, API, authentication,
database, and actual paper catalog remain unchanged.

## Verification

Use `npm ci` and `npm test` from smartpyq-frontend. Build with the configured
backend origin (never credentials): `VITE_BACKEND_URL=https://smartpyq-backend.onrender.com npm run build`.
Launch the preview server and run the following from the frontend.
Browser tests intercept backend calls with synthetic fixtures and must not
submit live requests.

- `node tests/navbar-motion-smoke.cjs` (4 sizes, capsule movement and reduced motion)
- `node tests/responsive-smoke.cjs` (10 sizes, navigation, search, AI attachment, intro and error paths)
- `node tests/premium-audit-smoke.cjs` (375 and 1440, reduced motion, guarded removal, keyboard tabs, failed PDF preview/return focus, failed data retry and chat Escape)
- `node tests/premium-route-smoke.cjs` (29 route variants at 375 and 1440, exactly one main landmark, viewport width, error-free route loading, guest admin redirect)

Specify `CHROME_PATH` if using an installed Chromium. Set `SMARTPYQ_TEST_URL`
to the preview origin; default is http://127.0.0.1:4173.

Limitations: production write/OTP/admin operations are not performed; fixture
testing does not validate actual backend performance or AI answer quality.
Cross-browser, contrast and Lighthouse measurement remain separate verification
requirements. No invented ratings, content counts or test claims.
