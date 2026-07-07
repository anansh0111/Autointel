from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
import pandas as pd

from app.db.session import get_db
from app.models import models as m
from app.core.security import get_current_user

router = APIRouter(prefix="/api/manufacturing", tags=["Manufacturing & Quality Intelligence"])


@router.get("/factory-efficiency")
def factory_efficiency(db: Session = Depends(get_db), user=Depends(get_current_user)):
    orders = pd.read_sql(db.query(m.ProductionOrder).statement, db.bind)
    factories = pd.read_sql(db.query(m.Factory).statement, db.bind)
    if orders.empty:
        return []
    merged = orders.merge(factories, left_on="factory_id", right_on="id", suffixes=("", "_f"))
    grouped = merged.groupby(["factory_id", "name"]).apply(
        lambda g: pd.Series({
            "total_orders": len(g),
            "delayed_orders": int((g["status"] == "DELAYED").sum()),
            "avg_delay_days": round(g["delay_days"].mean(), 2),
            "on_time_rate": round((g["status"] != "DELAYED").mean(), 3),
        }),
        include_groups=False,
    ).reset_index().rename(columns={"name": "factory_name"})
    return grouped.sort_values("on_time_rate").to_dict(orient="records")


@router.get("/supplier-scores")
def supplier_scores(db: Session = Depends(get_db), user=Depends(get_current_user)):
    orders = pd.read_sql(db.query(m.ProductionOrder).statement, db.bind)
    suppliers = pd.read_sql(db.query(m.Supplier).statement, db.bind)
    inspections = pd.read_sql(db.query(m.QualityInspection).statement, db.bind)
    if suppliers.empty:
        return []

    order_insp = orders.merge(inspections, left_on="id", right_on="production_order_id", suffixes=("_o", "_i"))
    agg = order_insp.groupby("supplier_id").agg(
        avg_delay_caused=("delay_days", "mean"),
        avg_defects_caused=("defect_count", "mean"),
        orders_supplied=("production_order_id", "nunique"),
    ).reset_index()

    merged = suppliers.merge(agg, left_on="id", right_on="supplier_id", how="left", suffixes=("", "_agg"))
    merged[["avg_delay_caused", "avg_defects_caused", "orders_supplied"]] = merged[
        ["avg_delay_caused", "avg_defects_caused", "orders_supplied"]
    ].fillna(0).infer_objects(copy=False)
    merged = merged.drop(columns=["supplier_id"], errors="ignore").rename(columns={"id": "supplier_id", "name": "supplier_name"})
    cols = ["supplier_id", "supplier_name", "part_category", "reliability_score",
            "avg_delay_caused", "avg_defects_caused", "orders_supplied"]
    return merged[cols].sort_values("reliability_score").to_dict(orient="records")


@router.get("/quality-trend")
def quality_trend(db: Session = Depends(get_db), user=Depends(get_current_user)):
    inspections = pd.read_sql(db.query(m.QualityInspection).statement, db.bind)
    if inspections.empty:
        return []
    inspections["inspection_date"] = pd.to_datetime(inspections["inspection_date"])
    inspections["month"] = inspections["inspection_date"].dt.to_period("M").astype(str)
    grouped = inspections.groupby("month").apply(
        lambda g: pd.Series({
            "pass_rate": round((g["result"] == "PASS").mean(), 3),
            "avg_defects": round(g["defect_count"].mean(), 2),
            "total_inspections": len(g),
        }),
        include_groups=False,
    ).reset_index()
    return grouped.sort_values("month").to_dict(orient="records")


@router.get("/production-orders")
def list_production_orders(status: str | None = None, db: Session = Depends(get_db), user=Depends(get_current_user)):
    q = db.query(m.ProductionOrder)
    if status:
        q = q.filter(m.ProductionOrder.status == status)
    orders = q.limit(500).all()
    return [
        {
            "id": o.id, "factory_id": o.factory_id, "model_id": o.model_id, "supplier_id": o.supplier_id,
            "quantity": o.quantity, "start_date": o.start_date, "end_date": o.end_date,
            "status": o.status, "delay_days": o.delay_days,
        }
        for o in orders
    ]
