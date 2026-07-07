"""
Recursive multi-step forecasting: predict month t+1, feed it back in as a lag
feature to predict t+2, and so on. Uncertainty bounds widen with horizon since
each step compounds the previous step's prediction error — this is deliberately
modeled as growing rather than constant, which is what actually happens in
recursive forecasting and is worth being honest about in a dashboard.
"""
import os
import joblib
import numpy as np
import pandas as pd

ARTIFACT_PATH = os.path.join(os.path.dirname(__file__), "artifacts", "forecast_model.joblib")

_cache = None


def _load():
    global _cache
    if _cache is None:
        _cache = joblib.load(ARTIFACT_PATH)
    return _cache


def forecast_revenue(db, months_ahead: int = 3):
    artifact = _load()
    model = artifact["model"]
    feature_cols = artifact["feature_cols"]
    history = pd.DataFrame(artifact["history"])
    history["month_dt"] = pd.to_datetime(history["month"])

    backtest_mape = artifact.get("backtest_mape") or 0.15

    series = history.set_index("month_dt")["revenue"].copy()
    last_month = series.index.max()
    time_idx_start = len(series)

    predictions = []
    working_series = series.copy()

    for step in range(1, months_ahead + 1):
        next_month = (last_month.to_period("M") + step).to_timestamp()
        month_num = next_month.month

        lag1 = working_series.iloc[-1]
        lag2 = working_series.iloc[-2] if len(working_series) >= 2 else lag1
        lag3 = working_series.iloc[-3] if len(working_series) >= 3 else lag2
        roll3 = working_series.iloc[-3:].mean()

        feat = pd.DataFrame([{
            "month_sin": np.sin(2 * np.pi * month_num / 12),
            "month_cos": np.cos(2 * np.pi * month_num / 12),
            "time_idx": time_idx_start + step - 1,
            "revenue_lag1": lag1,
            "revenue_lag2": lag2,
            "revenue_lag3": lag3,
            "revenue_roll3": roll3,
        }])[feature_cols]

        pred = float(model.predict(feat)[0])
        pred = max(pred, 0.0)

        # Uncertainty widens with horizon: step 1 uses backtest MAPE directly,
        # each further step compounds ~1.4x to reflect accumulating forecast error.
        step_mape = backtest_mape * (1.4 ** (step - 1))
        lower = pred * (1 - step_mape)
        upper = pred * (1 + step_mape)

        predictions.append({
            "month": next_month.strftime("%Y-%m"),
            "predicted_revenue": round(pred, 2),
            "lower_bound": round(max(lower, 0), 2),
            "upper_bound": round(upper, 2),
        })

        working_series[next_month] = pred

    return {
        "forecast": predictions,
        "model_backtest_mape": round(backtest_mape, 4),
        "based_on_history_through": last_month.strftime("%Y-%m"),
    }
