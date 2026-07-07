from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
import pandas as pd

from app.db.session import get_db
from app.models import models as m
from app.core.security import get_current_user

router = APIRouter(prefix="/api/customers", tags=["Customer Intelligence"])


@router.get("/churn-risk")
def churn_risk(top_n: int = Query(50, le=500), db: Session = Depends(get_db), user=Depends(get_current_user)):
    from app.ml.predict_churn import score_customers
    return score_customers(db, top_n=top_n)


@router.get("/churn-feature-importance")
def churn_feature_importance(user=Depends(get_current_user)):
    from app.ml.predict_churn import get_feature_importance
    return get_feature_importance()


@router.get("/segments")
def segment_breakdown(db: Session = Depends(get_db), user=Depends(get_current_user)):
    customers = pd.read_sql(db.query(m.Customer).statement, db.bind)
    if customers.empty:
        return []
    customers["segment"] = customers["segment"].apply(lambda x: x.value if hasattr(x, "value") else x)
    grouped = customers.groupby("segment").size().reset_index(name="customer_count")
    return grouped.sort_values("customer_count", ascending=False).to_dict(orient="records")


@router.get("/repeat-purchase-rate")
def repeat_purchase_rate(db: Session = Depends(get_db), user=Depends(get_current_user)):
    """How many customers bought more than one vehicle, broken down by segment."""
    vehicles = pd.read_sql(db.query(m.Vehicle).statement, db.bind)
    customers = pd.read_sql(db.query(m.Customer).statement, db.bind)
    vehicles = vehicles[vehicles["customer_id"].notna()]
    if vehicles.empty:
        return []

    customers["segment"] = customers["segment"].apply(lambda x: x.value if hasattr(x, "value") else x)
    counts = vehicles.groupby("customer_id").size().rename("vehicle_count").reset_index()
    counts = counts.merge(customers[["id", "segment"]], left_on="customer_id", right_on="id")

    grouped = counts.groupby("segment").apply(
        lambda g: pd.Series({
            "total_customers": len(g),
            "repeat_customers": int((g["vehicle_count"] >= 2).sum()),
            "repeat_rate": round((g["vehicle_count"] >= 2).mean(), 3),
        }),
        include_groups=False,
    ).reset_index()
    return grouped.sort_values("repeat_rate", ascending=False).to_dict(orient="records")
