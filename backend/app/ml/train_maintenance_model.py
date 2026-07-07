"""
Predictive Maintenance — binary classifier.

Target: will this vehicle need a service visit in the next 30 days?

Feature construction strategy (this is the part that actually matters for a
believable ML story, not just "call .fit()"):

We can't just use each vehicle's CURRENT state as one training row — that gives us
~7,000 rows with a single snapshot in time per vehicle and no way to represent
"how does risk evolve as a vehicle ages". Instead we build multiple time-snapshots
per vehicle (every ~90 days across its ownership history), compute what its
mileage/age/service-history would have looked like AT that snapshot date, and
label it based on whether a real service event occurred in the 30 days after.
This is standard practice for predictive-maintenance / churn-style problems
and produces a properly sized, temporally honest training set.

Train/test split is by vehicle ID (not by row) to prevent leakage — the same
vehicle's snapshots never appear in both train and test.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import pandas as pd
import numpy as np
import joblib
import mlflow
from datetime import date, timedelta
from sklearn.model_selection import GroupShuffleSplit
from sklearn.metrics import roc_auc_score, precision_score, recall_score, f1_score, average_precision_score
import lightgbm as lgb

from app.db.session import SessionLocal
from app.models import models as m

TODAY = date(2026, 7, 1)
SNAPSHOT_INTERVAL_DAYS = 90
LABEL_HORIZON_DAYS = 30
ARTIFACT_DIR = os.path.join(os.path.dirname(__file__), "artifacts")
os.makedirs(ARTIFACT_DIR, exist_ok=True)


def build_dataset():
    db = SessionLocal()
    try:
        vehicles = pd.read_sql(db.query(m.Vehicle).statement, db.bind)
        service = pd.read_sql(db.query(m.ServiceRecord).statement, db.bind)
        orders = pd.read_sql(db.query(m.ProductionOrder).statement, db.bind)
        inspections = pd.read_sql(db.query(m.QualityInspection).statement, db.bind)
        models_df = pd.read_sql(db.query(m.VehicleModel).statement, db.bind)
    finally:
        db.close()

    vehicles = vehicles[vehicles["sale_date"].notna()].copy()
    vehicles["sale_date"] = pd.to_datetime(vehicles["sale_date"])
    service["date"] = pd.to_datetime(service["date"])

    # batch-level defect rate (originating production order quality signal)
    order_defect = inspections.groupby("production_order_id")["defect_count"].mean().rename("batch_defect_rate")
    vehicles = vehicles.merge(order_defect, left_on="production_order_id", right_index=True, how="left")
    vehicles["batch_defect_rate"] = vehicles["batch_defect_rate"].fillna(0.0)

    vehicles = vehicles.merge(models_df[["id", "name", "type"]], left_on="model_id", right_on="id", suffixes=("", "_model"))
    vehicles = vehicles.rename(columns={"name": "model_name", "type": "vehicle_type"})
    # SQLAlchemy's Enum type re-hydrates raw strings back into Python Enum instances even on
    # engine-level execution, so str(x) would give "VehicleType.ICE" instead of "ICE" — normalize.
    vehicles["vehicle_type"] = vehicles["vehicle_type"].apply(lambda x: x.value if hasattr(x, "value") else x)

    service_by_vehicle = {vid: g.sort_values("date") for vid, g in service.groupby("vehicle_id")}

    rows = []
    for v in vehicles.itertuples():
        days_owned = (pd.Timestamp(TODAY) - v.sale_date).days
        if days_owned < SNAPSHOT_INTERVAL_DAYS:
            continue
        daily_mileage_rate = v.mileage / max(days_owned, 1)
        svc_hist = service_by_vehicle.get(v.id, pd.DataFrame(columns=["date", "cost"]))

        snapshot_ages = list(range(SNAPSHOT_INTERVAL_DAYS, days_owned - LABEL_HORIZON_DAYS, SNAPSHOT_INTERVAL_DAYS))
        for age_days in snapshot_ages:
            snap_date = v.sale_date + pd.Timedelta(days=age_days)
            mileage_at_snap = daily_mileage_rate * age_days

            past = svc_hist[svc_hist["date"] <= snap_date] if not svc_hist.empty else svc_hist
            past_service_count = len(past)
            past_service_cost = past["cost"].sum() if not past.empty else 0.0
            days_since_last_service = (snap_date - past["date"].max()).days if not past.empty else age_days

            future_window_end = snap_date + pd.Timedelta(days=LABEL_HORIZON_DAYS)
            future = svc_hist[(svc_hist["date"] > snap_date) & (svc_hist["date"] <= future_window_end)] if not svc_hist.empty else svc_hist
            label = 1 if len(future) > 0 else 0

            rows.append({
                "vehicle_id": v.id,
                "age_days": age_days,
                "mileage": round(mileage_at_snap, 1),
                "vehicle_type": v.vehicle_type,
                "model_name": v.model_name,
                "batch_defect_rate": v.batch_defect_rate,
                "past_service_count": past_service_count,
                "past_service_cost": round(past_service_cost, 2),
                "days_since_last_service": days_since_last_service,
                "label_service_next_30d": label,
            })

    return pd.DataFrame(rows)


def train():
    print("Building snapshot dataset...")
    df = build_dataset()
    print(f"Dataset shape: {df.shape}, positive rate: {df['label_service_next_30d'].mean():.3f}")

    df = pd.get_dummies(df, columns=["vehicle_type", "model_name"], drop_first=True)
    feature_cols = [c for c in df.columns if c not in ("vehicle_id", "label_service_next_30d")]

    X = df[feature_cols]
    y = df["label_service_next_30d"]
    groups = df["vehicle_id"]

    splitter = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)
    train_idx, test_idx = next(splitter.split(X, y, groups))
    X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
    y_train, y_test = y.iloc[train_idx], y.iloc[test_idx]

    mlflow_db_path = os.path.join(os.path.dirname(__file__), "..", "..", "mlflow.db")
    mlflow.set_tracking_uri(f"sqlite:///{mlflow_db_path}")
    mlflow.set_experiment("predictive_maintenance")

    with mlflow.start_run(run_name="lightgbm_maintenance_classifier"):
        params = dict(
            n_estimators=300, learning_rate=0.05, max_depth=6,
            num_leaves=31, min_child_samples=20, random_state=42,
            class_weight="balanced",
        )
        mlflow.log_params(params)

        clf = lgb.LGBMClassifier(**params)
        clf.fit(X_train, y_train)

        y_pred_proba = clf.predict_proba(X_test)[:, 1]
        y_pred = (y_pred_proba >= 0.5).astype(int)

        metrics = {
            "roc_auc": roc_auc_score(y_test, y_pred_proba),
            "avg_precision": average_precision_score(y_test, y_pred_proba),
            "precision": precision_score(y_test, y_pred, zero_division=0),
            "recall": recall_score(y_test, y_pred, zero_division=0),
            "f1": f1_score(y_test, y_pred, zero_division=0),
        }
        mlflow.log_metrics(metrics)
        print("Test metrics:", {k: round(v, 4) for k, v in metrics.items()})

        joblib.dump({"model": clf, "feature_cols": feature_cols}, f"{ARTIFACT_DIR}/maintenance_model.joblib")
        mlflow.log_artifact(f"{ARTIFACT_DIR}/maintenance_model.joblib")

        # SHAP explainability — global feature importance saved for the API/frontend to surface
        import shap
        explainer = shap.TreeExplainer(clf)
        sample = X_test.sample(min(500, len(X_test)), random_state=42)
        shap_values = explainer.shap_values(sample)
        sv = shap_values[1] if isinstance(shap_values, list) else shap_values
        mean_abs_shap = np.abs(sv).mean(axis=0)
        importance = pd.Series(mean_abs_shap, index=feature_cols).sort_values(ascending=False)
        importance.to_csv(f"{ARTIFACT_DIR}/maintenance_shap_importance.csv")
        print("\nTop SHAP feature importances:")
        print(importance.head(8))

    print(f"\nModel saved to {ARTIFACT_DIR}/maintenance_model.joblib")
    return metrics


if __name__ == "__main__":
    train()
