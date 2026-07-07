"""
Synthetic data generator for AutoIntel Motors.

This is the heart of the "digital twin" — data isn't independently random per table,
it's causally linked the way the business spec describes:

  supplier reliability  -> production delay_days -> quality defect_count
  defect_count          -> higher early-life service issues on vehicles from that batch
  vehicle age + mileage -> service frequency & cost
  region + segment      -> sales seasonality and price variance

Run: python generate_seed_data.py
Outputs CSVs to ../data/ which seed_db.py then loads into Postgres/SQLite.
"""
import numpy as np
import pandas as pd
from faker import Faker
from datetime import date, timedelta
import random
import os

fake = Faker()
Faker.seed(42)
random.seed(42)
np.random.seed(42)

OUT_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
os.makedirs(OUT_DIR, exist_ok=True)

TODAY = date(2026, 7, 1)
START = date(2023, 7, 1)  # 3 years of history -> enough for time-series forecasting

REGIONS = ["North", "South", "East", "West", "Central"]

# ---------------------------------------------------------------------------
# 1. Vehicle Models
# ---------------------------------------------------------------------------
MODELS = [
    ("Volt Compact", "EV", 24000, 2021),
    ("Volt Sedan", "EV", 32000, 2022),
    ("Volt SUV", "EV", 41000, 2023),
    ("Ranger Pickup", "ICE", 29000, 2019),
    ("Ranger XL", "ICE", 34000, 2020),
    ("Cruiser Sedan", "ICE", 21000, 2018),
    ("Cruiser Hatchback", "ICE", 16000, 2020),
    ("Apex SUV", "ICE", 38000, 2019),
    ("Apex Hybrid", "HYBRID", 36000, 2022),
    ("Nova City", "ICE", 14000, 2021),
    ("Nova Hybrid", "HYBRID", 19000, 2023),
    ("Titan Truck", "ICE", 45000, 2018),
]
vehicle_models = pd.DataFrame(MODELS, columns=["name", "type", "base_price", "launch_year"])
vehicle_models.insert(0, "id", range(1, len(vehicle_models) + 1))
vehicle_models.to_csv(f"{OUT_DIR}/vehicle_models.csv", index=False)

# ---------------------------------------------------------------------------
# 2. Factories
# ---------------------------------------------------------------------------
FACTORIES = [
    ("Pune Plant", "Pune, IN", 4000),
    ("Chennai Plant", "Chennai, IN", 5000),
    ("Rustbelt Plant", "Ohio, US", 3500),
    ("Rhineland Plant", "Stuttgart, DE", 3000),
]
factories = pd.DataFrame(FACTORIES, columns=["name", "location", "capacity_per_month"])
factories.insert(0, "id", range(1, len(factories) + 1))
factories.to_csv(f"{OUT_DIR}/factories.csv", index=False)

# ---------------------------------------------------------------------------
# 3. Suppliers (reliability_score drives downstream delay & defect correlation)
# ---------------------------------------------------------------------------
PART_CATEGORIES = ["Electronics", "Battery Cells", "Chassis", "Interior", "Powertrain", "Tires", "Sensors"]
n_suppliers = 18
suppliers = pd.DataFrame({
    "id": range(1, n_suppliers + 1),
    "name": [f"{fake.company()} Components" for _ in range(n_suppliers)],
    "part_category": [random.choice(PART_CATEGORIES) for _ in range(n_suppliers)],
    "reliability_score": np.clip(np.random.beta(6, 2, n_suppliers), 0.3, 0.99).round(3),
})
suppliers.to_csv(f"{OUT_DIR}/suppliers.csv", index=False)

# ---------------------------------------------------------------------------
# 4. Production Orders (delay_days inversely correlated with supplier reliability)
# ---------------------------------------------------------------------------
n_orders = 900
order_rows = []
total_days = (TODAY - START).days
for i in range(1, n_orders + 1):
    factory_id = random.randint(1, len(factories))
    model_id = random.randint(1, len(vehicle_models))
    supplier_id = random.randint(1, n_suppliers)
    reliability = suppliers.loc[suppliers.id == supplier_id, "reliability_score"].values[0]

    start_offset = random.randint(0, total_days - 30)
    start_dt = START + timedelta(days=start_offset)
    qty = random.randint(50, 400)

    # Lower reliability -> higher expected delay, with noise
    base_delay_risk = (1 - reliability) * 12
    delay_days = max(0, int(np.random.poisson(base_delay_risk)))
    planned_duration = random.randint(10, 25)
    end_dt = start_dt + timedelta(days=planned_duration + delay_days)

    if end_dt > TODAY:
        status = "IN_PROGRESS" if delay_days < 5 else "DELAYED"
        end_dt_val = None
    else:
        status = "DELAYED" if delay_days >= 5 else "COMPLETED"
        end_dt_val = end_dt

    order_rows.append({
        "id": i, "factory_id": factory_id, "model_id": model_id, "supplier_id": supplier_id,
        "quantity": qty, "start_date": start_dt, "end_date": end_dt_val,
        "status": status, "delay_days": delay_days,
    })
