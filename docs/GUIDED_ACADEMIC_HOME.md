# Guided academic homepage and study workflow

This frontend release connects the academic homepage to existing paper, search, AI and practice routes. It does not modify the API, database, authentication or storage.

## Behavior

- Save course, specialization, semester and subject through the shared academic picker. Changing a parent field clears incompatible child fields.
- Merge the existing academic directory with actual approved-paper metadata returned by the API. Distinguish true empty data from loading or unavailable counts.
- Browse or search within a chosen academic scope; never silently substitute papers from another specialization. Paper analysis and scoped practice require approved papers in that scope; the AI assistant receives up to six explicit paper IDs when appropriate.
- Make general AI questions, library search and general practice distinct from paper-based analysis.
- Keep recently added approved papers, saved papers, study continuation and local review history discoverable. Review history is browser-local, not a cloud-backed academic progress record.
- Preserve native mobile and desktop navigation, reduced-motion behavior and existing backend payload shapes.

## Verification (local)

Vite production build passed. ESLint: 0 errors with 99 warnings. Node test suite: 8 passed (including academic catalog, scope matching, storage and attachment tests; existing math harness covers 10 cases). Chromium smoke tests passed at 1440px and 390px for dependent selections, scoped paper IDs, review persistence and search. Existing responsive smoke passed at 10 viewports (320, 360, 390, 430, 768, 1024, 1280, 1440, 1920 and 844×390 landscape), including API failure navigation. No tested horizontal overflow or uncaught page-level errors. Browser tests use synthetic fixtures, not production records.

Run from smartpyq-frontend:

```bash
npm ci
npm run lint
npm test
VITE_BACKEND_URL=https://smartpyq-backend.onrender.com npm run build
npm install --no-save --package-lock=false playwright
npx playwright install chromium
npm run preview -- --host 127.0.0.1 --port 4173
# In another terminal:
node tests/home-logic-smoke.cjs
node tests/responsive-smoke.cjs
```

No new runtime dependencies or third-party source assets. The existing API is the source of truth for approved papers. The release cannot create missing question papers, guarantee AI answer accuracy, or prove real-user Core Web Vitals. The smoke suite does not test a real signed-in session or submit production AI messages. Maintain the existing production environment and use a branch-specific isolated preview backend. Follow the prior documented rollback procedure if necessary.
