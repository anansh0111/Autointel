"""
Loads CSVs from ../data into the database, respecting FK dependency order.
Run generate_seed_data.py first. Idempotent-ish: drops & recreates tables each run,
which is intentional for a portfolio/demo project (fast, reproducible resets).
"""
import sys
import os

# Robustly locate the backend "app" package whether running from local dev layout
# (project_root/scripts/../backend/app) or the Docker layout (/app/scripts/../app).
_here = os.path.dirname(os.path.abspath(__file__))
for _candidate in (os.path.join(_here, "..", "backend"), os.path.join(_here, "..")):
    if os.path.isdir(os.path.join(_candidate, "app")):
        sys.path.insert(0, _candidate)
        break

import pandas as pd
import numpy as np
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.db.session import Base, engine, SessionLocal
from app.models import models as m

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")


def parse_date(val):
    if pd.isna(val) or val is None or val == "":
        return None
    return pd.to_datetime(val).date()


def load_csv(name):
    return pd.read_csv(f"{DATA_DIR}/{name}.csv")


def main():
    print("Dropping & recreating all tables...")
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        # --- vehicle_models ---
        df = load_csv("vehicle_models")
        db.bulk_save_objects([
            m.VehicleModel(id=r.id, name=r.name, type=r.type, base_price=r.base_price, launch_year=r.launch_year)
            for r in df.itertuples()
        ])
        db.commit()
        print(f"  vehicle_models: {len(df)}")

        # --- factories ---
        df = load_csv("factories")
        db.bulk_save_objects([
            m.Factory(id=r.id, name=r.name, location=r.location, capacity_per_month=r.capacity_per_month)
            for r in df.itertuples()
        ])
        db.commit()
        print(f"  factories: {len(df)}")

        # --- suppliers ---
        df = load_csv("suppliers")
        db.bulk_save_objects([
            m.Supplier(id=r.id, name=r.name, part_category=r.part_category, reliability_score=r.reliability_score)
            for r in df.itertuples()
        ])
        db.commit()
        print(f"  suppliers: {len(df)}")

        # --- dealers ---
        df = load_csv("dealers")
        db.bulk_save_objects([
            m.Dealer(id=r.id, name=r.name, region=r.region, performance_tier=r.performance_tier)
            for r in df.itertuples()
        ])
        db.commit()
        print(f"  dealers: {len(df)}")

        # --- customers ---
        df = load_csv("customers")
        objs = []
        for r in df.itertuples():
            objs.append(m.Customer(
                id=r.id, name=r.name, region=r.region, segment=r.segment,
                signup_date=parse_date(r.signup_date), email=r.email,
            ))
        db.bulk_save_objects(objs)
        db.commit()
        print(f"  customers: {len(df)}")

        # --- production_orders ---
        df = load_csv("production_orders")
        objs = []
        for r in df.itertuples():
            supplier_id = None if pd.isna(r.supplier_id) else int(r.supplier_id)
            objs.append(m.ProductionOrder(
                id=r.id, factory_id=int(r.factory_id), model_id=int(r.model_id), supplier_id=supplier_id,
                quantity=int(r.quantity), start_date=parse_date(r.start_date), end_date=parse_date(r.end_date),
                status=r.status, delay_days=int(r.delay_days),
            ))
        db.bulk_save_objects(objs)
        db.commit()
        print(f"  production_orders: {len(df)}")

        # --- quality_inspections ---
        df = load_csv("quality_inspections")
        objs = []
        for r in df.itertuples():
            notes = None if pd.isna(r.notes) else r.notes
            objs.append(m.QualityInspection(
                id=r.id, production_order_id=int(r.production_order_id), inspection_date=parse_date(r.inspection_date),
                defect_count=int(r.defect_count), result=r.result, inspector_name=r.inspector_name, notes=notes,
            ))
        db.bulk_save_objects(objs)
        db.commit()
        print(f"  quality_inspections: {len(df)}")

        # --- vehicles ---
        df = load_csv("vehicles")
        objs = []
        for r in df.itertuples():
            customer_id = None if pd.isna(r.customer_id) else int(r.customer_id)
            objs.append(m.Vehicle(
                id=r.id, vin=r.vin, model_id=int(r.model_id), customer_id=customer_id,
                production_order_id=int(r.production_order_id), sale_date=parse_date(r.sale_date),
                price=r.price, mileage=r.mileage, manufacture_date=parse_date(r.manufacture_date),
            ))
        db.bulk_save_objects(objs)
        db.commit()
        print(f"  vehicles: {len(df)}")

        # --- sales ---
        df = load_csv("sales")
        objs = []
        for r in df.itertuples():
            objs.append(m.Sale(
                id=r.id, vehicle_id=int(r.vehicle_id), dealer_id=int(r.dealer_id),
                date=parse_date(r.date), amount=r.amount, region=r.region,
            ))
        db.bulk_save_objects(objs)
        db.commit()
        print(f"  sales: {len(df)}")

        # --- service_records ---
        df = load_csv("service_records")
        objs = []
        for r in df.itertuples():
            objs.append(m.ServiceRecord(
                id=r.id, vehicle_id=int(r.vehicle_id), date=parse_date(r.date), issue_type=r.issue_type,
                cost=r.cost, mileage_at_service=r.mileage_at_service, resolved=bool(r.resolved),
            ))
        db.bulk_save_objects(objs)
        db.commit()
        print(f"  service_records: {len(df)}")

        # --- demo users (Executive / Analyst) ---
        from passlib.context import CryptContext
        pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
        demo_users = [
            m.User(username="executive", hashed_password=pwd_context.hash("exec12345"), role="EXECUTIVE"),
            m.User(username="analyst", hashed_password=pwd_context.hash("analyst12345"), role="ANALYST"),
        ]
        db.bulk_save_objects(demo_users)
        db.commit()
        print("  users: 2 (executive / analyst demo accounts)")

        print("Seed complete.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
