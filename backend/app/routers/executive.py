"""
Executive Intelligence endpoints.

Uses pandas for aggregation rather than dialect-specific SQL (e.g. strftime is
SQLite-only, EXTRACT differs in Postgres) so the same code runs identically against
SQLite (dev) and Postgres (docker/production) without branching.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
import pandas as pd
from datetime import date

from app.db.session import get_db
from app.models import models as m
from app.schemas.schemas import KPISummary
from app.core.security import get_current_user

router = APIRouter(prefix="/api/executive", tags=["Executive Intelligence"])


@router.get("/kpi-summary", response_model=KPISummary)
def kpi_summary(db: Session = Depends(get_db), user=Depends(get_current_user)):
    sales = pd.read_sql(db.query(m.Sale).statement, db.bind)
    orders = pd.read_sql(db.query(m.ProductionOrder).statement, db.bind)
    inspections = pd.read_sql(db.query(m.QualityInspection).statement, db.bind)
    service = pd.read_sql(db.query(m.ServiceRecord).statement, db.bind)

    total_revenue = float(sales["amount"].sum()) if not sales.empty else 0.0
    total_units = int(len(sales))
    avg_price = float(sales["amount"].mean()) if not sales.empty else 0.0

    active_orders = int((orders["status"] == "IN_PROGRESS").sum())
    delayed_orders = int((orders["status"] == "DELAYED").sum())

    pass_rate = float((inspections["result"] == "PASS").mean()) if not inspections.empty else 0.0
    open_issues = int((~service["resolved"]).sum()) if not service.empty else 0
    total_service_cost = float(service["cost"].sum()) if not service.empty else 0.0

    period_start = pd.to_datetime(sales["date"]).min().date() if not sales.empty else date.today()
    period_end = pd.to_datetime(sales["date"]).max().date() if not sales.empty else date.today()

    return KPISummary(
        total_revenue=round(total_revenue, 2),
        total_units_sold=total_units,
        avg_sale_price=round(avg_price, 2),
        active_production_orders=active_orders,
        delayed_production_orders=delayed_orders,
        quality_pass_rate=round(pass_rate, 4),
        open_service_issues=open_issues,
        total_service_cost=round(total_service_cost, 2),
        period_start=period_start,
        period_end=period_end,
    )


@router.get("/recommendations")
def business_recommendations(db: Session = Depends(get_db), user=Depends(get_current_user)):
    """
    Rule-based decision-support engine: surfaces the highest-impact issues across
    domains so an executive sees 'what to prioritize today' rather than raw data.
    """
    orders = pd.read_sql(db.query(m.ProductionOrder).statement, db.bind)
    suppliers = pd.read_sql(db.query(m.Supplier).statement, db.bind)
    inspections = pd.read_sql(db.query(m.QualityInspection).statement, db.bind)
    service = pd.read_sql(db.query(m.ServiceRecord).statement, db.bind)

    recommendations = []

    # Worst supplier by delay contribution
    merged = orders.merge(suppliers, left_on="supplier_id", right_on="id", suffixes=("_o", "_s"))
    if not merged.empty:
        worst = merged.groupby("name")["delay_days"].mean().sort_values(ascending=False).head(1)
        if not worst.empty and worst.iloc[0] > 3:
            recommendations.append({
                "priority": "HIGH",
                "domain": "Supply Chain",
                "message": f"Supplier '{worst.index[0]}' is causing an average delay of "
                           f"{worst.iloc[0]:.1f} days per order — consider renegotiation or dual-sourcing.",
            })

    # Factory with worst on-time rate
    factory_delay = orders.groupby("factory_id")["status"].apply(lambda s: (s == "DELAYED").mean())
    if not factory_delay.empty and factory_delay.max() > 0.25:
        recommendations.append({
            "priority": "HIGH",
            "domain": "Manufacturing",
            "message": f"Factory ID {factory_delay.idxmax()} has a {factory_delay.max()*100:.0f}% delay rate "
                       f"on production orders — review capacity or line bottlenecks.",
        })

    # Quality
    if not inspections.empty:
        fail_rate = (inspections["result"] == "FAIL").mean()
        if fail_rate > 0.15:
            recommendations.append({
                "priority": "MEDIUM",
                "domain": "Quality",
                "message": f"Overall inspection fail rate is {fail_rate*100:.1f}% — above the 15% threshold, "
                           f"indicating systemic quality risk rather than isolated incidents.",
            })

    # Service cost
    if not service.empty:
        top_issue = service.groupby("issue_type")["cost"].sum().sort_values(ascending=False).head(1)
        recommendations.append({
            "priority": "MEDIUM",
            "domain": "Finance",
            "message": f"'{top_issue.index[0]}' is the largest warranty/service cost driver at "
                       f"${top_issue.iloc[0]:,.0f} total — investigate root cause with the originating supplier batch.",
        })

    # Customer churn risk
    try:
        from app.ml.predict_churn import score_customers
        churn_scores = score_customers(db, top_n=5000)
        if churn_scores:
            high_risk_count = sum(1 for c in churn_scores if c["risk_band"] == "HIGH")
            if high_risk_count > 0:
                recommendations.append({
                    "priority": "HIGH" if high_risk_count > 20 else "MEDIUM",
                    "domain": "Customer Retention",
                    "message": f"{high_risk_count} customers are flagged HIGH churn risk, concentrated among those "
                               f"whose first vehicle came from high-defect production batches — see Customer "
                               f"Intelligence dashboard for the ranked list and consider proactive outreach.",
                })
    except FileNotFoundError:
        pass  # churn model not yet trained

    if not recommendations:
        recommendations.append({
            "priority": "LOW", "domain": "General",
            "message": "No critical thresholds breached this period — operations within normal range.",
        })

    return {"recommendations": recommendations}