production_orders = pd.DataFrame(order_rows)
production_orders.to_csv(f"{OUT_DIR}/production_orders.csv", index=False)

# ---------------------------------------------------------------------------
# 5. Quality Inspections (defect_count correlated with delay_days / low reliability)
# ---------------------------------------------------------------------------
inspection_rows = []
insp_id = 1
for _, order in production_orders.iterrows():
    reliability = suppliers.loc[suppliers.id == order.supplier_id, "reliability_score"].values[0]
    n_inspections = random.randint(1, 3)
    for _ in range(n_inspections):
        defect_risk = (1 - reliability) * 4 + (order.delay_days * 0.05)
        defect_count = max(0, int(np.random.poisson(defect_risk)))
        result = "FAIL" if defect_count >= 3 else "PASS"
        insp_date = order.start_date if isinstance(order.start_date, date) else pd.to_datetime(order.start_date).date()
        insp_date = insp_date + timedelta(days=random.randint(1, 20))
        inspection_rows.append({
            "id": insp_id, "production_order_id": order.id, "inspection_date": insp_date,
            "defect_count": defect_count, "result": result,
            "inspector_name": fake.name(), "notes": None,
        })
        insp_id += 1
quality_inspections = pd.DataFrame(inspection_rows)
quality_inspections.to_csv(f"{OUT_DIR}/quality_inspections.csv", index=False)

# batch-level defect rate, used to influence vehicle-level service risk later
order_defect_rate = quality_inspections.groupby("production_order_id")["defect_count"].mean()

# ---------------------------------------------------------------------------
# 6. Dealers
# ---------------------------------------------------------------------------
n_dealers = 25
dealers = pd.DataFrame({
    "id": range(1, n_dealers + 1),
    "name": [f"{fake.city()} Motors" for _ in range(n_dealers)],
    "region": [random.choice(REGIONS) for _ in range(n_dealers)],
    "performance_tier": np.random.choice(["GOLD", "SILVER", "STANDARD"], n_dealers, p=[0.2, 0.35, 0.45]),
})
dealers.to_csv(f"{OUT_DIR}/dealers.csv", index=False)

# ---------------------------------------------------------------------------
# 7. Customers
# ---------------------------------------------------------------------------
n_customers = 6000
segments = np.random.choice(
    ["BUDGET", "MID_RANGE", "PREMIUM", "FLEET"], n_customers, p=[0.35, 0.4, 0.18, 0.07]
)
customers = pd.DataFrame({
    "id": range(1, n_customers + 1),
    "name": [fake.name() for _ in range(n_customers)],
    "region": [random.choice(REGIONS) for _ in range(n_customers)],
    "segment": segments,
    "signup_date": [START + timedelta(days=random.randint(0, total_days)) for _ in range(n_customers)],
})
customers["email"] = customers["name"].str.lower().str.replace(" ", ".", regex=False) + [
    f"{i}@example.com" for i in range(n_customers)
]
customers.to_csv(f"{OUT_DIR}/customers.csv", index=False)

# ---------------------------------------------------------------------------
# 8. Vehicles (linked to completed/delayed production orders where possible)
# ---------------------------------------------------------------------------
completed_orders = production_orders[production_orders.status.isin(["COMPLETED", "DELAYED"])]
n_vehicles = 9000
vehicle_rows = []
vin_pool = set()

