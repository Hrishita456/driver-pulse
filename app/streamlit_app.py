from __future__ import annotations

import streamlit as st
import pandas as pd

from earnings.io import load_csv, normalize_columns
from earnings.profiling import (
    profile_columns,
    guess_time_columns,
    guess_id_columns,
    guess_amount_columns,
)
from earnings.metrics import build_earnings_table, summary_by_driver_day, hourly_pace
from earnings.forecast import goal_forecast

st.set_page_config(page_title="Driver Pulse v1 — Earnings", layout="wide")
st.title("Driver Pulse v1 — Earnings Prototype")
st.caption("Column analysis → Earnings summary → Goal forecast (pace-based).")

# -------------------------
# 1) Load earnings file
# -------------------------
st.sidebar.header("1) Load earnings file")
path = st.sidebar.text_input("CSV path", value="data/earnings.csv")
use_sample_rows = st.sidebar.checkbox("Load only first N rows", value=False)
nrows = st.sidebar.number_input(
    "N rows", min_value=100, max_value=2_000_000, value=50_000, step=10_000
)

df = None
try:
    df = load_csv(path, nrows=int(nrows) if use_sample_rows else None)
    df = normalize_columns(df)
except Exception as e:
    st.warning(f"Could not load file: {e}")

if df is None:
    st.stop()

st.success(f"Loaded {len(df):,} rows × {len(df.columns)} cols")

tab1, tab2, tab3 = st.tabs(
    ["A) Column Profiler", "B) Earnings Summary", "C) Goal Forecast"]
)

# -------------------------
# Optional: Load driver_goals file
# -------------------------
st.sidebar.header("1b) Load goals file (optional)")
use_goals = st.sidebar.checkbox("Use driver_goals file for goal + shift hours", value=True)
goals_path = st.sidebar.text_input("Goals CSV path", value="data/driver_goals.csv")

goals_df = None
goals_driver_col = None
goals_amount_col = None
goals_shift_col = None

if use_goals:
    try:
        goals_df = load_csv(goals_path)
        goals_df = normalize_columns(goals_df)

        goals_id_guess = guess_id_columns(goals_df)
        goals_amt_guess = guess_amount_columns(goals_df)

        goals_driver_default = next(
            (c for c in goals_id_guess if "driver" in c.lower()),
            goals_df.columns[0],
        )
        goals_amount_default = next(
            (c for c in goals_amt_guess if "goal" in c.lower() or "amount" in c.lower()),
            (goals_amt_guess[0] if goals_amt_guess else goals_df.columns[0]),
        )
        goals_shift_default = next(
            (c for c in goals_df.columns if "shift" in c.lower() and "hour" in c.lower()),
            next((c for c in goals_df.columns if "hour" in c.lower()), goals_df.columns[0]),
        )

        st.sidebar.markdown("**Map goals columns**")
        goals_driver_col = st.sidebar.selectbox(
            "goals: driver_id column",
            goals_df.columns,
            index=goals_df.columns.get_loc(goals_driver_default),
        )
        goals_amount_col = st.sidebar.selectbox(
            "goals: goal amount column",
            goals_df.columns,
            index=goals_df.columns.get_loc(goals_amount_default),
        )
        goals_shift_col = st.sidebar.selectbox(
            "goals: shift hours column",
            goals_df.columns,
            index=goals_df.columns.get_loc(goals_shift_default),
        )

        st.sidebar.success(f"Loaded goals: {len(goals_df):,} rows")
    except Exception as e:
        goals_df = None
        st.sidebar.warning(f"Could not load goals file: {e}")

# -------------------------
# Tab A: Column Profiler
# -------------------------
with tab1:
    st.subheader("A) Column Profiler")
    prof = profile_columns(df)
    st.dataframe(prof, use_container_width=True)

    st.markdown("#### Quick guesses")
    st.write("**Timestamp-like columns:**", guess_time_columns(df))
    st.write("**ID-like columns:**", guess_id_columns(df))
    st.write("**Amount-like columns:**", guess_amount_columns(df))

