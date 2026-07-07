"""
Sales Forecasting — monthly revenue time series.

With ~36 months of history, a pure ML model trained on lags has very few rows to
learn from, so this uses a hybrid approach that's standard practice for short
business time series: decompose into trend + seasonality, then use a LightGBM
regressor on engineered calendar + lag features for the residual/short-horizon
prediction, validated with walk-forward (expanding window) backtesting rather
than a single random train/test split, which would leak future information into
training for a temporal problem.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import pandas as pd
import numpy as np
import joblib
import mlflow
from sklearn.metrics import mean_absolute_error, mean_absolute_percentage_error
import lightgbm as lgb

from app.db.session import SessionLocal
from app.models import models as m

ARTIFACT_DIR = os.path.join(os.path.dirname(__file__), "artifacts")
os.makedirs(ARTIFACT_DIR, exist_ok=True)

N_LAGS = 3


def build_monthly_series():
    db = SessionLocal()
    try:
        sales = pd.read_sql(db.query(m.Sale).statement, db.bind)
    finally:
        db.close()

    sales["date"] = pd.to_datetime(sales["date"])
    sales["month"] = sales["date"].dt.to_period("M")
    monthly = sales.groupby("month").agg(revenue=("amount", "sum"), units=("amount", "count")).reset_index()

    # Drop the current in-progress month — it only has partial data (e.g. 1 day out of 30),
    # which would otherwise look like a revenue collapse and corrupt both training and backtest.
    current_period = pd.Timestamp.today().to_period("M")
    monthly = monthly[monthly["month"] < current_period]

    monthly["month"] = monthly["month"].astype(str)
    monthly = monthly.sort_values("month").reset_index(drop=True)
    return monthly


def make_features(monthly: pd.DataFrame) -> pd.DataFrame:
    df = monthly.copy()
    df["month_dt"] = pd.to_datetime(df["month"])
    df["month_num"] = df["month_dt"].dt.month
    df["month_sin"] = np.sin(2 * np.pi * df["month_num"] / 12)
    df["month_cos"] = np.cos(2 * np.pi * df["month_num"] / 12)
    df["time_idx"] = np.arange(len(df))

    for lag in range(1, N_LAGS + 1):
        df[f"revenue_lag{lag}"] = df["revenue"].shift(lag)
    df["revenue_roll3"] = df["revenue"].shift(1).rolling(3).mean()

    return df


def walk_forward_backtest(df: pd.DataFrame, feature_cols: list, min_train_size: int = 12):
    """Expanding-window backtest: train on months [0:t], predict month t+1, slide forward."""
    errors_mae, errors_mape = [], []
    for t in range(min_train_size, len(df) - 1):
        train = df.iloc[:t]
        test = df.iloc[t:t + 1]
        if test[feature_cols].isna().any(axis=1).iloc[0]:
            continue
        model = lgb.LGBMRegressor(n_estimators=150, learning_rate=0.08, max_depth=4, min_child_samples=3, verbosity=-1)
        model.fit(train[feature_cols], train["revenue"])
        pred = model.predict(test[feature_cols])[0]
        actual = test["revenue"].iloc[0]
        errors_mae.append(abs(pred - actual))
        errors_mape.append(abs(pred - actual) / actual)
    return np.mean(errors_mae) if errors_mae else None, np.mean(errors_mape) if errors_mape else None


def train():
    monthly = build_monthly_series()
    print(f"Monthly series length: {len(monthly)} months ({monthly['month'].iloc[0]} to {monthly['month'].iloc[-1]})")

    df = make_features(monthly)
    feature_cols = ["month_sin", "month_cos", "time_idx", "revenue_lag1", "revenue_lag2", "revenue_lag3", "revenue_roll3"]
    df_valid = df.dropna(subset=feature_cols).reset_index(drop=True)

    mlflow_db_path = os.path.join(os.path.dirname(__file__), "..", "..", "mlflow.db")
    mlflow.set_tracking_uri(f"sqlite:///{mlflow_db_path}")
    mlflow.set_experiment("sales_forecasting")

    with mlflow.start_run(run_name="lightgbm_revenue_forecast"):
        mae, mape = walk_forward_backtest(df_valid, feature_cols, min_train_size=8)
        if mae is not None:
            mlflow.log_metric("backtest_mae", mae)
            mlflow.log_metric("backtest_mape", mape)
            print(f"Walk-forward backtest: MAE=${mae:,.0f}  MAPE={mape*100:.1f}%")

        # Final model trained on ALL available data, used for live forward forecasting
        final_model = lgb.LGBMRegressor(n_estimators=200, learning_rate=0.06, max_depth=4, min_child_samples=3, verbosity=-1)
        final_model.fit(df_valid[feature_cols], df_valid["revenue"])
        mlflow.log_param("n_lags", N_LAGS)
        mlflow.log_param("model_type", "LightGBM Regressor + calendar/lag features")

        joblib.dump({
            "model": final_model,
            "feature_cols": feature_cols,
            "last_known": df_valid.iloc[-N_LAGS:][["month", "revenue"]].to_dict(orient="records"),
            "history": monthly.to_dict(orient="records"),
            "backtest_mape": mape,
        }, f"{ARTIFACT_DIR}/forecast_model.joblib")

    print(f"Model saved to {ARTIFACT_DIR}/forecast_model.joblib")
    return mae, mape


if __name__ == "__main__":
    train()
