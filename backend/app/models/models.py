"""
AutoIntel Motors — core relational schema.

Domain groups:
  Sales & Customers:      customers, vehicle_models, vehicles, dealers, sales
  Manufacturing & Quality: factories, production_orders, quality_inspections, suppliers
  Service:                service_records

Design notes:
  - Every FK is indexed (SQLAlchemy does this by default for FK columns in most
    backends via index=True below) since these are the columns dashboards filter/join on.
  - CheckConstraints enforce basic business-rule integrity (no negative prices, etc.)
    which is the kind of thing recruiters look for beyond "just has foreign keys".
"""
from datetime import date, datetime, timezone
from sqlalchemy import (
    Column, Integer, String, Float, Date, DateTime, ForeignKey, Enum,
    CheckConstraint, Text, Boolean
)
from sqlalchemy.orm import relationship
import enum

from app.db.session import Base


class VehicleType(str, enum.Enum):
    ICE = "ICE"
    EV = "EV"
    HYBRID = "HYBRID"


class ProductionStatus(str, enum.Enum):
    PLANNED = "PLANNED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    DELAYED = "DELAYED"


class PassFail(str, enum.Enum):
    PASS = "PASS"
    FAIL = "FAIL"


class CustomerSegment(str, enum.Enum):
    BUDGET = "BUDGET"
    MID_RANGE = "MID_RANGE"
    PREMIUM = "PREMIUM"
    FLEET = "FLEET"


# ---------------------------------------------------------------------------
# Sales & Customers domain
# ---------------------------------------------------------------------------

class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    region = Column(String(80), nullable=False, index=True)
    segment = Column(Enum(CustomerSegment), nullable=False, default=CustomerSegment.MID_RANGE)
    signup_date = Column(Date, nullable=False, default=date.today)
    email = Column(String(150), unique=True, nullable=True)

    vehicles = relationship("Vehicle", back_populates="customer")


class VehicleModel(Base):
    __tablename__ = "vehicle_models"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False, unique=True)
    type = Column(Enum(VehicleType), nullable=False, default=VehicleType.ICE)
    base_price = Column(Float, nullable=False)
    launch_year = Column(Integer, nullable=False)

    __table_args__ = (
        CheckConstraint("base_price > 0", name="ck_model_price_positive"),
    )

    vehicles = relationship("Vehicle", back_populates="model")
    production_orders = relationship("ProductionOrder", back_populates="model")


class Dealer(Base):
    __tablename__ = "dealers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    region = Column(String(80), nullable=False, index=True)
    performance_tier = Column(String(20), nullable=False, default="STANDARD")  # GOLD/SILVER/STANDARD

    sales = relationship("Sale", back_populates="dealer")


class Vehicle(Base):
    __tablename__ = "vehicles"

    id = Column(Integer, primary_key=True, index=True)
    vin = Column(String(17), nullable=False, unique=True, index=True)
    model_id = Column(Integer, ForeignKey("vehicle_models.id"), nullable=False, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=True, index=True)
    production_order_id = Column(Integer, ForeignKey("production_orders.id"), nullable=True, index=True)
    sale_date = Column(Date, nullable=True)
    price = Column(Float, nullable=False)
    mileage = Column(Float, nullable=False, default=0.0)
    manufacture_date = Column(Date, nullable=False)

    __table_args__ = (
        CheckConstraint("price >= 0", name="ck_vehicle_price_nonneg"),
        CheckConstraint("mileage >= 0", name="ck_vehicle_mileage_nonneg"),
    )

    model = relationship("VehicleModel", back_populates="vehicles")
    customer = relationship("Customer", back_populates="vehicles")
    production_order = relationship("ProductionOrder", back_populates="vehicles")
    sale = relationship("Sale", back_populates="vehicle", uselist=False)
    service_records = relationship("ServiceRecord", back_populates="vehicle")


class Sale(Base):
    __tablename__ = "sales"

    id = Column(Integer, primary_key=True, index=True)
    vehicle_id = Column(Integer, ForeignKey("vehicles.id"), nullable=False, unique=True, index=True)
    dealer_id = Column(Integer, ForeignKey("dealers.id"), nullable=False, index=True)
    date = Column(Date, nullable=False, index=True)
    amount = Column(Float, nullable=False)
    region = Column(String(80), nullable=False, index=True)

    __table_args__ = (
        CheckConstraint("amount >= 0", name="ck_sale_amount_nonneg"),
    )

    vehicle = relationship("Vehicle", back_populates="sale")
    dealer = relationship("Dealer", back_populates="sales")


