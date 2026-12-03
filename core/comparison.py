"""
Module: core/comparison.py
Description: Before/after statistics between the originally loaded dataset and the current (cleaned/transformed) one.
"""

from typing import Any, Dict, Optional
import numpy as np
import pandas as pd


def _r(value, nd=4):
    try:
        if value is None or pd.isna(value):
            return None
        return round(float(value), nd)
    except (TypeError, ValueError):
        return None


def _summary(df: pd.DataFrame) -> Dict[str, Any]:
    cells = max(df.shape[0] * df.shape[1], 1)
    missing = int(df.isna().sum().sum())
    numeric = df.select_dtypes(include="number").shape[1]
    return {
        "rows": int(len(df)),
        "cols": int(df.shape[1]),
        "total_missing": missing,
        "duplicate_rows": int(df.duplicated().sum()),
        "completeness_pct": round(100 - missing / cells * 100, 2),
        "memory_kb": round(df.memory_usage(deep=True).sum() / 1024, 1),
        "numeric_cols": int(numeric),
        "categorical_cols": int(df.shape[1] - numeric),
    }


def _series_stats(s: Optional[pd.Series]) -> Optional[Dict[str, Any]]:
    if s is None:
        return None
    n = max(len(s), 1)
    stats = {
        "dtype": str(s.dtype),
        "count": int(s.notna().sum()),
        "missing_count": int(s.isna().sum()),
        "missing_pct": round(s.isna().sum() / n * 100, 2),
        "unique_count": int(s.nunique()),
    }
    if pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s):
        x = s.dropna()
        q1, q3 = (x.quantile(0.25), x.quantile(0.75)) if len(x) else (None, None)
        iqr = (q3 - q1) if q1 is not None else None
        outliers = int(((x < q1 - 1.5 * iqr) | (x > q3 + 1.5 * iqr)).sum()) if iqr is not None else 0
        stats.update({
            "mean": _r(x.mean()), "std": _r(x.std()), "min": _r(x.min()), "q1": _r(q1),
            "median": _r(x.median()), "q3": _r(q3), "max": _r(x.max()),
            "skewness": _r(x.skew()), "outliers_iqr": outliers,
        })
    else:
        top = s.astype("string").fillna("∅ (manquant)").value_counts().head(8)
        stats["top_values"] = [{"value": str(k), "count": int(v)} for k, v in top.items()]
    return stats


def dataset_comparison(df_original: pd.DataFrame, df_current: pd.DataFrame) -> Dict[str, Any]:
    original, current = _summary(df_original), _summary(df_current)
    orig_cols, cur_cols = list(df_original.columns), list(df_current.columns)
    columns = []
    for col in list(dict.fromkeys(orig_cols + cur_cols)):
        before = df_original[col] if col in df_original.columns else None
        after = df_current[col] if col in df_current.columns else None
        status = "ajoutée" if before is None else "supprimée" if after is None else "conservée"
        row = {
            "column": col,
            "status": status,
            "dtype_before": str(before.dtype) if before is not None else None,
            "dtype_after": str(after.dtype) if after is not None else None,
            "missing_before": int(before.isna().sum()) if before is not None else None,
            "missing_after": int(after.isna().sum()) if after is not None else None,
            "unique_before": int(before.nunique()) if before is not None else None,
            "unique_after": int(after.nunique()) if after is not None else None,
            "mean_before": None, "mean_after": None,
        }
        for key, s in (("mean_before", before), ("mean_after", after)):
            if s is not None and pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s):
                row[key] = _r(s.mean())
        row["changed"] = status != "conservée" or any(
            row[f"{k}_before"] != row[f"{k}_after"] for k in ("dtype", "missing", "unique", "mean"))
        columns.append(row)

    return {
        "original": original,
        "current": current,
        "changes": {
            "rows_removed": original["rows"] - current["rows"],
            "cols_removed": original["cols"] - current["cols"],
            "missing_resolved": original["total_missing"] - current["total_missing"],
            "duplicates_removed": original["duplicate_rows"] - current["duplicate_rows"],
            "completeness_gain": round(current["completeness_pct"] - original["completeness_pct"], 2),
            "added_columns": [c for c in cur_cols if c not in orig_cols],
            "removed_columns": [c for c in orig_cols if c not in cur_cols],
            "modified_columns": [c["column"] for c in columns if c["status"] == "conservée" and c["changed"]],
        },
        "columns": columns,
    }


def column_comparison(df_original: pd.DataFrame, df_current: pd.DataFrame, column: str) -> Dict[str, Any]:
    before = df_original[column] if column in df_original.columns else None
    after = df_current[column]
    original, current = _series_stats(before), _series_stats(after)

    histogram = None
    if current and "mean" in current and (original is None or "mean" in original):
        values = [s.dropna().astype(float) for s in (before, after) if s is not None]
        allv = pd.concat(values) if values else pd.Series(dtype=float)
        if len(allv) and allv.min() != allv.max():
            edges = np.histogram_bin_edges(allv, bins=30)
            histogram = {
                "edges": [round(float(e), 6) for e in edges],
                "before": np.histogram(before.dropna().astype(float), bins=edges)[0].tolist() if before is not None else None,
                "after": np.histogram(after.dropna().astype(float), bins=edges)[0].tolist(),
            }

    o = original or {}
    return {
        "column": column,
        "is_new": before is None,
        "original": original,
        "current": current,
        "histogram": histogram,
        "changes": {
            "rows_changed": len(df_original) - len(df_current),
            "missing_change": current["missing_count"] - o.get("missing_count", 0),
            "unique_change": current["unique_count"] - o.get("unique_count", 0),
            "values_modified": int((before.reindex(after.index).astype("string").fillna("∅") != after.astype("string").fillna("∅")).sum())
            if before is not None else None,
        },
    }
