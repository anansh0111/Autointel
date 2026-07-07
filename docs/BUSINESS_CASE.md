# Business Case Study: AutoIntel Motors

## The scenario

AutoIntel Motors is a fictional automotive manufacturer producing both
conventional (ICE), hybrid, and electric vehicles across four factories. Like
most manufacturers, its departments — sales, manufacturing, quality, and
service — historically operated on disconnected spreadsheets and siloed
reports. Executives couldn't see, in one place, *why* warranty costs were
rising or *which* supplier relationship was quietly eroding margin.

## The questions this platform answers

| Business question | Where it's answered |
|---|---|
| What will next month's/quarter's revenue be? | Sales Intelligence → Forecast tab (LightGBM, backtested) |
| Which suppliers cause the most delays and defects? | Manufacturing & Quality → Supplier Scores |
| Which factories are underperforming? | Manufacturing & Quality → Factory Efficiency |
| Which customers are likely to churn? | Customer Intelligence → Churn Risk (ML-driven) |
| Which vehicles are likely to need service soon? | Predictive Maintenance → Risk Scores (ML-driven) |
| What should management prioritize today? | Executive → Business Recommendations (rule-based decision-support engine) |
| Where is quality trending, and is it improving? | Manufacturing & Quality → Quality Trend |
| Which regions and dealers drive the most revenue? | Sales Intelligence → Regional & Dealer tab |

## The causal story the data tells

This isn't a dashboard sitting on random numbers — the synthetic data encodes
a real (simulated) operational chain:

1. **Supplier reliability** varies (0.3–0.99). Less reliable suppliers cause
   **longer production delays** (correlation confirmed at r = -0.65 in this
   dataset).
2. Delayed, rushed production batches have **higher defect rates** at
   inspection (r = -0.47 between supplier reliability and defect count).
3. Vehicles built from higher-defect batches carry that risk forward: they
   need service sooner and more often (the single strongest predictor in the
   maintenance risk model, per SHAP).
4. That shows up downstream as **warranty/service cost**, which the Executive
   dashboard's recommendation engine flags automatically when it crosses a
   threshold.

An executive using this platform sees not just "warranty costs are high" but
*which supplier's parts, in which factory's batches, are driving it* — the
kind of root-cause chain a real BI/DS hire is expected to be able to build
and explain.

## What a v2 would add

See [Roadmap](../README.md#roadmap--descoped-features) in the main README —
fleet/EV telematics, a churn model, and warranty-claims as a first-class
entity are the next-highest-value additions if this were a real product.
