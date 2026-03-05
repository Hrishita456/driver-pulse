from __future__ import annotations
import pandas as pd

def profile_columns(df: pd.DataFrame, sample_values: int = 5) -> pd.DataFrame:
    rows = []
    n = len(df)
    for c in df.columns:
        s = df[c]
        missing = int(s.isna().sum())
        missing_pct = (missing / n * 100) if n else 0.0
        nunique = int(s.nunique(dropna=True))
        dtype = str(s.dtype)

        num_min = num_max = num_mean = None
        if pd.api.types.is_numeric_dtype(s) and s.dropna().shape[0] > 0:
            num_min = float(s.min())
            num_max = float(s.max())
            num_mean = float(s.mean())

        samples = s.dropna().astype(str).head(sample_values).tolist()

        rows.append({
            "column": c,
            "dtype": dtype,
            "rows": n,
            "missing": missing,
            "missing_%": round(missing_pct, 2),
            "unique_non_null": nunique,
            "num_min": num_min,
            "num_max": num_max,
            "num_mean": num_mean,
            "sample_values": ", ".join(samples)
        })

    return pd.DataFrame(rows).sort_values(["missing_%", "unique_non_null"], ascending=[True, False])

def guess_time_columns(df: pd.DataFrame) -> list[str]:
    candidates = []
    for c in df.columns:
        lc = c.lower()
        if any(k in lc for k in ["time", "timestamp", "ts", "date", "created", "updated", "start", "end"]):
            candidates.append(c)
    return candidates

def guess_id_columns(df: pd.DataFrame) -> list[str]:
    candidates = []
    for c in df.columns:
        lc = c.lower()
        if lc.endswith("_id") or "driver" in lc or "trip" in lc:
            candidates.append(c)
    return candidates

def guess_amount_columns(df: pd.DataFrame) -> list[str]:
    candidates = []
    for c in df.columns:
        lc = c.lower()
        if any(k in lc for k in ["earn", "amount", "fare", "payout", "incent", "tip", "total"]):
            candidates.append(c)
    numeric_first = sorted(candidates, key=lambda x: 0 if pd.api.types.is_numeric_dtype(df[x]) else 1)
    return numeric_first
