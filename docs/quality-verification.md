# SmartPYQ quality verification — 31 December 2026

## Scope and evidence

Baseline was measured on the production deployment of commit `5e94cb882b9205d0d2b15d9b1d553eed3838535c`, using Lighthouse 13.9.1 with Chromium, default simulated mobile throttling and the desktop preset. Each result is one lab run through a restricted network proxy, not real-user field data. Some later runs overlapped browser tests, so performance scores are directional and are not suitable as a definitive before/after comparison. Accessibility scores are automated, not certification. Lighthouse also reports an experimental agentic-browsing category.

| Route | Device | Performance | Accessibility | Best practices | SEO | Agentic browsing | LCP (s) | TBT (ms) | CLS |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `/` | mobile | 60 | 100 | 100 | 100 | 50 | 2.77 | 4134 | 0.001 |
| `/` | desktop | 71 | 100 | 100 | 100 | 50 | 2.03 | 1182 | 0.001 |
| `/pyq` | mobile | 80 | 100 | 100 | 100 | 46 | 1.53 | 446 | 0.122 |
| `/pyq` | desktop | 72 | 100 | 100 | 100 | 50 | 1.54 | 1127 | 0.001 |
| `/search?q=Java` | mobile | 52 | 100 | 100 | 100 | 50 | 3.89 | 2098 | 0.043 |
| `/search?q=Java` | desktop | 67 | 100 | 100 | 100 | 48 | 1.41 | 1116 | 0.087 |
| `/ai` | mobile | 62 | 100 | 100 | 100 | 50 | 1.47 | 3925 | 0.000 |
| `/ai` | desktop | 36 | 100 | 100 | 100 | 50 | 6.42 | 6406 | 0.000 |
| `/practice` | mobile | 65 | 100 | 100 | 100 | 50 | 1.34 | 2122 | 0.043 |
| `/practice` | desktop | 64 | 100 | 100 | 100 | 50 | 1.38 | 2338 | 0.043 |
| `/repeated-questions` | mobile | 64 | 100 | 100 | 100 | 50 | 1.32 | 3044 | 0.032 |
| `/repeated-questions` | desktop | 67 | 100 | 100 | 100 | 50 | 2.13 | 1572 | 0.032 |
| `/profile` | mobile | 82 | 100 | 100 | 100 | 50 | 1.26 | 624 | 0.000 |
| `/profile` | desktop | 75 | 100 | 100 | 100 | 50 | 1.32 | 946 | 0.043 |
| `/admin/login` | mobile | 71 | 100 | 100 | 66 | 50 | 1.41 | 1118 | 0.000 |
| `/admin/login` | desktop | 95 | 100 | 100 | 66 | 50 | 1.40 | 125 | 0.000 |

The admin login intentionally is not crawlable; the 66 SEO score is expected and should not be fixed by indexing the private entry point.

## Findings and remediation

- The production baseline exposed slow main-thread execution and large blocking time; the first mobile homepage run scored 60 and its desktop run scored 71. The PYQ mobile layout shifted when a short route-loading placeholder gave way to the content.
- Remove nested first-paint opacity animations on the library and static information screens; keep the route transition and user-triggered interactions. Reserve a full viewport for lazy route loading.
- Replace the JS scroll spring with native scroll-timeline animation and a passive, frame-coalesced fallback. The bar is hidden under reduced motion.
- Give Question Intelligence filters explicit accessible names and underline the inline report-issue contact link.
- Replace the admin review overlay with a Radix dialog with focus trap, Escape, restored focus, authenticated preview retry, stale-result protection and object URL cleanup.
- Add a real backend login test, including wrong-password and non-admin rejection, and verify the issued token against admin stats, user and review-queue endpoints.

## Testing and limitations

- The isolated SQLite backend tests for login, roles, paper review, publish/reject/stamp, and answer uploads passed **61/61**.
- The browser admin workflow passed in Chromium and Firefox and uses an intercepted disposable API (never production data). It checks guest/non-admin rejection, failed login, successful login/reload, keyboard dialog, mock approval/rejection, protected page access, logout and renewed redirect.
- A production public-route axe sweep covered 29 route/state URLs at two viewport sizes in Firefox (58/58 navigation checks) and Chromium (47/58 completed; local browser process crashed in 11 checks). Findings included unlabeled selects and transient contrast during initial fades. Axe incomplete results need manual review.
- The workflow runs Chromium, Firefox and WebKit with deterministic fixtures and separately benchmarks the live production origin. The fixture checks do not establish production admin authentication or production data integrity. Full manual screen-reader/device testing and real production-admin sign-in remain separate.
- Earlier Lighthouse runs on pull requests targeted the currently deployed **production**, not the candidate branch. Motion-upgrade PRs now skip that job and run fixture-only checks. After an explicitly approved deployment, use the main-branch or manually dispatched workflow for a fresh live result. CI artifacts preserve raw reports and browser evidence. No 100-performance claim is made.

## GitHub-hosted production baseline (PR #30)

[Run 52865454679](https://github.com/sumer52/smartpyq-project/actions/runs/52865454679) used an isolated GitHub-hosted runner for each Lighthouse device and completed all 16 production measurements before the candidate was merged. Prefer this baseline over the earlier proxy run when comparing subsequent CI runs.

| Route | Mobile performance | Desktop performance | Accessibility M/D | Best practices M/D | SEO M/D |
| --- | ---: | ---: | ---: | ---: | ---: |
| `/` | 98 | 96 | 100/100 | 100/100 | 100/100 |
| `/pyq` | 88 | 85 | 100/100 | 100/100 | 100/100 |
| `/search?q=Java` | 88 | 88 | 100/100 | 100/100 | 100/100 |
| `/ai` | 91 | 97 | 100/100 | 100/100 | 100/100 |
| `/practice` | 88 | 86 | 100/100 | 100/100 | 100/100 |
| `/repeated-questions` | 87 | 87 | 100/100 | 100/100 | 100/100 |
| `/profile` | 94 | 94 | 100/100 | 100/100 | 100/100 |
| `/admin/login` | 95 | 95 | 100/100 | 100/100 | 66/66 |

All 174 browser route/viewport checks passed in Chromium, Firefox and WebKit with fixtures. Chromium and Firefox admin flows passed; the initial WebKit admin test interrupted navigation before the upload route was ready. The test now waits for the actual upload heading and enabled file input instead of the persistent layout. A fresh run is required to confirm that fix. These checks do not constitute manual WCAG certification or access to real production admin data.

## Re-run

See `.github/workflows/quality-verification.yml`. The cross-browser audit writes per-engine JSON; Lighthouse writes raw JSON reports. Production admin workflows are not invoked by these jobs.
