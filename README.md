# AutoIntel Motors — Digital Twin Analytics Platform

A full-stack enterprise analytics platform for a fictional automotive manufacturer,
built to demonstrate Data Analyst, Data Scientist, Data Engineer, and Business
Analyst skills in one cohesive, runnable product — not four disconnected demos.

**Live capabilities:** a normalized 10-table relational schema with realistic
causal relationships, a FastAPI backend with JWT auth and role-based access,
two production-trained ML models (LightGBM sales forecasting + LightGBM
predictive-maintenance classifier with SHAP explainability), and a Streamlit
dashboard layer — all Dockerized behind a single `docker-compose up`.

---

## Why this project is scoped the way it is

An earlier draft of this spec called for 25+ tables, ten-plus ML models, Airflow,
Redis, Power BI, and eight user roles — the kind of platform real companies build
with teams of dozens over a year or more. Building that shallowly (files that
exist but that nobody can defend in an interview) would be worse than not having
it. This project instead goes deep on a smaller, causally-connected core:

- **10 tables**, not 25 — but every table has real foreign keys and the
  relationships actually drive each other (see [Data Model](#data-model) below).
- **3 ML models**, not ten — all properly validated (group-aware or stratified
  train/test splits, walk-forward backtesting or held-out evaluation, SHAP
  explainability), not just `.fit()` calls.
- Everything cut from the original spec (fleet telematics, battery health,
  warranty claims, insurance, Airflow orchestration, Power BI, RBAC across 8
  roles) is listed in [Roadmap](#roadmap--descoped-features) as deliberate,
  documented future work — not a gap that was missed.

---

## Architecture

```mermaid
flowchart LR
    subgraph Client
        UI[Streamlit Dashboard]
    end
    subgraph API["FastAPI Backend"]
        AUTH[JWT Auth]
        ROUTERS[REST Routers:<br/>Executive / Sales / Manufacturing / Maintenance]
        ML[ML Inference:<br/>Forecast + Risk Scoring]
    end
    subgraph Data
        PG[(PostgreSQL)]
        ARTIFACTS[(Trained Model<br/>Artifacts)]
    end
    subgraph Training["Offline Training (MLflow-tracked)"]
        T1[train_forecast_model.py]
        T2[train_maintenance_model.py]
    end

    UI -- HTTPS/JSON --> AUTH --> ROUTERS
    ROUTERS --> PG
    ROUTERS --> ML
    ML --> ARTIFACTS
    T1 --> ARTIFACTS
    T2 --> ARTIFACTS
    T1 -. reads history .-> PG
    T2 -. reads history .-> PG
```

## Data Model

Every table connects into a real business chain, not isolated entities:

```mermaid
erDiagram
    VEHICLE_MODELS ||--o{ VEHICLES : "is model of"
    VEHICLE_MODELS ||--o{ PRODUCTION_ORDERS : "produced as"
    FACTORIES ||--o{ PRODUCTION_ORDERS : "manufactures"
    SUPPLIERS ||--o{ PRODUCTION_ORDERS : "supplies parts for"
    PRODUCTION_ORDERS ||--o{ VEHICLES : "yields"
    PRODUCTION_ORDERS ||--o{ QUALITY_INSPECTIONS : "inspected via"
    CUSTOMERS ||--o{ VEHICLES : "owns"
    VEHICLES ||--|| SALES : "sold as"
    DEALERS ||--o{ SALES : "sold by"
    VEHICLES ||--o{ SERVICE_RECORDS : "serviced via"
```

**The causal chain that makes this a "digital twin" rather than a random schema:**

`Supplier reliability` → `Production delay_days` → `Quality defect_count` →
`Vehicle service risk` → `Warranty/service cost`. These aren't independently
random columns — they're generated with real statistical correlation (verified:
supplier reliability vs. delay r = **-0.65**; mileage vs. service frequency
r = **0.70**) so that dashboards and ML models built on top of them reflect an
actual (simulated) business, not noise with column names.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Database | PostgreSQL + SQLAlchemy ORM |
| Backend | FastAPI, JWT auth, Pydantic |
| ML | LightGBM, scikit-learn, SHAP, MLflow |
| Frontend | Streamlit + Plotly |
| Data generation | pandas, NumPy, Faker |
| Testing | Pytest |
| Deployment | Docker, docker-compose |

---

## Quick Start (Docker — recommended)

```bash
git clone <your-repo-url>
cd autointel
cp .env.example .env
docker-compose up --build
```

First boot generates ~44,000 rows of seed data and loads them into Postgres
automatically (takes 1-2 minutes). Subsequent restarts skip seeding.

- **Dashboard:** http://localhost:8501
- **API docs (Swagger):** http://localhost:8000/docs
- **Demo logins:** `executive` / `exec12345`  ·  `analyst` / `analyst12345`

## Quick Start (Local, no Docker)

```bash
# 1. Backend
cd backend
python3 -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
python3 ../scripts/generate_seed_data.py
python3 ../scripts/seed_db.py                      # uses local SQLite by default
uvicorn app.main:app --reload

# 2. Frontend (new terminal)
cd frontend
pip install -r requirements.txt
streamlit run Home.py
```

By default the backend uses SQLite (`autointel_dev.db`) when no `DATABASE_URL`
is set, so you can run everything locally without installing Postgres.

---

## ML Models

### 1. Sales Forecasting (`app/ml/train_forecast_model.py`)
LightGBM regressor on calendar + lag features (36 months of history), validated
with **walk-forward (expanding-window) backtesting** rather than a random split
— appropriate for a temporal problem where a random split would leak future
information into training. Backtest MAPE ≈ 19% on this fast-growing synthetic
company's revenue series. Forecasts are served recursively with confidence
bands that widen with horizon, reflecting compounding forecast error.

### 2. Predictive Maintenance (`app/ml/train_maintenance_model.py`)
LightGBM binary classifier predicting whether a vehicle needs service in the
next 30 days. Built from **time-snapshot feature engineering** (every vehicle
contributes multiple historical snapshots, not just its current state) with a
**group-aware train/test split by vehicle ID** to prevent leakage. Test set:
ROC-AUC 0.67, precision 0.42, recall 0.56 — tuned toward recall, appropriate for
a "don't miss vehicles that need service" use case. SHAP explains that batch
defect rate, time since last service, and mileage are the top risk drivers.

Both models are tracked with MLflow (`mlflow.db`, viewable via `mlflow ui`).

### 3. Customer Churn (`app/ml/train_churn_model.py`)
LightGBM binary classifier predicting whether a customer will never make a
repeat purchase. Uses a **90-day decision window** for features (only
information available shortly after the first sale — vehicle price, model
type, originating batch defect rate, early service activity) and a
**540-day label horizon** (a customer must have had ~18 months to plausibly
return before being labeled at all — customers still inside that window are
correctly treated as censored, not "not churned"). Test set: ROC-AUC 0.71,
precision 0.66, recall 0.63. SHAP confirms the top churn driver by a wide
margin is the batch defect rate of the customer's first vehicle — the same
supplier→quality chain that drives the maintenance model, now shown to also
drive retention.

All three models are tracked with MLflow (`mlflow.db`, viewable via `mlflow ui`).

---

## Testing

```bash
cd backend
pytest tests/ -v
```

Tests run against an isolated SQLite test database and cover auth, RBAC
enforcement, and each core analytics endpoint.

---

## Project Structure

```
autointel/
├── backend/
│   ├── app/
│   │   ├── core/        # config, JWT auth/security
│   │   ├── db/          # SQLAlchemy session
│   │   ├── models/      # ORM models (10 tables)
│   │   ├── schemas/     # Pydantic response models
│   │   ├── routers/     # REST endpoints by domain
│   │   ├── ml/          # training scripts + inference + artifacts
│   │   └── main.py
│   ├── tests/
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── Home.py           # login + overview
│   ├── pages/            # Executive / Sales / Manufacturing / Maintenance
│   ├── api_client.py
│   └── Dockerfile
├── scripts/
│   ├── generate_seed_data.py
│   └── seed_db.py
├── docs/
├── docker-compose.yml
└── README.md
```

---

## Roadmap / Descoped Features

Listed here deliberately, as designed-for-but-not-built extensions — this is
the honest map of what a v2 would add, matching the original enterprise spec:

- **Fleet & EV intelligence**: telematics, battery health scoring, charging
  session analytics — would attach to `vehicles` via new `fleet_vehicles`,
  `battery_health`, and `charging_sessions` tables.
- **Warranty claims & insurance** as first-class tables (currently folded into
  `service_records.cost`).
- **Marketing campaigns & attribution.**
- **Apache Airflow** for scheduled retraining instead of manual script runs.
- **Redis caching** for hot dashboard queries.
- **Power BI** as an alternative BI layer alongside Streamlit.
- **Full 8-role RBAC** (currently Executive/Analyst) — Factory Manager, Sales
  Manager, Fleet Manager, Maintenance Engineer roles with scoped dashboards.
- **PDF/Excel report export** for the reports listed in the original spec.
- **AI assistant** — a natural-language layer over the existing REST API
  (the API surface already answers the business questions; this would add
  an LLM router to translate free-text questions into the right endpoint calls).

## License

MIT — see [LICENSE](LICENSE).
