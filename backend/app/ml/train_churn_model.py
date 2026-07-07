"""
Customer Churn — binary classifier.

Target: will this customer NEVER buy another vehicle from AutoIntel Motors,
given they've had a fair chance to?

Label construction (this is the leakage-sensitive part):
  - decision_point = first_purchase_date + 90 days. Features are computed using
    ONLY information available as of that point (their first vehicle's price/
    model/batch quality, and any service visits within that 90-day window).
    Anything after decision_point — including whether/when they bought again —
    is exactly what we're trying to predict, so it must never leak into features.
  - horizon = 540 days after first purchase (~18 months). A customer is only
    labeled if TODAY >= first_purchase_date + horizon, i.e. they've had enough
    time to plausibly return. Customers still inside that window are censored
    (outcome not yet determined) and excluded from training — same idea as
    survival analysis, and the honest way to handle it rather than mislabeling
    a recent customer "churned" just because they haven't bought again *yet*.
  - label = 1 (churned) if no second purchase occurred by TODAY; 0 (retained)
    if a second purchase occurred at any point after decision_point.

Train/test split is stratified (not grouped — each customer contributes exactly
one row here, unlike the maintenance model's multi-snapshot design).
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import pandas as pd
import numpy as np
import joblib
import mlflow
from datetime import date
from sklearn.model_selection import train_test_split
from sklearn.metrics import roc_auc_score, precision_score, recall_score, f1_score, average_precision_score
import lightgbm as lgb

from app.db.session import SessionLocal
from app.models import models as m

TODAY = date(2026, 7, 1)
DECISION_WINDOW_DAYS = 90    # feature cutoff: only info from first 90 days of ownership
LABEL_HORIZON_DAYS = 540     # ~18 months — customer must clear this before being labeled
ARTIFACT_DIR = os.path.join(os.path.dirname(__file__), "artifacts")
os.makedirs(ARTIFACT_DIR, exist_ok=True)


def build_dataset():
    db = SessionLocal()
    try:
        customers = pd.read_sql(db.query(m.Customer).statement, db.bind)
        vehicles = pd.read_sql(db.query(m.Vehicle).statement, db.bind)
        service = pd.read_sql(db.query(m.ServiceRecord).statement, db.bind)
        orders = pd.read_sql(db.query(m.ProductionOrder).statement, db.bind)
        inspections = pd.read_sql(db.query(m.QualityInspection).statement, db.bind)
        models_df = pd.read_sql(db.query(m.VehicleModel).statement, db.bind)
        dealers = pd.read_sql(db.query(m.Dealer).statement, db.bind)
        sales = pd.read_sql(db.query(m.Sale).statement, db.bind)
    finally:
        db.close()

    vehicles = vehicles[vehicles["customer_id"].notna()].copy()
    vehicles["sale_date"] = pd.to_datetime(vehicles["sale_date"])
    service["date"] = pd.to_datetime(service["date"])

    order_defect = inspections.groupby("production_order_id")["defect_count"].mean().rename("batch_defect_rate")
    vehicles = vehicles.merge(order_defect, left_on="production_order_id", right_index=True, how="left")
    vehicles["batch_defect_rate"] = vehicles["batch_defect_rate"].fillna(0.0)
    vehicles = vehicles.merge(models_df[["id", "type"]], left_on="model_id", right_on="id", suffixes=("", "_model"))
    vehicles["vehicle_type"] = vehicles["type"].apply(lambda x: x.value if hasattr(x, "value") else x)

    sales_dealer = sales.merge(dealers[["id", "performance_tier"]], left_on="dealer_id", right_on="id", suffixes=("", "_dealer"))
    vehicles = vehicles.merge(
        sales_dealer[["vehicle_id", "performance_tier"]], left_on="id", right_on="vehicle_id", how="left"
    )

    customers = customers.copy()
    customers["segment"] = customers["segment"].apply(lambda x: x.value if hasattr(x, "value") else x)

    rows = []
    for cust in customers.itertuples():
        cust_vehicles = vehicles[vehicles["customer_id"] == cust.id].sort_values("sale_date")
        if cust_vehicles.empty:
            continue

        first = cust_vehicles.iloc[0]
        first_purchase_date = first["sale_date"]
        days_since_first = (pd.Timestamp(TODAY) - first_purchase_date).days

        if days_since_first < LABEL_HORIZON_DAYS:
            continue  # censored — hasn't had enough time to plausibly return yet

        decision_point = first_purchase_date + pd.Timedelta(days=DECISION_WINDOW_DAYS)

        # Label: did they buy a SECOND vehicle (any time after decision point)?
        later_purchases = cust_vehicles[cust_vehicles["sale_date"] > decision_point]
        label_churned = 1 if len(later_purchases) == 0 else 0

        # Features — ONLY from the first vehicle + activity within the 90-day decision window
        svc_in_window = service[
            (service["vehicle_id"] == first["id"]) & (service["date"] <= decision_point)
        ]

        rows.append({
            "customer_id": cust.id,
            "segment": cust.segment,
            "region": cust.region,
            "first_vehicle_price": first["price"],
            "first_vehicle_type": first["vehicle_type"],
            "batch_defect_rate": first["batch_defect_rate"],
            "dealer_tier": first.get("performance_tier") or "STANDARD",
            "early_service_count": len(svc_in_window),
            "early_service_cost": svc_in_window["cost"].sum() if not svc_in_window.empty else 0.0,
            "had_early_unresolved_issue": int((~svc_in_window["resolved"]).any()) if not svc_in_window.empty else 0,
            "label_churned": label_churned,
        })

    return pd.DataFrame(rows)


def train():
    print("Building customer-level churn dataset...")
    df = build_dataset()
    print(f"Dataset shape: {df.shape}, churn rate: {df['label_churned'].mean():.3f}")

    df_enc = pd.get_dummies(df, columns=["segment", "region", "first_vehicle_type", "dealer_tier"], drop_first=True)
    feature_cols = [c for c in df_enc.columns if c not in ("customer_id", "label_churned")]

    X = df_enc[feature_cols]
    y = df_enc["label_churned"]

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)

    mlflow_db_path = os.path.join(os.path.dirname(__file__), "..", "..", "mlflow.db")
    mlflow.set_tracking_uri(f"sqlite:///{mlflow_db_path}")
    mlflow.set_experiment("customer_churn")

    with mlflow.start_run(run_name="lightgbm_churn_classifier"):
        params = dict(
            n_estimators=250, learning_rate=0.05, max_depth=5,
            num_leaves=25, min_child_samples=15, random_state=42,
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

        joblib.dump({"model": clf, "feature_cols": feature_cols}, f"{ARTIFACT_DIR}/churn_model.joblib")
        mlflow.log_artifact(f"{ARTIFACT_DIR}/churn_model.joblib")

        import shap
        explainer = shap.TreeExplainer(clf)
        sample = X_test.sample(min(500, len(X_test)), random_state=42)
        shap_values = explainer.shap_values(sample)
        sv = shap_values[1] if isinstance(shap_values, list) else shap_values
        mean_abs_shap = np.abs(sv).mean(axis=0)
        importance = pd.Series(mean_abs_shap, index=feature_cols).sort_values(ascending=False)
        importance.to_csv(f"{ARTIFACT_DIR}/churn_shap_importance.csv")
        print("\nTop SHAP feature importances:")
        print(importance.head(8))

    print(f"\nModel saved to {ARTIFACT_DIR}/churn_model.joblib")
    return metrics


if __name__ == "__main__":
    train()
