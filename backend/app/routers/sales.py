from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
import pandas as pd

from app.db.session import get_db
from app.models import models as m
from app.core.security import get_current_user

router = APIRouter(prefix="/api/sales", tags=["Sales Intelligence"])


def _sales_df(db: Session) -> pd.DataFrame:
    return pd.read_sql(db.query(m.Sale).statement, db.bind)


@router.get("/monthly-revenue")
def monthly_revenue(months: int = Query(24, le=60), db: Session = Depends(get_db), user=Depends(get_current_user)):
    df = _sales_df(db)
    if df.empty:
        return []
    df["date"] = pd.to_datetime(df["date"])
    df["month"] = df["date"].dt.to_period("M").astype(str)
    grouped = df.groupby("month").agg(revenue=("amount", "sum"), units=("amount", "count")).reset_index()
    grouped = grouped.sort_values("month").tail(months)
    return grouped.to_dict(orient="records")


@router.get("/by-region")
def sales_by_region(db: Session = Depends(get_db), user=Depends(get_current_user)):
    df = _sales_df(db)
    if df.empty:
        return []
    grouped = df.groupby("region").agg(revenue=("amount", "sum"), units=("amount", "count")).reset_index()
    return grouped.sort_values("revenue", ascending=False).to_dict(orient="records")


@router.get("/dealer-performance")
def dealer_performance(db: Session = Depends(get_db), user=Depends(get_current_user)):
    sales = _sales_df(db)
    dealers = pd.read_sql(db.query(m.Dealer).statement, db.bind)
    if sales.empty:
        return []
    merged = sales.merge(dealers, left_on="dealer_id", right_on="id", suffixes=("", "_dealer"))
    grouped = merged.groupby(["dealer_id", "name", "region", "performance_tier"]).agg(
        total_revenue=("amount", "sum"), units_sold=("amount", "count")
    ).reset_index().rename(columns={"name": "dealer_name"})
    return grouped.sort_values("total_revenue", ascending=False).to_dict(orient="records")


@router.get("/model-popularity")
def model_popularity(db: Session = Depends(get_db), user=Depends(get_current_user)):
    sales = _sales_df(db)
    vehicles = pd.read_sql(db.query(m.Vehicle).statement, db.bind)
    models_df = pd.read_sql(db.query(m.VehicleModel).statement, db.bind)
    if sales.empty:
        return []
    merged = sales.merge(vehicles, left_on="vehicle_id", right_on="id", suffixes=("", "_veh"))
    merged = merged.merge(models_df, left_on="model_id", right_on="id", suffixes=("", "_model"))
    grouped = merged.groupby(["name", "type"]).agg(
        units_sold=("amount", "count"), total_revenue=("amount", "sum")
    ).reset_index().rename(columns={"name": "model_name", "type": "vehicle_type"})
    return grouped.sort_values("units_sold", ascending=False).to_dict(orient="records")


@router.get("/forecast")
def sales_forecast(months_ahead: int = Query(3, le=6), db: Session = Depends(get_db), user=Depends(get_current_user)):
    """Serves the LightGBM/statistical forecast — trained model loaded from app/ml."""
    from app.ml.forecasting import forecast_revenue
    return forecast_revenue(db, months_ahead=months_ahead)
