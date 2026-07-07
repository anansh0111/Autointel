# Deployment Guide

## Local (Docker) — recommended for demos

```bash
cp .env.example .env
docker-compose up --build
```

That's the whole deployment. See the main [README](../README.md#quick-start-docker--recommended)
for URLs and demo credentials.

## Cloud deployment (Render + Streamlit Community Cloud)

This mirrors the pattern used for the ForgeGuard project — backend on Render,
frontend on a separate host, connected via `API_BASE_URL`.

### 1. Backend + Postgres on Render

1. Push this repo to GitHub.
2. In Render: **New → PostgreSQL** — create a database, copy its **Internal
   Database URL**.
3. In Render: **New → Web Service** — connect the repo, set:
   - **Root directory:** `backend`
   - **Build command:** `pip install -r requirements.txt`
   - **Start command:** `bash entrypoint.sh` (or `uvicorn app.main:app --host 0.0.0.0 --port $PORT` if you've already seeded the DB once)
   - **Environment variables:**
     - `DATABASE_URL` = the Internal Database URL from step 2
     - `SECRET_KEY` = a long random string
     - `CORS_ORIGINS` = `["https://your-frontend-url.streamlit.app"]`
4. First deploy will seed the database automatically (via `entrypoint.sh`).
   Subsequent deploys skip seeding since the DB is no longer empty.

### 2. Frontend on Streamlit Community Cloud

1. In Streamlit Community Cloud: **New app** → point at this repo,
   **main file path:** `frontend/Home.py`.
2. Under **Advanced settings → Secrets**, add:
   ```toml
   API_BASE_URL = "https://your-backend.onrender.com"
   ```
   (Streamlit Cloud injects secrets as environment variables, so
   `os.getenv("API_BASE_URL")` in `api_client.py` picks this up automatically.)
3. Deploy.

### Notes specific to this project

- Render's free-tier Postgres and web services spin down on inactivity —
  the first request after idle may take 30-60s while the instance wakes up.
- Model artifacts (`backend/app/ml/artifacts/*.joblib`) are committed to the
  repo and loaded at inference time — no retraining happens on deploy. If you
  regenerate seed data with different parameters, retrain locally first:
  ```bash
  cd backend
  python3 app/ml/train_forecast_model.py
  python3 app/ml/train_maintenance_model.py
  ```
  then commit the updated `.joblib` files.
- If you change `CORS_ORIGINS`, restart the backend service for it to take effect.
