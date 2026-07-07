from pydantic import BaseModel
from datetime import date
from typing import Optional


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str


class KPISummary(BaseModel):
    total_revenue: float
    total_units_sold: int
    avg_sale_price: float
    active_production_orders: int
    delayed_production_orders: int
    quality_pass_rate: float
    open_service_issues: int
    total_service_cost: float
    period_start: date
    period_end: date


class MonthlyRevenue(BaseModel):
    month: str
    revenue: float
    units: int


class RegionalSales(BaseModel):
    region: str
    revenue: float
    units: int


class DealerPerformance(BaseModel):
    dealer_id: int
    dealer_name: str
    region: str
    performance_tier: str
    total_revenue: float
    units_sold: int


class ModelPopularity(BaseModel):
    model_config = {"protected_namespaces": ()}

    model_name: str
    vehicle_type: str
    units_sold: int
    total_revenue: float


class FactoryEfficiency(BaseModel):
    factory_id: int
    factory_name: str
    total_orders: int
    delayed_orders: int
    avg_delay_days: float
    on_time_rate: float


class SupplierScore(BaseModel):
    supplier_id: int
    supplier_name: str
    part_category: str
    reliability_score: float
    avg_delay_caused: float
    avg_defects_caused: float
    orders_supplied: int


class QualityTrend(BaseModel):
    month: str
    pass_rate: float
    avg_defects: float
    total_inspections: int


class MaintenanceRiskItem(BaseModel):
    model_config = {"protected_namespaces": ()}

    vehicle_id: int
    vin: str
    model_name: str
    mileage: float
    age_days: int
    past_service_count: int
    risk_score: float
    risk_band: str


class ForecastPoint(BaseModel):
    month: str
    predicted_revenue: float
    lower_bound: float
    upper_bound: float


class SalesOut(BaseModel):
    id: int
    vehicle_id: int
    dealer_id: int
    date: date
    amount: float
    region: str

    model_config = {"from_attributes": True}
