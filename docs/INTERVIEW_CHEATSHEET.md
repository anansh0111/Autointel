# AutoIntel Motors — Interview Cheat Sheet

Quick-reference for talking about this project across DA / DS / DE / BA interviews.
Organized as: **the 30-second pitch**, **the story that shows depth**, and
**answers to the questions you'll actually get asked**.

---

## The 30-second pitch

"I built a digital twin analytics platform for a fictional auto manufacturer —
a normalized 10-table schema, a FastAPI backend, two production-validated ML
models, and a Streamlit dashboard, all Dockerized. The thing I'm proudest of
isn't the tech stack, it's that the data has a real causal structure: supplier
reliability drives production delays, which drive defect rates, which drive
which vehicles need service. So when the dashboard says 'this supplier is
costing you money,' that's backed by an actual traceable chain, not just a
plausible-looking column name."

---

## The story that shows depth (use this when asked "tell me about a challenging bug")

**Setup:** Built a predictive maintenance classifier — "will this vehicle need
service in the next 30 days" — using LightGBM.

**The problem:** First version scored an AUC of 0.53. Basically a coin flip.

**The diagnosis:** I'd generated synthetic service records so the *total*
number of services per vehicle correlated with mileage and age (which felt
right), but the *timing* of any individual service event was uniform-random
across the vehicle's ownership window. That meant if you took a snapshot of a
vehicle at any point in time, its current mileage/age told you nothing about
whether a service was imminent — because the next service was equally likely
to happen tomorrow or in two years, regardless of current state.

**The fix:** Rebuilt service generation as a proper hazard process — monthly
probability of needing service, where the probability itself rises with
current mileage, age, and quality-batch defect rate. Went from AUC 0.53 → 0.59
→ 0.62 → 0.67 across three iterations of tuning the hazard function's effect
sizes.

**Why I stopped at 0.67 instead of pushing further:** A real predictive
maintenance signal in this kind of data typically lands in the 0.65-0.80 range.
Chasing 0.90+ would mean I'd built the labels to be too easy to predict — which
would be a red flag, not an achievement, if an interviewer asked me to explain
where that kind of signal would realistically come from.

**What this demonstrates:** understanding *why* a model isn't learning (not
just that it isn't), the difference between aggregate correlation and
temporal/instantaneous signal, and the judgment to know when a metric looks
suspicious rather than good.

---

## Likely questions and how to answer them

**"Walk me through your schema design."**
10 tables in 3 domains (Sales & Customers, Manufacturing & Quality, Service),
FK-connected end to end: `sales → vehicles → production_orders → factories` /
`quality_inspections`, and `service_records → vehicles` closes the loop back
to customer experience. Every table has real constraints (CheckConstraints on
prices/mileage/scores being non-negative or in valid ranges).

**"Why only 10 tables? The 'digital twin' framing sounds bigger."**
Be upfront: the original spec called for 25+ tables and ten-plus ML models —
essentially a year-long team project. I made a deliberate scoping call to go
deep on a smaller, causally-connected core rather than build 25 tables of
disconnected filler I couldn't defend under questioning. The Roadmap section
of the README lists exactly what a v2 would add (fleet/EV telematics, churn
model, warranty claims as a first-class table) — scoping honestly is itself
a skill I wanted to demonstrate.

**"How did you validate the forecasting model?"**
Walk-forward (expanding window) backtesting, not a random train/test split —
important because a random split on a time series leaks future information
into training. MAPE ~19% on a fast-growing synthetic company's revenue, which
is believable for a young/high-growth series; I'd expect worse fits for
low-growth or mature series and better for stable ones.

**"How did you prevent data leakage in the maintenance model?"**
Group-aware train/test split by vehicle ID (`GroupShuffleSplit`), so the same
vehicle's time-snapshots never appear in both train and test — a plain random
row-level split would leak information about a vehicle's future into its own
training data.

**"What would you do differently / what's next?"**
Three things I'd prioritize: (1) a churn/CLV model — `customers.segment`
already exists but nothing predicts retention yet; (2) fleet/EV telematics as
real tables instead of folding battery/charging signal into `service_records`;
(3) Airflow for scheduled retraining instead of manually re-running training
scripts.

**"Why FastAPI + Streamlit instead of React?"**
Speed of iteration for a solo analytics-focused build — FastAPI's automatic
OpenAPI docs and Streamlit's rapid dashboard iteration let me spend more time
on the data/ML correctness (the actual signal I wanted to demonstrate) rather
than frontend plumbing. I've built full React/Node stacks in other projects
(SupportHub, IssueFlow) — this one is intentionally backend/data-weighted.

**"Is the data real?"**
No — synthetic, generated with Faker + NumPy, but built with deliberate
statistical correlation (documented and verified: supplier reliability vs.
delay r=-0.65, mileage vs. service frequency r=0.70) so downstream analysis
and ML aren't just fitting noise.

---

## Numbers worth having memorized

- 10 tables, ~44,000 rows
- Sales forecast: 19.1% walk-forward-backtested MAPE
- Maintenance classifier: AUC 0.67, precision 0.42, recall 0.56 (tuned toward
  recall — "don't miss a vehicle that needs service" is the safety-conscious
  framing)
- Supplier reliability ↔ delay correlation: -0.65
- Mileage ↔ service frequency correlation: 0.70
