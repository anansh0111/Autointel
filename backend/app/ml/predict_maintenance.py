"""
Scores every currently-owned vehicle's risk of needing service in the next 30 days,
using the classifier trained in train_maintenance_model.py. Features are computed
as of TODAY (not a historical snapshot) — this is the live inference path the
Executive/Maintenance dashboards call.
"""
import os
import joblib
import pandas as pd
import numpy as np
from datetime import date

from app.models import models as m

ARTIFACT_PATH = os.path.join(os.path.dirname(__file__), "artifacts", "maintenance_model.joblib")
TODAY = date(2026, 7, 1)

_cache = None


def _load():
    global _cache
    if _cache is None:
        _cache = joblib.load(ARTIFACT_PATH)
    return _cache


def score_fleet(db, top_n: int = 50, min_age_days: int = 30):
    artifact = _load()
    model = artifact["model"]
    feature_cols = artifact["feature_cols"]

    vehicles = pd.read_sql(db.query(m.Vehicle).statement, db.bind)
    service = pd.read_sql(db.query(m.ServiceRecord).statement, db.bind)
    orders = pd.read_sql(db.query(m.ProductionOrder).statement, db.bind)
    inspections = pd.read_sql(db.query(m.QualityInspection).statement, db.bind)
    models_df = pd.read_sql(db.query(m.VehicleModel).statement, db.bind)

    vehicles = vehicles[vehicles["sale_date"].notna()].copy()
    vehicles["sale_date"] = pd.to_datetime(vehicles["sale_date"])
    vehicles["age_days"] = (pd.Timestamp(TODAY) - vehicles["sale_date"]).dt.days
    vehicles = vehicles[vehicles["age_days"] >= min_age_days]

    order_defect = inspections.groupby("production_order_id")["defect_count"].mean().rename("batch_defect_rate")
    vehicles = vehicles.merge(order_defect, left_on="production_order_id", right_index=True, how="left")
    vehicles["batch_defect_rate"] = vehicles["batch_defect_rate"].fillna(0.0)

    vehicles = vehicles.merge(models_df[["id", "name", "type"]], left_on="model_id", right_on="id", suffixes=("", "_model"))
    vehicles = vehicles.rename(columns={"name": "model_name", "type": "vehicle_type"})
    vehicles["vehicle_type"] = vehicles["vehicle_type"].apply(lambda x: x.value if hasattr(x, "value") else x)

    if not service.empty:
        service["date"] = pd.to_datetime(service["date"])
        svc_agg = service.groupby("vehicle_id").agg(
            past_service_count=("id", "count"),
            past_service_cost=("cost", "sum"),
            last_service_date=("date", "max"),
        )
    else:
        svc_agg = pd.DataFrame(columns=["past_service_count", "past_service_cost", "last_service_date"])

    vehicles = vehicles.merge(svc_agg, left_on="id", right_index=True, how="left")
    vehicles["past_service_count"] = vehicles["past_service_count"].fillna(0).astype(int)
    vehicles["past_service_cost"] = vehicles["past_service_cost"].fillna(0.0)
    vehicles["days_since_last_service"] = vehicles.apply(
        lambda r: (pd.Timestamp(TODAY) - r["last_service_date"]).days if pd.notna(r.get("last_service_date")) else r["age_days"],
        axis=1,
    )

    X = vehicles[["age_days", "mileage", "batch_defect_rate", "past_service_count",
                  "past_service_cost", "days_since_last_service", "vehicle_type", "model_name"]].copy()
    X = pd.get_dummies(X, columns=["vehicle_type", "model_name"], drop_first=True)

    # Align columns to training-time feature set (missing dummy cols = 0, extras dropped)
    for col in feature_cols:
        if col not in X.columns:
            X[col] = 0
    X = X[feature_cols]

    risk_scores = model.predict_proba(X)[:, 1]
    vehicles["risk_score"] = risk_scores
    vehicles["risk_band"] = pd.cut(
        vehicles["risk_score"], bins=[-0.01, 0.3, 0.6, 1.01], labels=["LOW", "MEDIUM", "HIGH"]
    ).astype(str)

    result = vehicles.sort_values("risk_score", ascending=False).head(top_n)
    return [
        {
            "vehicle_id": int(r.id), "vin": r.vin, "model_name": r.model_name,
            "mileage": round(float(r.mileage), 1), "age_days": int(r.age_days),
            "past_service_count": int(r.past_service_count),
            "risk_score": round(float(r.risk_score), 4), "risk_band": r.risk_band,
        }
        for r in result.itertuples()
    ]


def get_feature_importance():
    path = os.path.join(os.path.dirname(__file__), "artifacts", "maintenance_shap_importance.csv")
    if not os.path.exists(path):
        return []
    df = pd.read_csv(path, index_col=0)
    df.columns = ["mean_abs_shap"]
    return df.reset_index().rename(columns={"index": "feature"}).to_dict(orient="records")
