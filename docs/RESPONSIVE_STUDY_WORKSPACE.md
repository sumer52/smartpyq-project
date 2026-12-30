# SmartPYQ responsive study workspace

Frontend-only change based on the existing production main branch. The isolated V2 draft PR is not merged or modified. Existing public APIs, databases, storage, authentication and AI request payloads are unchanged.

## Implementation

- Home: compact academic hero; real catalog-derived counts, normalized stream names, accessible course shortcuts even during loading or an API error; mobile course shortcuts before the AI desk.
- Shared chrome: solid Midnight Violet navigation, active links, touch targets, visible keyboard focus, Escape dismissal of account menu; native scrolling and existing view transitions.
- Intro: optional Watch intro / Replay Intro, dynamically imported with loading/cancel affordance; honors reduced motion using existing intro controls; first opted-in viewing remains eligible for anonymous intro analytics.
- Chat: floating widget is imported only after the user opens it, then remains mounted to retain conversation state. Full-page AI assistant and attachments retain their existing code and payloads.
- Effects: a finite desk arrival on fine-pointer/no-reduced-motion devices, CSS hover/press and arrow transitions, static shared reading atmosphere and hover accent. No new animation loop, WebGL, or runtime dependency. Mobile and reduced-motion fallbacks are static apart from essential feedback.
- Footer: immediately visible instead of requiring scroll-triggered opacity transitions.
- PWA: service worker version bump to retire obsolete cached assets. Existing offline shell and server API exclusions preserved.

### Existing libraries retained

| Official GitHub project | Installed version | License | Usage |
|---|---:|---|---|
| [Motion](https://github.com/motiondivision/motion) | 10.18.0 (framer-motion) | MIT | Existing chat, intro and routed UI effects |
| [Lucide](https://github.com/lucide-icons/lucide) | lucide-react 0.294.0 | ISC | Functional icons |
| [Tailwind CSS](https://github.com/tailwindlabs/tailwindcss) | 4.3.3 | MIT | Existing layout and semantic colors |
| [Radix Primitives](https://github.com/radix-ui/primitives) | react-dialog 1.1.23 | MIT | Existing dialog primitive |
| [React Router](https://github.com/remix-run/react-router) | 6.30.1 | MIT | Navigation and native view transitions |

Versions and licenses were checked from installed package manifests. No source code or assets copied from another website or third-party GitHub repository; no dependency installation in the app beyond the existing lockfile.

## Local verification

Production build (Vite) succeeded. ESLint: zero errors, 100 existing warnings after cleanup (baseline 105). Existing Node tests: 4/4 passed. Browser: Chromium 158, synthetic read-only API fixture; 10/10 viewport checks (320, 360, 390, 430, 768, 1024, 1280, 1440, 1920, and 844×390 landscape). Tested search URL, course navigation and fixture-error access, mobile/desktop navigation layout, AI composer, file add/remove, optional intro, desktop deferred floating assistant, profile, contributions, and unauthenticated admin redirect. No page-level JavaScript exceptions and no tested horizontal overflow. These tests did not execute real AI generation, upload a real paper, authenticate as admin, or modify production data.

Reproduce from smartpyq-frontend with Node 20.19+ or 22.12+:

```bash
npm ci
npm run lint
node --test tests/*.test.mjs
VITE_BACKEND_URL=https://smartpyq-backend.onrender.com npm run build
# For browser testing only, install Playwright without changing the lockfile:
npm install --no-save --package-lock=false playwright
npx playwright install chromium
npm run preview -- --host 127.0.0.1 --port 4173
# In a second terminal:
node tests/responsive-smoke.cjs
```

Optional CHROME_PATH selects an existing Chromium executable. The smoke harness intercepts the known production API origin with synthetic data; screenshots are test-only, not real catalog counts.

### Lighthouse 12 laboratory results

Cold local production builds on Chromium 158. Both runs used the same blocked external Google Fonts/backend requests because the executor cannot reach them. Scores are not production field metrics and network-resource console errors affected best practices. Baseline uses the prior homepage, including its automatic intro.

| Metric | Mobile before | Mobile after | Desktop before | Desktop after |
|---|---:|---:|---:|---:|
| Performance | 80 | 93 | 99 | 99 |
| Accessibility | 100 | 100 | 100 | 100 |
| Best practices | 96 | 96 | 96 | 96 |
| SEO | 100 | 100 | 100 | 100 |
| LCP | 2.79 s | 2.85 s | 0.79 s | 0.74 s |
| Total blocking time | 572 ms | 147 ms | 36 ms | 69 ms |
| CLS | 0.019 | 0.007 | 0.000 | 0.001 |

Mobile LCP still exceeds 2.5s; no claim of real-user INP, physical device performance, or cross-browser coverage. The main entry chunk decreased 119.63 → 103.10 kB raw, 34.82 → 28.99 kB gzip; intro and widget split separately. Initial CSS decreased 173.11 → 161.54 kB raw despite added homepage styling. Additional future testing should include real devices, live API/authentication, and Firefox/WebKit.

## Deployment

The existing Vercel project is Git-connected, frontend root smartpyq-frontend. Keep existing production environment variables unchanged and run a preview before merging. The service worker caches shell and static assets only. Revert the frontend commit or roll back to the previous production deployment if a release regression appears.

### Preview gate — December 30, 2026
The initial GitHub preview failed explicitly because the new branch had no preview backend origin. A branch-specific preview variable was set to the already-existing isolated sample staging origin; no production variable, data, or other staging branch was modified. Retried Git-linked preview reached READY and returned HTTP 200. Frontend build, backend pytest, DevTools policy guard and intro CDP checks completed successfully on the tested frontend commit.
