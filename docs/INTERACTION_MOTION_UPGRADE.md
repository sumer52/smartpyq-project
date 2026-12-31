# SmartPYQ — interaction motion upgrade

Baseline: `5e94cb882b9205d0d2b15d9b1d553eed3838535c` (premium-site interaction audit).
Work branch: `work/interaction-motion-upgrade`. The changes retain the existing SmartPYQ open-book logo, purple/charcoal brand, wording and academic workflows. No project dependencies were added and no production backend was used in testing.

## Implementation
| Requirement | Files / workflow | Coverage and limitations |
|---|---|---|
| Shared motion | `smartpyq-frontend/src/lib/motion.js`, `src/index.css`, shared controls | Reusable small/large springs, immediate press feedback, reduced-motion rules; existing legacy animation variants still exist. |
| 1. Skeleton | `useLoadingHandoff.js`, HomePage, PYQNavigator, PaperPage | 200ms delay, reserved paper geometry and limited opacity stagger; unknown result lengths and variable content cannot guarantee zero layout shift everywhere. |
| 2. Pill | `useSlidingNavPill.js`, `TabContent.jsx` | Interruptible navigation capsule, overlapping local profile/repeated-question panels. |
| 3. Liquid heart | `BookmarkFill.jsx`, saved papers | Adapted to the existing bookmark rather than adding likes. Optimistic device-local persistence with rollback; no invented server sync. |
| 4. Shared element | `AnswerView.jsx`, `ScrollToTop.jsx` | Actual teacher image transition where supported, normal dialog fallback; history scroll restoration. No artificial photo for a paper that has none. |
| 5. Velocity tilt | Not needed | A study document must stay readable and scrollable; tilt adds no useful information. |
| 6. Detents | `selectionFeedback.js`, native academic dropdowns, answer zoom | Native discrete selections and bounded quarter-step image zoom; optional vibration on supported coarse-pointer devices. No custom wheel picker. |
| 7. Number roll | `NumberRoll.jsx` | Only changed visual digits move; final accessible number announced as a whole. |
| 8. Stack recede | `PaperSheet.jsx`, PYQNavigator | Mobile paper preview drag and back-close; desktop existing modal. No cart. |
| 9. Hold confirm | `HoldConfirm.jsx`, Profile, admin, analysis and chat | 1-second hold for destructive actions; keyboard confirmation alternative. No payment flow. |
| 10. Button progress | `ProgressGlyph.jsx`, AI, upload, admin, downloads | Request locks, actual response-gated success, retry on failures. Payment idempotency not applicable. |

The decorative cursor chasing, some heavy card treatments and emoji icons were removed where they distracted from studying. The established purple is part of the brand, not a reason to rebrand the app.

## Test protocol
The browser fixtures use synthetic papers and synthetic authorization, intercept API traffic and point the built app at `http://127.0.0.1:9999`. Neither a production account nor a live database is needed.

From `smartpyq-frontend`:
```sh
npm ci
npm test
npm run lint
VITE_BACKEND_URL=http://127.0.0.1:9999 npm run build
npm run preview -- --host 127.0.0.1 --port 4173
```
In another shell (an existing Playwright Chromium installation or compatible browser executable is required):
```sh
export SMARTPYQ_TEST_URL=http://127.0.0.1:4173
export SMARTPYQ_FIXTURE_API='http://127.0.0.1:9999/**'
export SMARTPYQ_SCREENSHOTS=./test-results/motion
# Optional: export CHROME_PATH=/path/to/existing/chromium
node tests/interaction-motion-smoke.cjs
node tests/mutation-motion-smoke.cjs
node tests/answer-motion-smoke.cjs
node tests/keyboard-motion-smoke.cjs
node tests/motion-performance.cjs
node tests/premium-audit-smoke.cjs
node tests/premium-route-smoke.cjs
node tests/navbar-motion-smoke.cjs
node tests/home-logic-smoke.cjs
node tests/responsive-smoke.cjs
```
For the baseline screenshots, build baseline commit in a separate worktree with the same fixture URL and run the current interaction test with `PHASE=before` against that build.

## Release gates
- 10 frontend unit tests pass; the 33 main phone-width scenarios (390 × 844, normal / 650ms API delay / reduced motion), synthetic admin and upload tests, and final route (29 routes × 2 widths), navbar, home and responsive regression suites passed.
- The answer-image fixture covers normal, slow, reduced and unavailable View Transitions API modes; admin fixtures exercise deletion and save errors/failure, retry and duplicate prevention.
- A headless Chromium recording at 4× CPU slowdown is useful as a regression probe, not a real-phone certification. The recorded average was **39.2 FPS** and p95 frame time **66.6ms**. Do not claim 60 FPS; investigate on the user's physical phone. The earlier headless run was 36.6 FPS.
- Keyboard tab navigation, confirmation, Escape and 25 consecutive Tab presses over each of 24 public/login screens passed with no hidden/inert focus target. Selected action workflows were also checked. An exhaustive keyboard and screen-reader walk-through and full WCAG 4.5:1 / 44px target audit remain release gates.
- Firefox earlier passed selected workflows (tabs, sheet, progress); WebKit could not launch due missing GTK/Graphene runtime libraries. Real iOS Safari behavior and actual device vibration remain unverified.
- Frontend build passed and lint has no errors; existing warnings remain. No backend changes or production migration.
- Local commits are separate and reversible. Do not merge or deploy without an approved remote handoff and preview review.

## Physical phone verification
Use an isolated preview with synthetic data; enable Android Developer Options and USB debugging. Connect a laptop through Chrome remote inspection, Performance recording, CPU setting 'No throttling'. On the actual phone, scroll the 30-paper list, rapidly switch tabs, open/drag/close preview and zoom a teacher answer; stop and inspect dropped frames and frame durations. Aim for steady 16.7ms or better. Repeat with device reduced-motion enabled and throttled network. Test keyboard focus/return with a laptop and a screen reader. Do not use a real student's records or a live admin session.