# -------------------------
# Tab B: Earnings Summary
# -------------------------
with tab2:
    st.subheader("B) Earnings Summary")

    st.sidebar.header("2) Map columns (earnings)")
    time_guess = guess_time_columns(df)
    id_guess = guess_id_columns(df)
    amt_guess = guess_amount_columns(df)

    driver_default = next((c for c in id_guess if "driver" in c.lower()), df.columns[0])
    trip_default = next((c for c in id_guess if "trip" in c.lower()), None)
    ts_default = time_guess[0] if time_guess else df.columns[0]
    amt_default = amt_guess[0] if amt_guess else df.columns[0]

    driver_col = st.sidebar.selectbox(
        "driver_id column", df.columns, index=df.columns.get_loc(driver_default)
    )
    trip_col = st.sidebar.selectbox(
        "trip_id column (optional)",
        ["(none)"] + list(df.columns),
        index=(1 + df.columns.get_loc(trip_default) if trip_default in df.columns else 0),
    )
    ts_col = st.sidebar.selectbox(
        "timestamp column", df.columns, index=df.columns.get_loc(ts_default)
    )
    amt_col = st.sidebar.selectbox(
        "earnings amount column", df.columns, index=df.columns.get_loc(amt_default)
    )

    trip_col_real = None if trip_col == "(none)" else trip_col

    earn = build_earnings_table(df, driver_col, trip_col_real, ts_col, amt_col)
    st.markdown("#### Cleaned earnings table")
    st.dataframe(earn.head(50), use_container_width=True)

    st.markdown("#### Summary by driver × day")
    summ = summary_by_driver_day(earn)
    st.dataframe(summ.head(200), use_container_width=True)

    st.markdown("#### Top drivers by total earnings")
    top = (
        summ.groupby("driver_id", as_index=False)["total_earnings"]
        .sum()
        .sort_values("total_earnings", ascending=False)
        .head(15)
    )
    st.bar_chart(top.set_index("driver_id")["total_earnings"])

# -------------------------
# Tab C: Goal Forecast
# -------------------------
with tab3:
    st.subheader("C) Goal Forecast")

    if "earn" not in locals():
        st.warning("Go to 'Earnings Summary' tab first to map columns.")
        st.stop()

    driver_ids = earn["driver_id"].astype(str).unique().tolist()
    if not driver_ids:
        st.warning("No driver IDs found after cleaning.")
        st.stop()

    c1, c2, c3 = st.columns(3)
    with c1:
        driver_pick = st.selectbox("Select driver", driver_ids, index=0)

    # Defaults (fallback)
    default_goal_amount = 2500.0
    default_shift_hours = 8.0

    # If goals file is loaded and has this driver, override defaults
    if use_goals and goals_df is not None and goals_driver_col and goals_amount_col and goals_shift_col:
        gmatch = goals_df[goals_df[goals_driver_col].astype(str) == str(driver_pick)]
        if not gmatch.empty:
            row = gmatch.iloc[0]
            try:
                default_goal_amount = float(row[goals_amount_col])
            except Exception:
                pass
            try:
                default_shift_hours = float(row[goals_shift_col])
            except Exception:
                pass

    with c2:
        goal_amount = st.number_input(
            "Goal amount",
            min_value=0.0,
            value=float(default_goal_amount),
            step=100.0,
        )
    with c3:
        shift_hours = st.number_input(
            "Assumed shift length (hours)",
            min_value=1.0,
            value=float(default_shift_hours),
            step=0.5,
        )

    h = hourly_pace(earn, driver_pick)
    if h.empty:
        st.warning("No hourly data for selected driver.")
        st.stop()

    f = goal_forecast(h, shift_hours_total=float(shift_hours), rolling_window=3)

    st.markdown("#### Hourly pace + forecast")
    st.dataframe(
        f[
            [
                "hour_bucket",
                "earnings",
                "cum_earnings",
                "pace_roll",
                "hours_remaining",
                "expected_end_earnings",
                "best_end_earnings",
                "worst_end_earnings",
            ]
        ].tail(50),
        use_container_width=True,
    )

    st.line_chart(
        f.set_index("hour_bucket")[
            ["cum_earnings", "expected_end_earnings", "best_end_earnings", "worst_end_earnings"]
        ]
    )

    latest = f.iloc[-1]
    expected_end = float(latest["expected_end_earnings"])
    gap = float(goal_amount) - expected_end

    if gap <= 0:
        st.success(
            f"Projected to meet goal. Expected end: {expected_end:.0f} (goal {float(goal_amount):.0f})."
        )
    else:
        rem = float(latest["hours_remaining"])
        req_extra_per_hr = (gap / rem) if rem > 0 else gap
        st.error(
            f"Projected to miss goal by ~{gap:.0f}. "
            f"Need ~+{req_extra_per_hr:.0f} earnings/hour for remaining {rem:.1f} hours."
        )
