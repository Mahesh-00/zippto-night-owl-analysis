"""
Four-Week Night Demand Forecast for Zippto Night Owl.

Uses historical daily & weekly night delivered orders (Weeks 9-16) with a
chronological train/test split (no future leakage):
- Train: Weeks 9-14 (42 days)
- Validation Test: Weeks 15-16 (14 days)
- Compares Baseline (7-day Moving Average) vs Ridge Regression (trend + day-of-week)
- Evaluates MAE, RMSE, MAPE on the chronological test set
- Forecasts next 4 weeks (Weeks 17-20) with 95% prediction intervals.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
PROCESSED_DIR = BASE_DIR / "data" / "processed"
REPORTS_DIR = BASE_DIR / "reports"


def _build_features(dates: pd.DatetimeIndex, start_date: pd.Timestamp) -> np.ndarray:
    t = (dates - start_date).days.to_numpy(dtype=float)
    dow = dates.day_of_week.to_numpy()
    # One-hot day-of-week (6 cols, Mon=baseline) + linear trend
    dow_ohe = np.column_stack([(dow == d).astype(float) for d in range(1, 7)])
    return np.column_stack([t, dow_ohe])


def _fit_ridge(X: np.ndarray, y: np.ndarray, alpha: float = 1.0) -> tuple[np.ndarray, float]:
    """Closed-form Ridge regression with unpenalized intercept."""
    Xc = np.column_stack([np.ones(len(X)), X])
    reg = np.eye(Xc.shape[1]) * alpha
    reg[0, 0] = 0.0
    beta = np.linalg.solve(Xc.T @ Xc + reg, Xc.T @ y)
    return beta[1:], float(beta[0])


def _predict_ridge(X: np.ndarray, coef: np.ndarray, intercept: float) -> np.ndarray:
    return X @ coef + intercept


def run_demand_forecast() -> dict[str, Any]:
    """Run chronological train/test evaluation and 4-week night demand forecast."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    orders = pd.read_csv(PROCESSED_DIR / "cleaned_orders.csv", low_memory=False)
    night_deliv = orders[
        (orders["status"] == "DELIVERED")
        & (orders["is_since_launch"] == True)
        & (orders["is_night_order"] == True)
    ].copy()
    night_deliv["order_date_ist"] = pd.to_datetime(night_deliv["order_date_ist"])

    daily = (
        night_deliv.groupby("order_date_ist", as_index=False)
        .agg(night_orders=("order_id", "count"))
        .sort_values("order_date_ist")
    )
    start_dt = pd.Timestamp("2026-09-28")
    end_dt = daily["order_date_ist"].max()
    full_idx = pd.date_range(start_dt, end_dt, freq="D")
    daily = daily.set_index("order_date_ist").reindex(full_idx, fill_value=0).reset_index()
    daily = daily.rename(columns={"index": "date"})
    daily["week_number"] = ((daily["date"] - start_dt).dt.days // 7) + 9

    # Chronological split: Train = Weeks 9-14 (first 42 days), Test = Weeks 15-16 (last 14 days)
    train = daily.iloc[:42].copy()
    test = daily.iloc[42:].copy()

    # Model 1: Baseline (Last 7-day Moving Average from train)
    baseline_val = float(train["night_orders"].tail(7).mean())
    test["pred_baseline"] = baseline_val

    # Model 2: Ridge Regression (Trend + Day-of-Week seasonality)
    X_train = _build_features(pd.DatetimeIndex(train["date"]), start_dt)
    y_train = train["night_orders"].to_numpy(dtype=float)
    X_test = _build_features(pd.DatetimeIndex(test["date"]), start_dt)
    y_test = test["night_orders"].to_numpy(dtype=float)

    coef, intercept = _fit_ridge(X_train, y_train, alpha=1.0)
    test["pred_ridge"] = np.clip(_predict_ridge(X_test, coef, intercept), 0, None)

    metrics = []
    for name, col in [("7-Day Moving Avg Baseline", "pred_baseline"), ("Ridge (Trend + DoW)", "pred_ridge")]:
        y_hat = test[col].to_numpy(dtype=float)
        mae = float(np.mean(np.abs(y_test - y_hat)))
        rmse = float(np.sqrt(np.mean((y_test - y_hat) ** 2)))
        mape = float(np.mean(np.abs((y_test - y_hat) / np.maximum(y_test, 1.0))) * 100.0)
        metrics.append({"model": name, "mae": mae, "rmse": rmse, "mape_pct": mape})
    metrics_df = pd.DataFrame(metrics)

    # Refit Ridge on full Weeks 9-16 for 4-week (28-day) forward forecast (Weeks 17-20)
    X_full = _build_features(pd.DatetimeIndex(daily["date"]), start_dt)
    y_full = daily["night_orders"].to_numpy(dtype=float)
    f_coef, f_int = _fit_ridge(X_full, y_full, alpha=1.0)
    resid_std = float(np.std(y_full - _predict_ridge(X_full, f_coef, f_int), ddof=1))

    future_dates = pd.date_range(end_dt + pd.Timedelta(days=1), periods=28, freq="D")
    X_future = _build_features(future_dates, start_dt)
    y_future = np.clip(_predict_ridge(X_future, f_coef, f_int), 0, None)

    future_df = pd.DataFrame({
        "date": future_dates,
        "week_number": ((future_dates - start_dt).days // 7) + 9,
        "predicted_orders": y_future,
        "ci_low": np.clip(y_future - 1.96 * resid_std, 0, None),
        "ci_high": y_future + 1.96 * resid_std,
    })

    # Weekly aggregation for clean visualization
    hist_weekly = (
        daily.groupby("week_number", as_index=False)["night_orders"]
        .sum()
        .assign(type="Actual")
    )
    fcst_weekly = (
        future_df.groupby("week_number", as_index=False)
        .agg(
            night_orders=("predicted_orders", "sum"),
            ci_low=("ci_low", "sum"),
            ci_high=("ci_high", "sum"),
        )
        .assign(type="Forecast")
    )

    test.to_csv(REPORTS_DIR / "forecast_validation_daily.csv", index=False)
    metrics_df.to_csv(REPORTS_DIR / "forecast_metrics.csv", index=False)
    future_df.to_csv(REPORTS_DIR / "forecast_4weeks_daily.csv", index=False)
    pd.concat([hist_weekly, fcst_weekly], ignore_index=True).to_csv(
        REPORTS_DIR / "forecast_weekly_summary.csv", index=False
    )
    logger.info("Demand forecast complete.")
    return {
        "metrics": metrics_df,
        "test_daily": test,
        "future_daily": future_df,
        "hist_weekly": hist_weekly,
        "fcst_weekly": fcst_weekly,
    }


if __name__ == "__main__":
    res = run_demand_forecast()
    print("=== FORECAST EVALUATION (WEEKS 15-16 TEST) ===")
    print(res["metrics"].to_string(index=False))
    print("\n=== 4-WEEK FORECAST (WEEKS 17-20) ===")
    print(res["fcst_weekly"].to_string(index=False))
