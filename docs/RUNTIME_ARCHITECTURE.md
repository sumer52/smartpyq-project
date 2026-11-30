# SmartPYQ — Runtime Architecture

High-level runtime view derived from the repository. The highlighted route follows a paper analysis request from the browser through PDF retrieval and persistence. The student-facing app is public; admin endpoints add JWT/role checks where required.

```mermaid
flowchart LR
  subgraph Client["User device - public trust boundary"]
    User["Student or admin"]
    SPA["React + Vite SPA"]
    User --> SPA
  end

  subgraph Delivery["Frontend delivery - Vercel"]
    Static["Static app hosting"]
  end

  subgraph Runtime["Application runtime - Render"]
    API["FastAPI app + middleware"]
    Domain["Routers + domain services"]
    Extract["PDF question extraction"]
    Analyze["Similarity + exam insights"]
    API --> Domain --> Extract --> Analyze
  end

  subgraph Managed["Managed data services - Supabase trust boundary"]
    Files["Supabase Storage - question-papers"]
    DB[("PostgreSQL - metadata + questions + results")]
  end

  Static -->|serves SPA bundle| SPA
  SPA -->|HTTPS API request| API
  Analyze -->|persist analysis results| DB
  Files -->|source PDF| Extract

  classDef primary fill:#d9f3ee,stroke:#087e70,stroke-width:2px,color:#102a2a;
  class SPA,API,Domain,Extract,Analyze,Files,DB primary;
```

## Cards

| Card | Runtime detail |
| --- | --- |
| External AI providers | Gemini and OpenAI-compatible clients are optional backend integrations for chat. They are not on the paper-analysis path shown above. Evidence: `app/utils/ai.py` initializes either provider only when its key is configured. |
| Request controls | FastAPI registers rate limiting, request IDs, security headers, error handling, CORS and trusted-host checks. Evidence: `app/main.py`. |
| Document processing | The analysis service extracts questions from stored PDFs and uses TF-IDF/cosine similarity for similar-question grouping; CPU-bound work is offloaded to a thread. Evidence: `app/services/analysis_service.py`. |
| Deployment configuration | Vercel hosts the SPA; `render.yaml` starts the Python API after Alembic migrations and configures Supabase Storage and a managed database. Production origins/credentials are environment configuration. |
| Other external integrations | SMTP settings and optional Redis/cache configuration exist, but are not required for the primary route represented here. |

## Source evidence

| Diagram claim | Repository evidence |
| --- | --- |
| Browser app is a React/Vite SPA and calls a configured backend origin | `smartpyq-frontend/package.json`; `smartpyq-frontend/src/lib/backendUrl.js` (VITE_BACKEND_URL and shared backend origin) |
| FastAPI application composes middleware and API routers | `app/main.py` lines 112–160 and 205–216 |
| Analysis endpoint loads paper records, extracts questions and supports public analysis | `app/routers/analysis.py` lines 64–79, 152 and 262 onward |
| Similarity processing uses TF-IDF/cosine and a worker thread | `app/services/analysis_service.py` lines 40–60 and 161–166 |
| PostgreSQL is the production database and Supabase Storage holds paper files | `render.yaml` lines 21–24 and 42–53; `app/core/database.py` |
| Render runs the API and applies migrations at startup | `render.yaml` lines 3–13 |
| AI provider integrations are optional and configured by secrets | `app/utils/ai.py` lines 57–86 |

### Scope note

The diagram shows the production deployment described by the current repository configuration. Local development differs: the README documents a local Vite frontend, Uvicorn API, SQLite and local file storage. Runtime choices are configuration-dependent; this is not an inventory of every fallback adapter.
