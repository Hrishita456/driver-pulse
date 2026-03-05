from __future__ import annotations
import pandas as pd

def goal_forecast(
    hourly: pd.DataFrame,
    shift_hours_total: float = 8.0,
    rolling_window: int = 3
) -> pd.DataFrame:
    if hourly.empty:
        return hourly

    h = hourly.copy()
    h["pace_roll"] = h["earnings"].rolling(rolling_window, min_periods=1).mean()
    h["pace_std"] = h["earnings"].rolling(rolling_window, min_periods=2).std().fillna(0.0)

    t0 = h["hour_bucket"].iloc[0]
    h["hours_done"] = (h["hour_bucket"] - t0).dt.total_seconds() / 3600.0
    h["hours_done"] = h["hours_done"].clip(lower=0.0)

    h["hours_remaining"] = (shift_hours_total - h["hours_done"]).clip(lower=0.0)

    h["expected_additional"] = h["pace_roll"] * h["hours_remaining"]
    h["expected_end_earnings"] = h["cum_earnings"] + h["expected_additional"]

    h["best_end_earnings"] = h["cum_earnings"] + (h["pace_roll"] + h["pace_std"]) * h["hours_remaining"]
    h["worst_end_earnings"] = h["cum_earnings"] + (h["pace_roll"] - h["pace_std"]) * h["hours_remaining"]
    return h
