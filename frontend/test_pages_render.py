"""
Uses Streamlit's AppTest utility to actually execute every page's script (not just
import it) against the live backend, and checks for unhandled exceptions — the
closest thing to a real browser click-through available without a browser tool.
"""
import sys
import requests
from streamlit.testing.v1 import AppTest

API_BASE = "http://localhost:8000"

# Get a real token from the live backend so pages that call authenticated endpoints work
resp = requests.post(f"{API_BASE}/api/auth/login", data={"username": "executive", "password": "exec12345"})
resp.raise_for_status()
token = resp.json()["access_token"]

pages = [
    ("Home.py", "Home"),
    ("pages/1_📊_Executive.py", "Executive"),
    ("pages/2_💰_Sales_Intelligence.py", "Sales Intelligence"),
    ("pages/3_🏭_Manufacturing_Quality.py", "Manufacturing & Quality"),
    ("pages/4_🔧_Maintenance_Risk.py", "Maintenance Risk"),
    ("pages/5_👥_Customer_Intelligence.py", "Customer Intelligence"),
]

all_passed = True

for path, name in pages:
    at = AppTest.from_file(path, default_timeout=30)
    at.session_state["access_token"] = token
    at.session_state["role"] = "EXECUTIVE"
    at.session_state["username"] = "executive"
    at.run()

    if at.exception:
        all_passed = False
        print(f"❌ {name} ({path}) — EXCEPTION:")
        for exc in at.exception:
            print(f"   {exc.value}")
    else:
        print(f"✅ {name} ({path}) — ran with no exceptions "
              f"({len(at.get('plotly_chart'))} charts, {len(at.get('metric'))} metrics rendered)")

print()
print("ALL PAGES PASSED" if all_passed else "SOME PAGES FAILED")
sys.exit(0 if all_passed else 1)
