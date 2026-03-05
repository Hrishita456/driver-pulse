from __future__ import annotations
import pandas as pd
import numpy as np

def build_earnings_table(
    df: pd.DataFrame,
    driver_col: str,
    trip_col: str | None,
    ts_col: str,
    amount_col: str,
) -> pd.DataFrame:
    out = df.copy()
    out = out.dropna(subset=[driver_col, ts_col, amount_col])
    out[amount_col] = pd.to_numeric(out[amount_col], errors="coerce")
    out = out.dropna(subset=[amount_col])

    out[ts_col] = pd.to_datetime(out[ts_col], errors="coerce")
    out = out.dropna(subset=[ts_col])

    out["date"] = out[ts_col].dt.date
    out["hour"] = out[ts_col].dt.hour

    cols = [driver_col, ts_col, "date", "hour", amount_col]
    if trip_col and trip_col in out.columns:
        cols.insert(1, trip_col)

    renamed = {
        driver_col: "driver_id",
        ts_col: "timestamp",
        amount_col: "earnings_amount",
    }
    if trip_col and trip_col in out.columns:
        renamed[trip_col] = "trip_id"

    return out[cols].rename(columns=renamed)

def summary_by_driver_day(earn: pd.DataFrame) -> pd.DataFrame:
    if "trip_id" in earn.columns:
        trips_agg = ("trip_id", "nunique")
    else:
        trips_agg = ("timestamp", "count")

    g = earn.groupby(["driver_id", "date"], as_index=False).agg(
        trips=trips_agg,
        total_earnings=("earnings_amount", "sum"),
        avg_earnings=("earnings_amount", "mean"),
    )
    return g.sort_values(["driver_id", "date"])

def hourly_pace(earn: pd.DataFrame, driver_id: str) -> pd.DataFrame:
    d = earn[earn["driver_id"].astype(str) == str(driver_id)].copy()
    if d.empty:
        return d
    d["timestamp"] = pd.to_datetime(d["timestamp"], errors="coerce")
    d = d.dropna(subset=["timestamp"])
    d["hour_bucket"] = d["timestamp"].dt.floor("H")

    h = d.groupby("hour_bucket", as_index=False).agg(
        earnings=("earnings_amount", "sum"),
        events=("earnings_amount", "size"),
    ).sort_values("hour_bucket")

    h["cum_earnings"] = h["earnings"].cumsum()
    h["hours_elapsed"] = (h["hour_bucket"] - h["hour_bucket"].iloc[0]).dt.total_seconds() / 3600.0
    h["hours_elapsed"] = h["hours_elapsed"].replace(0, np.nan)
    h["avg_pace_per_hr"] = h["cum_earnings"] / h["hours_elapsed"]
    h["avg_pace_per_hr"] = h["avg_pace_per_hr"].fillna(h["earnings"])
    return h