for i in range(1, n_vehicles + 1):
    order = completed_orders.sample(1).iloc[0]
    model_id = order.model_id
    base_price = vehicle_models.loc[vehicle_models.id == model_id, "base_price"].values[0]

    manu_date = pd.to_datetime(order.start_date).date() + timedelta(days=random.randint(15, 40))
    if manu_date > TODAY:
        manu_date = TODAY - timedelta(days=random.randint(1, 60))

    age_days = (TODAY - manu_date).days
    is_sold = random.random() < 0.82  # most manufactured vehicles have sold
    price = round(base_price * np.random.uniform(0.95, 1.15), 2)

    if is_sold:
        sale_offset = random.randint(1, max(2, min(age_days, 720)))
        sale_date = manu_date + timedelta(days=sale_offset)
        if sale_date > TODAY:
            sale_date = TODAY
        # mileage scales with time since sale
        days_owned = max(0, (TODAY - sale_date).days)
        mileage = round(max(0, np.random.normal(days_owned * 28, days_owned * 6)), 1)
    else:
        sale_date = None
        mileage = 0.0

    vin = f"AIM{i:07d}{random.choice('ABCDEFGH')}"
    vehicle_rows.append({
        "id": i, "vin": vin, "model_id": model_id, "customer_id": None,  # filled after sales generated
        "production_order_id": int(order.id), "sale_date": sale_date, "price": price,
        "mileage": mileage, "manufacture_date": manu_date, "_is_sold": is_sold, "_order_defect_rate": order_defect_rate.get(order.id, 0.0),
    })

vehicles = pd.DataFrame(vehicle_rows)

# ---------------------------------------------------------------------------
# 9. Sales customer assignment — CHRONOLOGICAL and satisfaction-driven, not
#    uniform-random. This is the piece that makes a churn model learnable at
#    all: customers whose vehicle came from a bad-quality production batch are
#    made less likely to return for a repeat purchase, while customers whose
#    vehicle was well-built are more likely to buy again. Segment also nudges
#    loyalty (FLEET buyers replace vehicles more; BUDGET buyers churn more).
#    Without this, "did they buy again" would be independent of quality/
#    experience by construction, and no churn model could ever learn anything
#    real from it — the same mistake made (and fixed) in the maintenance model.
# ---------------------------------------------------------------------------
sold_vehicles = vehicles[vehicles["_is_sold"]].copy().sort_values("sale_date").reset_index(drop=False)
sold_vehicles = sold_vehicles.rename(columns={"index": "_orig_idx"})

SEGMENT_LOYALTY_BONUS = {"FLEET": 0.6, "PREMIUM": 0.2, "MID_RANGE": 0.0, "BUDGET": -0.15}
BASE_REPEAT_PROB = 0.30
MAX_VEHICLES_PER_CUSTOMER = 4

customer_ids_all = customers["id"].tolist()
segment_map = customers.set_index("id")["segment"].to_dict()

owners_defect_sum = {}   # customer_id -> running sum of defect rates of vehicles they own
owners_defect_n = {}     # customer_id -> count of vehicles owned
unused_pool = customer_ids_all.copy()
random.shuffle(unused_pool)
unused_ptr = 0

assigned_customer_ids = np.empty(len(sold_vehicles), dtype=np.int64)
defect_rates_arr = sold_vehicles["_order_defect_rate"].values

for row_i in range(len(sold_vehicles)):
    defect_rate = defect_rates_arr[row_i]
    existing_owners = [cid for cid, n in owners_defect_n.items() if 0 < n < MAX_VEHICLES_PER_CUSTOMER]

    chosen = None
    if existing_owners and random.random() < BASE_REPEAT_PROB:
        avg_defects = np.array([owners_defect_sum[cid] / owners_defect_n[cid] for cid in existing_owners])
        bonuses = np.array([SEGMENT_LOYALTY_BONUS.get(segment_map.get(cid, "MID_RANGE"), 0.0) for cid in existing_owners])
        noise = np.random.normal(0, 0.3, size=len(existing_owners))
        loyalty_score = -1.1 * avg_defects + bonuses + noise
        weights = np.exp(loyalty_score - loyalty_score.max())  # numerically stable softmax
        weights = weights / weights.sum()
        chosen = np.random.choice(existing_owners, p=weights)
    else:
        if unused_ptr < len(unused_pool):
            chosen = unused_pool[unused_ptr]
            unused_ptr += 1
        else:
            fallback = [cid for cid, n in owners_defect_n.items() if n < MAX_VEHICLES_PER_CUSTOMER] or customer_ids_all
            chosen = random.choice(fallback)

    owners_defect_sum[chosen] = owners_defect_sum.get(chosen, 0.0) + defect_rate
    owners_defect_n[chosen] = owners_defect_n.get(chosen, 0) + 1
    assigned_customer_ids[row_i] = chosen