# ---------------------------------------------------------------------------
# Manufacturing & Quality domain
# ---------------------------------------------------------------------------

class Factory(Base):
    __tablename__ = "factories"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    location = Column(String(120), nullable=False)
    capacity_per_month = Column(Integer, nullable=False)

    __table_args__ = (
        CheckConstraint("capacity_per_month > 0", name="ck_factory_capacity_positive"),
    )

    production_orders = relationship("ProductionOrder", back_populates="factory")


class Supplier(Base):
    __tablename__ = "suppliers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    part_category = Column(String(80), nullable=False, index=True)
    reliability_score = Column(Float, nullable=False, default=0.9)  # 0-1

    __table_args__ = (
        CheckConstraint("reliability_score >= 0 AND reliability_score <= 1", name="ck_supplier_score_range"),
    )

    production_orders = relationship("ProductionOrder", back_populates="primary_supplier")


class ProductionOrder(Base):
    __tablename__ = "production_orders"

    id = Column(Integer, primary_key=True, index=True)
    factory_id = Column(Integer, ForeignKey("factories.id"), nullable=False, index=True)
    model_id = Column(Integer, ForeignKey("vehicle_models.id"), nullable=False, index=True)
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=True, index=True)
    quantity = Column(Integer, nullable=False)
    start_date = Column(Date, nullable=False, index=True)
    end_date = Column(Date, nullable=True)
    status = Column(Enum(ProductionStatus), nullable=False, default=ProductionStatus.PLANNED, index=True)
    delay_days = Column(Integer, nullable=False, default=0)

    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_prodorder_qty_positive"),
        CheckConstraint("delay_days >= 0", name="ck_prodorder_delay_nonneg"),
    )

    factory = relationship("Factory", back_populates="production_orders")
    model = relationship("VehicleModel", back_populates="production_orders")
    primary_supplier = relationship("Supplier", back_populates="production_orders")
    vehicles = relationship("Vehicle", back_populates="production_order")
    quality_inspections = relationship("QualityInspection", back_populates="production_order")


class QualityInspection(Base):
    __tablename__ = "quality_inspections"

    id = Column(Integer, primary_key=True, index=True)
    production_order_id = Column(Integer, ForeignKey("production_orders.id"), nullable=False, index=True)
    inspection_date = Column(Date, nullable=False, index=True)
    defect_count = Column(Integer, nullable=False, default=0)
    result = Column(Enum(PassFail), nullable=False, index=True)
    inspector_name = Column(String(100), nullable=False)
    notes = Column(Text, nullable=True)

    __table_args__ = (
        CheckConstraint("defect_count >= 0", name="ck_inspection_defects_nonneg"),
    )

    production_order = relationship("ProductionOrder", back_populates="quality_inspections")


# ---------------------------------------------------------------------------
# Service domain
# ---------------------------------------------------------------------------

class ServiceRecord(Base):
    __tablename__ = "service_records"

    id = Column(Integer, primary_key=True, index=True)
    vehicle_id = Column(Integer, ForeignKey("vehicles.id"), nullable=False, index=True)
    date = Column(Date, nullable=False, index=True)
    issue_type = Column(String(100), nullable=False, index=True)
    cost = Column(Float, nullable=False, default=0.0)
    mileage_at_service = Column(Float, nullable=False)
    resolved = Column(Boolean, nullable=False, default=True)

    __table_args__ = (
        CheckConstraint("cost >= 0", name="ck_service_cost_nonneg"),
        CheckConstraint("mileage_at_service >= 0", name="ck_service_mileage_nonneg"),
    )

    vehicle = relationship("Vehicle", back_populates="service_records")


# ---------------------------------------------------------------------------
# Users (auth) — kept minimal, not part of the business domain
# ---------------------------------------------------------------------------

class UserRole(str, enum.Enum):
    EXECUTIVE = "EXECUTIVE"
    ANALYST = "ANALYST"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(80), unique=True, nullable=False, index=True)
    hashed_password = Column(String(200), nullable=False)
    role = Column(Enum(UserRole), nullable=False, default=UserRole.ANALYST)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
