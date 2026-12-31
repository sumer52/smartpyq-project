---
name: smartpyq-paper-search
description: Find public SmartPYQ Osmania University previous-year question papers and extracted questions, then link to source records for evidence-based revision.
---

# SmartPYQ paper search

Use this read-only guide to help a student identify available published exam papers and questions. Do not submit, alter or approve papers when using this guide.

1. Ask for a subject or topic and, if relevant, course, specialization, semester and year. Do not invent missing academic details.
2. Open the [public library](https://smartpyq-project.vercel.app/pyq) for scoped browsing, or use the [public search](https://smartpyq-project.vercel.app/search) with a URL-encoded `q` parameter. For example: `https://smartpyq-project.vercel.app/search?q=Computer%20Science`.
3. Inspect actual paper and question results. Follow the supplied paper link to distinguish original approved material from demo or model papers. Respect the site's file-access controls.
4. When discussing recurrence, use [Repeated questions](https://smartpyq-project.vercel.app/repeated-questions) and cite distinct source years/papers where shown. If evidence is incomplete, explicitly say so.
5. Report the matching subject, year and paper title with its public link. If there are no matches, say so; try a simpler topic or year or return to the library. Distinguish availability from technical failure.

## Optional machine-readable public catalogue

- `GET https://smartpyq-backend.onrender.com/api/v1/papers/catalog` returns live published-paper availability.
- `GET https://smartpyq-backend.onrender.com/api/v1/search?q=<URL-encoded term>` returns ranked matching public papers and extracted questions, including source links. This endpoint can record missing searches for library improvement; do not send sensitive personal information. Respect rate limits and back off on errors.

Neither endpoint grants access to private PDFs, accounts or administration. Use the public website's source links; never fabricate evidence or assume a model-paper suggestion is a guaranteed exam question.
