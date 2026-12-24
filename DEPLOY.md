# Deploying SolarSense: Render (API + Postgres) and Vercel (web app)

Needs: a GitHub repo with this code, a Render account and a Vercel account (both sign in with GitHub).
About 15 minutes. Nothing secret is committed; keys go into the hosts' settings.

## 1. Push the code to GitHub

```bash
git remote add origin https://github.com/<you>/solarsense.git
git push -u origin main
```
`backend/.env` (your local Gemini key) is git-ignored and is not pushed.

## 2. Backend on Render

1. Render dashboard → **New → Blueprint** → choose the repo. Render reads `render.yaml` and creates
   `solarsense-api` (Docker web service) and `solarsense-db` (Postgres).
2. When asked for the values marked `sync: false`:
   - `GEMINI_API_KEY`: your Gemini key.
   - `CORS_ORIGINS`: leave as `*` for now; set it to the Vercel URL after step 3.
3. Wait for the first build (5–10 minutes: it installs pvlib, pandas and the solver).
4. Check: open `https://<your-api>.onrender.com/health` → `{"status":"ok"}` and `/status` →
   `"llm_available": true`.

Free-plan notes: the service sleeps after about 15 minutes idle and the next request takes up to a minute
to wake it, so open the app a minute before the demo. The free Postgres database expires after 30 days.

## 3. Frontend on Vercel

1. Vercel → **Add New → Project** → import the repo.
2. **Root Directory:** `frontend`. Framework: Vite (from `frontend/vercel.json`).
3. Environment variable `VITE_API_URL` = `https://<your-api>.onrender.com` (no trailing slash).
4. Deploy, then copy the URL (e.g. `https://solarsense.vercel.app`).
5. Back on Render, set `CORS_ORIGINS` to that URL and redeploy the API.

## 4. Replan check

The replan check runs when something POSTs to `/events` (for example, via `scripts/tick.py` with
`SOLARSENSE_API_URL` and `SOLARSENSE_EVENTS_SECRET` set). The demo's **Inject cloud** button triggers
the same check instantly.

The scheduled GitHub Actions hourly check workflow has been removed.

## 5. Verify

```bash
cd frontend
E2E_BASE_URL=https://<your-app>.vercel.app npx playwright test
```
This runs the browser suite against the live site, including the Advisor test (Gemini is available there).

## Switching providers or hosts later

- `LLM_PROVIDER=bedrock` uses Claude on Amazon Bedrock instead of Gemini.
- `DATABASE_URL` empty + `TABLE_NAME` set uses DynamoDB; both empty uses a local SQLite file.
- The AWS deployment path (`infra/template.yaml`, `make deploy`) still works with the same image.