sold_vehicles["customer_id"] = assigned_customer_ids
sold_vehicles["dealer_id"] = np.random.choice(dealers.id.values, size=len(sold_vehicles), replace=True)

sales = pd.DataFrame({
    "id": range(1, len(sold_vehicles) + 1),
    "vehicle_id": sold_vehicles["id"].values,
    "dealer_id": sold_vehicles["dealer_id"].values,
    "date": sold_vehicles["sale_date"].values,
    "amount": (sold_vehicles["price"] * np.random.uniform(0.98, 1.03, len(sold_vehicles))).round(2).values,
    "region": dealers.set_index("id").loc[sold_vehicles["dealer_id"].values, "region"].values,
})
sales.to_csv(f"{OUT_DIR}/sales.csv", index=False)

# now finalize vehicles.csv (drop helper cols used only for generation, keep defect rate for service gen)
vehicles.loc[sold_vehicles["_orig_idx"].values, "customer_id"] = sold_vehicles["customer_id"].values
vehicle_defect_rate = vehicles.set_index("id")["_order_defect_rate"]
vehicles_out = vehicles.drop(columns=["_is_sold", "_order_defect_rate"])
vehicles_out.to_csv(f"{OUT_DIR}/vehicles.csv", index=False)

ISSUE_TYPES = [
    "Brake Wear", "Battery Degradation", "Software Update", "Engine Diagnostic",
    "Tire Replacement", "Coolant Leak", "Electrical Fault", "Suspension Noise",
    "AC Malfunction", "Sensor Fault", "Routine Maintenance",
]

service_rows = []
sid = 1
STEP_DAYS = 30

for _, v in vehicles_out[vehicles_out["sale_date"].notna()].iterrows():
    sale_date = pd.to_datetime(v.sale_date).date()
    days_owned = (TODAY - sale_date).days
    if days_owned <= STEP_DAYS:
        continue
    defect_rate = vehicle_defect_rate.get(v.id, 0.0)
    daily_mileage_rate = v.mileage / max(days_owned, 1)

    months_since_last_service = 0
    for step_start in range(STEP_DAYS, days_owned, STEP_DAYS):
        current_age_years = step_start / 365.0
        current_mileage = daily_mileage_rate * step_start
        months_since_last_service += 1

        mileage_term = (current_mileage / 35000) ** 1.6
        hazard = (
            0.008
            + 0.22 * mileage_term
            + 0.045 * current_age_years
            + 0.16 * defect_rate
            + 0.028 * min(months_since_last_service, 10)
        )
        hazard = float(np.clip(hazard, 0.005, 0.85))

        if random.random() < hazard:
            svc_offset = step_start + random.randint(0, STEP_DAYS - 1)
            svc_date = sale_date + timedelta(days=svc_offset)
            mileage_at_svc = round(daily_mileage_rate * svc_offset * np.random.uniform(0.95, 1.05), 1)

            if defect_rate > 1.5 and random.random() < 0.55:
                issue = random.choice(["Electrical Fault", "Sensor Fault", "Coolant Leak", "Engine Diagnostic"])
            elif current_mileage > 30000 and random.random() < 0.4:
                issue = random.choice(["Brake Wear", "Tire Replacement", "Suspension Noise"])
            else:
                issue = random.choice(ISSUE_TYPES)

            cost = round(np.random.gamma(2.2, 60) + (15 if issue == "Routine Maintenance" else 0), 2)
            service_rows.append({
                "id": sid, "vehicle_id": v.id, "date": svc_date, "issue_type": issue,
                "cost": cost, "mileage_at_service": mileage_at_svc,
                "resolved": random.random() < 0.94,
            })
            sid += 1
            months_since_last_service = 0

service_records = pd.DataFrame(service_rows)
service_records.to_csv(f"{OUT_DIR}/service_records.csv", index=False)

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------
print("Seed data generated:")
for name, df in [
    ("vehicle_models", vehicle_models), ("factories", factories), ("suppliers", suppliers),
    ("production_orders", production_orders), ("quality_inspections", quality_inspections),
    ("dealers", dealers), ("customers", customers), ("vehicles", vehicles_out),
    ("sales", sales), ("service_records", service_records),
]:
    print(f"  {name:22s} {len(df):>6d} rows")
