"""
Integration tests against the live API using a dedicated test SQLite DB.
Run: pytest tests/ -v   (from backend/ with DATABASE_URL unset or pointed at test db)
"""
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# Use an isolated test DB so this never touches dev/prod data
os.environ["DATABASE_URL"] = "sqlite:///./test_autointel.db"

import pytest
from datetime import date
from fastapi.testclient import TestClient
from passlib.context import CryptContext

from app.main import app
from app.db.session import Base, engine, SessionLocal
from app.models import models as m

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


@pytest.fixture(scope="module", autouse=True)
def setup_test_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    model = m.VehicleModel(id=1, name="Test Model", type="ICE", base_price=20000, launch_year=2020)
    factory = m.Factory(id=1, name="Test Factory", location="Test City", capacity_per_month=1000)
    supplier = m.Supplier(id=1, name="Test Supplier", part_category="Chassis", reliability_score=0.8)
    dealer = m.Dealer(id=1, name="Test Dealer", region="North", performance_tier="GOLD")
    customer = m.Customer(id=1, name="Test Customer", region="North", segment="MID_RANGE", signup_date=date(2023, 1, 1))
    order = m.ProductionOrder(id=1, factory_id=1, model_id=1, supplier_id=1, quantity=100,
                               start_date=date(2023, 1, 1), end_date=date(2023, 1, 20), status="COMPLETED", delay_days=0)
    vehicle = m.Vehicle(id=1, vin="TEST1234567890001", model_id=1, customer_id=1, production_order_id=1,
                         sale_date=date(2023, 2, 1), price=21000, mileage=5000, manufacture_date=date(2023, 1, 15))
    sale = m.Sale(id=1, vehicle_id=1, dealer_id=1, date=date(2023, 2, 1), amount=21000, region="North")
    user = m.User(username="testexec", hashed_password=pwd_context.hash("testpass123"), role="EXECUTIVE")

    db.add_all([model, factory, supplier, dealer, customer, order, vehicle, sale, user])
    db.commit()
    db.close()
    yield
    Base.metadata.drop_all(bind=engine)
    if os.path.exists("./test_autointel.db"):
        os.remove("./test_autointel.db")


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def auth_headers(client):
    resp = client.post("/api/auth/login", data={"username": "testexec", "password": "testpass123"})
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "healthy"


def test_login_success(client):
    resp = client.post("/api/auth/login", data={"username": "testexec", "password": "testpass123"})
    assert resp.status_code == 200
    body = resp.json()
    assert "access_token" in body
    assert body["role"] == "EXECUTIVE"


def test_login_wrong_password(client):
    resp = client.post("/api/auth/login", data={"username": "testexec", "password": "wrongpass"})
    assert resp.status_code == 401


def test_kpi_summary_requires_auth(client):
    resp = client.get("/api/executive/kpi-summary")
    assert resp.status_code == 401


def test_kpi_summary_with_auth(client, auth_headers):
    resp = client.get("/api/executive/kpi-summary", headers=auth_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["total_units_sold"] == 1
    assert body["total_revenue"] == 21000


def test_sales_by_region(client, auth_headers):
    resp = client.get("/api/sales/by-region", headers=auth_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert len(body) == 1
    assert body[0]["region"] == "North"


def test_dealer_performance(client, auth_headers):
    resp = client.get("/api/sales/dealer-performance", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()[0]["dealer_name"] == "Test Dealer"


def test_factory_efficiency(client, auth_headers):
    resp = client.get("/api/manufacturing/factory-efficiency", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()[0]["factory_name"] == "Test Factory"


def test_supplier_scores(client, auth_headers):
    resp = client.get("/api/manufacturing/supplier-scores", headers=auth_headers)
    assert resp.status_code == 200


def test_invalid_token_rejected(client):
    resp = client.get("/api/executive/kpi-summary", headers={"Authorization": "Bearer garbage.token.here"})
    assert resp.status_code == 401


def test_customer_segments(client, auth_headers):
    resp = client.get("/api/customers/segments", headers=auth_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert len(body) == 1
    assert body[0]["segment"] == "MID_RANGE"


def test_repeat_purchase_rate(client, auth_headers):
    resp = client.get("/api/customers/repeat-purchase-rate", headers=auth_headers)
    assert resp.status_code == 200


def test_churn_risk_requires_auth(client):
    resp = client.get("/api/customers/churn-risk")
    assert resp.status_code == 401
