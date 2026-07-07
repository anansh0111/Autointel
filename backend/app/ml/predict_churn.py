"""
Scores every customer whose first purchase is at least DECISION_WINDOW_DAYS old
(so their "first 90 days" features are fully observed) for churn risk — including
customers still inside the label horizon, since the business use case is acting
on risk NOW, not just evaluating past outcomes.
"""
import os
import joblib
import pandas as pd
from datetime import date

from app.models import models as m

ARTIFACT_PATH = os.path.join(os.path.dirname(__file__), "artifacts", "churn_model.joblib")
TODAY = date(2026, 7, 1)
DECISION_WINDOW_DAYS = 90

_cache = None


def _load():
    global _cache
    if _cache is None:
        _cache = joblib.load(ARTIFACT_PATH)
    return _cache


def score_customers(db, top_n: int = 50):
    artifact = _load()
    model = artifact["model"]
    feature_cols = artifact["feature_cols"]

    customers = pd.read_sql(db.query(m.Customer).statement, db.bind)
    vehicles = pd.read_sql(db.query(m.Vehicle).statement, db.bind)
    service = pd.read_sql(db.query(m.ServiceRecord).statement, db.bind)
    orders = pd.read_sql(db.query(m.ProductionOrder).statement, db.bind)
    inspections = pd.read_sql(db.query(m.QualityInspection).statement, db.bind)
    models_df = pd.read_sql(db.query(m.VehicleModel).statement, db.bind)
    dealers = pd.read_sql(db.query(m.Dealer).statement, db.bind)
    sales = pd.read_sql(db.query(m.Sale).statement, db.bind)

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
        if days_since_first < DECISION_WINDOW_DAYS:
            continue  # too new to have observed even the 90-day decision window

        decision_point = first_purchase_date + pd.Timedelta(days=DECISION_WINDOW_DAYS)
        svc_in_window = service[(service["vehicle_id"] == first["id"]) & (service["date"] <= decision_point)]
        has_repeat_already = len(cust_vehicles) >= 2

        rows.append({
            "customer_id": cust.id,
            "customer_name": cust.name,
            "segment": cust.segment,
            "region": cust.region,
            "first_vehicle_price": first["price"],
            "first_vehicle_type": first["vehicle_type"],
            "batch_defect_rate": first["batch_defect_rate"],
            "dealer_tier": first.get("performance_tier") or "STANDARD",
            "early_service_count": len(svc_in_window),
            "early_service_cost": svc_in_window["cost"].sum() if not svc_in_window.empty else 0.0,
            "had_early_unresolved_issue": int((~svc_in_window["resolved"]).any()) if not svc_in_window.empty else 0,
            "vehicles_owned": len(cust_vehicles),
            "already_repeat_customer": has_repeat_already,
        })

    df = pd.DataFrame(rows)
    if df.empty:
        return []

    # Customers who already bought again aren't meaningfully "at risk" in the
    # same sense — exclude from the risk list but keep in the returned count context.
    scoring_df = df[~df["already_repeat_customer"]].copy()

    X = scoring_df[["segment", "region", "first_vehicle_price", "first_vehicle_type",
                    "batch_defect_rate", "dealer_tier", "early_service_count",
                    "early_service_cost", "had_early_unresolved_issue"]].copy()
    X = pd.get_dummies(X, columns=["segment", "region", "first_vehicle_type", "dealer_tier"], drop_first=True)
    for col in feature_cols:
        if col not in X.columns:
            X[col] = 0
    X = X[feature_cols]

    scoring_df["churn_risk_score"] = model.predict_proba(X)[:, 1]
    scoring_df["risk_band"] = pd.cut(
        scoring_df["churn_risk_score"], bins=[-0.01, 0.4, 0.7, 1.01], labels=["LOW", "MEDIUM", "HIGH"]
    ).astype(str)

    result = scoring_df.sort_values("churn_risk_score", ascending=False).head(top_n)
    return [
        {
            "customer_id": int(r.customer_id), "customer_name": r.customer_name,
            "segment": r.segment, "region": r.region,
            "churn_risk_score": round(float(r.churn_risk_score), 4), "risk_band": r.risk_band,
            "early_service_count": int(r.early_service_count),
            "batch_defect_rate": round(float(r.batch_defect_rate), 2),
        }
        for r in result.itertuples()
    ]


def get_feature_importance():
    path = os.path.join(os.path.dirname(__file__), "artifacts", "churn_shap_importance.csv")
    if not os.path.exists(path):
        return []
    df = pd.read_csv(path, index_col=0)
    df.columns = ["mean_abs_shap"]
    return df.reset_index().rename(columns={"index": "feature"}).to_dict(orient="records")
