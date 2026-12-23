# SmartPYQ production operations

- **Vercel** hosts the React application, which calls the public Render FastAPI origin over HTTPS.
- **Render** hosts the single application worker and reads a private `DATABASE_URL` from its environment. The PostgreSQL server is Neon; the original Render database is not used for live traffic.
- **Neon** stores paper metadata, extracted questions, analyses, accounts, and recorded activity.
- **Supabase** stores original PDFs/images and paper-version objects in the private `question-papers` bucket. Database backups do not contain these bytes.
- The AI provider is called only through the backend. Approval schedules immediate indexing; periodic recovery handles missed approvals. No laptop is needed for the hosted app.

## Private file backup

From the repository root on a trusted machine with Python 3.10+, run:

```powershell
python -m app.scripts.backup_supabase_storage
```

Use the server-side Supabase service-role/secret key from your own project's dashboard (never the publishable key). The prompt hides input. The script only lists and downloads; it checks the inventory before and after copying, verifies object byte counts, and reopens the ZIP to verify per-object SHA-256. Its default Windows destination is `%LOCALAPPDATA%\SmartPYQ-Backup`. Keep the archive on encrypted storage and a second private copy. Never commit the archive or the credential. Keep the database dump separately and verify that every referenced object key exists in the archive manifest before deleting anything.

## Gemini key rotation

1. In Google AI Studio, create a replacement key in the existing authorized project. Do not create a paid service.
2. In Render's SmartPYQ backend service Environment settings, replace only `GEMINI_API_KEY` using the secure input, then save and deploy. Never put the new key in GitHub, Vercel, frontend, or chat.
3. Verify `/ready`, a real assistant answer, and image OCR. Only after successful verification, revoke the exposed old key in the provider console.
4. Existing historic logs may still contain the revoked credential; logging changes prevent future leaks but cannot retroactively remove old logs.

## Monitoring

Check Render Events and Metrics for OOM restarts; Neon Monitoring for monthly compute/storage; and API readiness at `https://smartpyq-backend.onrender.com/ready`. Take a weekly verified PostgreSQL dump using the direct Neon host and verified TLS, plus the private storage archive. Keep both in encrypted storage. Do not run health probes constantly just to prevent free-tier suspension.
