"""
Module: api/routes/analysis.py
Description: API endpoints for data analysis operations.
"""

from fastapi import APIRouter, HTTPException
from typing import Dict, Any, List
import pandas as pd

from core.data_analyzer import DataAnalyzer
from api.models.analysis import AnalysisResults, ColumnProfile, ComparisonRequest
from api.session import session_store

router = APIRouter()


def get_session_data(session_id: str):
    """Get session data or raise 404."""
    if session_id not in session_store:
        raise HTTPException(status_code=404, detail="Session not found. Please upload a dataset first.")
    return session_store[session_id]


@router.post("/run", response_model=AnalysisResults)
async def run_analysis(session_id: str):
    """
    Run complete semantic analysis on the dataset.
    """
    session_data = get_session_data(session_id)
    df = session_data["df"]
    
    try:
        analyzer = DataAnalyzer()
        results = analyzer.analyze_dataset(df)
        
        # Store results in session
        session_data["analysis_results"] = results
        
        return AnalysisResults(**results)
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error running analysis: {str(e)}")


@router.get("/results", response_model=AnalysisResults)
async def get_analysis_results(session_id: str):
    """
    Get previously computed analysis results.
    """
    session_data = get_session_data(session_id)
    results = session_data.get("analysis_results")
    
    if results is None:
        raise HTTPException(status_code=404, detail="No analysis results found. Please run analysis first.")
    
    return AnalysisResults(**results)


@router.get("/profile/{column_name}", response_model=ColumnProfile)
async def get_column_profile(column_name: str, session_id: str):
    """
    Get detailed profile for a specific column.
    """
    session_data = get_session_data(session_id)
    results = session_data.get("analysis_results")
    
    if results is None:
        raise HTTPException(status_code=404, detail="No analysis results found. Please run analysis first.")
    
    profiles = results.get("profiles", {})
    
    if column_name not in profiles:
        raise HTTPException(status_code=404, detail=f"Column '{column_name}' not found in analysis results.")
    
    return ColumnProfile(**profiles[column_name])


@router.get("/correlations")
async def get_correlations(session_id: str):
    """
    Get correlation matrix for numeric columns.
    """
    session_data = get_session_data(session_id)
    results = session_data.get("analysis_results")
    
    if results is None:
        raise HTTPException(status_code=404, detail="No analysis results found. Please run analysis first.")
    
    return {"correlations": results.get("correlations", {})}


@router.get("/summary")
async def get_analysis_summary(session_id: str):
    """
    Get analysis summary only.
    """
    session_data = get_session_data(session_id)
    results = session_data.get("analysis_results")
    
    if results is None:
        raise HTTPException(status_code=404, detail="No analysis results found. Please run analysis first.")
    
    return {"summary": results.get("summary", {})}


@router.get("/correlation-heatmap")
async def get_correlation_heatmap(session_id: str):
    """
    Get correlation matrix data formatted for Plotly heatmap visualization.
    """
    session_data = get_session_data(session_id)
    results = session_data.get("analysis_results")
    
    if results is None:
        raise HTTPException(status_code=404, detail="No analysis results found. Please run analysis first.")
    
    correlations = results.get("correlations", {})
    
    if not correlations:
        return {
            "z": [],
            "x": [],
            "y": [],
            "message": "No numeric columns found for correlation analysis"
        }
    
    # Extract column names and correlation matrix
    columns = list(correlations.keys())
    z_matrix = []
    
    for col_y in columns:
        row = []
        for col_x in columns:
            # Get correlation value (handle self-correlation)
            if col_x == col_y:
                row.append(1.0)
            else:
                val = correlations.get(col_x, {}).get(col_y, 0.0)
                row.append(val)
        z_matrix.append(row)
    
    return {
        "z": z_matrix,
        "x": columns,
        "y": columns,
        "message": f"Correlation matrix for {len(columns)} numeric columns"
    }


@router.post("/compare")
async def compare_before_after(request: ComparisonRequest, session_id: str):
    """
    Compare original dataset with current (cleaned) dataset.
    Returns statistics for the entire dataset or a specific column.
    """
    session_data = get_session_data(session_id)
    df_current = session_data["df"]
    metadata = session_data["metadata"]
    
    # Get original dataset from session or reload from file
    df_original = session_data.get("initial_df")
    if df_original is None:
        from core.data_loader import load_dataset
        file_path = session_data["file_path"]
        df_original, _ = load_dataset(file_path)
    
    try:
        from core.comparison import dataset_comparison, column_comparison
        if request.column:
            if request.column not in df_current.columns:
                raise HTTPException(status_code=400, detail=f"Column '{request.column}' not found")
            return column_comparison(df_original, df_current, request.column)

        result = dataset_comparison(df_original, df_current)
        raw_history = session_data.get("cleaning_history", [])
        operations = [op.to_dict() if hasattr(op, "to_dict") else op for op in raw_history]
        result["operations_applied"] = len(operations)
        result["operations"] = operations
        return result

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Comparison error: {str(e)}")


# ---------------------------------------------------------------------------
# Live exploration endpoints (computed on the current dataframe of the session)
# ---------------------------------------------------------------------------
import numpy as np
from pydantic import BaseModel


def _jsonable(v):
    if v is None:
        return None
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        f = float(v)
        return None if np.isnan(f) or np.isinf(f) else round(f, 6)
    if isinstance(v, (pd.Timestamp,)):
        return v.isoformat()
    if isinstance(v, (np.bool_,)):
        return bool(v)
    return v


def _to_dt(s: pd.Series) -> pd.Series:
    try:
        return pd.to_datetime(s, errors="coerce", format="mixed")
    except (TypeError, ValueError):
        return pd.to_datetime(s, errors="coerce")


def _kind(s: pd.Series) -> str:
    if pd.api.types.is_bool_dtype(s):
        return "categorical"
    if pd.api.types.is_numeric_dtype(s):
        return "numeric"
    if pd.api.types.is_datetime64_any_dtype(s):
        return "datetime"
    non_null = s.dropna().astype(str)
    if len(non_null) and non_null.str.len().mean() > 30 and non_null.nunique() > 0.5 * len(non_null):
        return "text"
    if len(non_null) >= 5:
        parsed = _to_dt(non_null.head(200))
        if parsed.notna().mean() > 0.9 and non_null.head(200).str.contains(r"\d{2,4}[-/]\d{1,2}", regex=True).mean() > 0.9:
            return "datetime"
    return "categorical"


def _box(x: pd.Series) -> Dict[str, Any]:
    q1, med, q3 = x.quantile([0.25, 0.5, 0.75]).tolist()
    iqr = q3 - q1
    lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    inside = x[(x >= lo) & (x <= hi)]
    out = x[(x < lo) | (x > hi)]
    return {
        "q1": _jsonable(q1), "median": _jsonable(med), "q3": _jsonable(q3),
        "lowerfence": _jsonable(inside.min() if len(inside) else q1),
        "upperfence": _jsonable(inside.max() if len(inside) else q3),
        "outliers": int(len(out)),
        "outlier_values": [_jsonable(v) for v in out.sample(min(len(out), 300), random_state=0).tolist()],
        "iqr_bounds": [_jsonable(lo), _jsonable(hi)],
    }


def _top_counts(s: pd.Series, k: int = 15) -> List[Dict[str, Any]]:
    vc = s.dropna().astype(str).value_counts()
    rows = [{"value": str(i), "count": int(c)} for i, c in vc.head(k).items()]
    rest = int(vc.iloc[k:].sum())
    if rest:
        rows.append({"value": f"Autres ({len(vc) - k})", "count": rest, "other": True})
    return rows


@router.get("/explore/{column_name}")
async def explore_column(column_name: str, session_id: str):
    """Rich, chart-ready profile of one column of the current dataset."""
    df = get_session_data(session_id)["df"]
    if column_name not in df.columns:
        raise HTTPException(status_code=404, detail=f"Colonne introuvable : {column_name}")
    s = df[column_name]
    n = len(s)
    kind = _kind(s)
    out: Dict[str, Any] = {
        "column": column_name, "kind": kind, "dtype": str(s.dtype), "rows": n,
        "missing": int(s.isna().sum()), "missing_pct": round(float(s.isna().mean() * 100), 2) if n else 0.0,
        "unique": int(s.nunique()), "memory_kb": round(float(s.memory_usage(deep=True)) / 1024, 1),
    }
    if kind == "numeric":
        x = pd.to_numeric(s, errors="coerce").dropna().astype(float)
        if len(x):
            counts, edges = np.histogram(x, bins=min(30, max(5, int(np.sqrt(len(x))))) if x.nunique() > 1 else 1)
            mean, std = float(x.mean()), float(x.std()) if len(x) > 1 else 0.0
            skew = float(x.skew()) if len(x) > 2 else 0.0
            out.update({
                "stats": {k: _jsonable(v) for k, v in {
                    "mean": mean, "std": std, "min": x.min(), "max": x.max(), "median": x.median(),
                    "p05": x.quantile(0.05), "p95": x.quantile(0.95), "skew": skew,
                    "kurtosis": x.kurtosis() if len(x) > 3 else 0.0,
                    "cv": std / abs(mean) if mean else None, "sum": x.sum(),
                    "zeros": int((x == 0).sum()), "negatives": int((x < 0).sum()),
                }.items()},
                "histogram": {"counts": counts.tolist(), "edges": [_jsonable(e) for e in edges]},
                "box": _box(x),
                "shape": "Symétrique" if abs(skew) < 0.5 else ("Asymétrie à droite" if skew > 0 else "Asymétrie à gauche"),
            })
            if x.nunique() <= 15:
                out["discrete"] = [{"value": _jsonable(k), "count": int(c)} for k, c in x.value_counts().sort_index().items()]
    elif kind == "datetime":
        d = _to_dt(s).dropna()
        if len(d):
            span_days = (d.max() - d.min()).days
            freq = "D" if span_days <= 90 else ("W" if span_days <= 730 else "M")
            ts = d.dt.to_period(freq).value_counts().sort_index()
            out.update({
                "stats": {"min": d.min().isoformat(), "max": d.max().isoformat(), "span_days": int(span_days)},
                "timeline": {"x": [str(p.start_time.date()) for p in ts.index], "y": [int(v) for v in ts.values], "freq": freq},
                "weekday": [int((d.dt.dayofweek == i).sum()) for i in range(7)],
            })
    else:
        txt = s.dropna().astype(str)
        lengths = txt.str.len()
        vc = txt.value_counts()
        p = vc / vc.sum() if len(vc) else vc
        out.update({
            "top_values": _top_counts(s),
            "stats": {
                "mode": str(vc.index[0]) if len(vc) else None,
                "mode_pct": round(float(p.iloc[0] * 100), 2) if len(vc) else None,
                "entropy": round(float(-(p * np.log2(p)).sum()), 3) if len(vc) else 0.0,
                "avg_len": _jsonable(lengths.mean()) if len(lengths) else None,
                "max_len": int(lengths.max()) if len(lengths) else None,
                "singletons": int((vc == 1).sum()),
            },
        })
    return out


@router.get("/overview")
async def exploration_overview(session_id: str):
    """Dataset-level overview of the current dataframe: types, missing values, numeric summary, strongest correlations."""
    df = get_session_data(session_id)["df"]
    kinds = {c: _kind(df[c]) for c in df.columns}
    missing = [{"column": c, "missing": int(df[c].isna().sum()), "pct": round(float(df[c].isna().mean() * 100), 2) if len(df) else 0.0} for c in df.columns]
    num_cols = [c for c, k in kinds.items() if k == "numeric"]
    numeric_summary = []
    for c in num_cols:
        x = pd.to_numeric(df[c], errors="coerce").dropna()
        if not len(x):
            continue
        q1, q3 = x.quantile(0.25), x.quantile(0.75)
        iqr = q3 - q1
        numeric_summary.append({k: _jsonable(v) for k, v in {
            "column": c, "mean": x.mean(), "std": x.std(), "min": x.min(), "median": x.median(), "max": x.max(),
            "skew": x.skew() if len(x) > 2 else 0.0,
            "outliers": int(((x < q1 - 1.5 * iqr) | (x > q3 + 1.5 * iqr)).sum()),
        }.items()})
    pairs = []
    if len(num_cols) >= 2:
        corr = df[num_cols].corr()
        for i, a in enumerate(num_cols):
            for b in num_cols[i + 1:]:
                r = corr.loc[a, b]
                if pd.notna(r):
                    pairs.append({"a": a, "b": b, "r": round(float(r), 3)})
        pairs.sort(key=lambda p: -abs(p["r"]))
    # Missing-value pattern on a row sample (1 = missing)
    sample = df if len(df) <= 300 else df.sample(300, random_state=0).sort_index()
    return {
        "rows": int(len(df)), "cols": int(df.shape[1]),
        "duplicates": int(df.duplicated().sum()),
        "missing_cells": int(df.isna().sum().sum()),
        "memory_kb": round(float(df.memory_usage(deep=True).sum()) / 1024, 1),
        "kinds": kinds,
        "kind_counts": pd.Series(kinds).value_counts().to_dict() if kinds else {},
        "missing": missing,
        "missing_matrix": {"columns": list(df.columns), "z": sample.isna().astype(int).T.values.tolist()},
        "numeric_summary": numeric_summary,
        "top_pairs": pairs[:12],
    }


@router.get("/correlation-matrix")
async def correlation_matrix(session_id: str, method: str = "pearson"):
    """Correlation matrix of the current numeric columns (pearson, spearman or kendall)."""
    if method not in ("pearson", "spearman", "kendall"):
        raise HTTPException(status_code=400, detail="Méthode inconnue")
    df = get_session_data(session_id)["df"]
    num = df.select_dtypes(include="number")
    num = num.loc[:, num.nunique() > 1]
    if num.shape[1] < 2:
        return {"x": [], "z": [], "message": "Au moins deux variables numériques non constantes sont nécessaires."}
    corr = num.corr(method=method).round(3)
    return {"x": list(corr.columns), "z": [[_jsonable(v) for v in row] for row in corr.values.tolist()], "method": method}


class BivariateRequest(BaseModel):
    x: str
    y: str


@router.post("/bivariate")
async def bivariate(request: BivariateRequest, session_id: str):
    """Relationship between two columns: scatter + trend, grouped boxes, or contingency heatmap."""
    df = get_session_data(session_id)["df"]
    for c in (request.x, request.y):
        if c not in df.columns:
            raise HTTPException(status_code=404, detail=f"Colonne introuvable : {c}")
    if request.x == request.y:
        raise HTTPException(status_code=400, detail="Choisissez deux colonnes différentes.")
    kx, ky = _kind(df[request.x]), _kind(df[request.y])
    sub = df[[request.x, request.y]].dropna()
    res: Dict[str, Any] = {"x": request.x, "y": request.y, "kind_x": kx, "kind_y": ky, "n": int(len(sub))}

    if "datetime" in (kx, ky) and "numeric" in (kx, ky) and kx != ky:
        dcol, ncol = (request.x, request.y) if kx == "datetime" else (request.y, request.x)
        t = pd.DataFrame({"d": _to_dt(sub[dcol]), "v": pd.to_numeric(sub[ncol], errors="coerce")}).dropna()
        span = (t["d"].max() - t["d"].min()).days if len(t) else 0
        freq, label = ("MS", "mois") if span > 120 else (("W-MON", "semaine") if span > 30 else ("D", "jour"))
        g = t.set_index("d")["v"].resample(freq).agg(["mean", "min", "max", "count"]).dropna(subset=["mean"])
        res["mode"] = "line"
        res["date"], res["numeric"], res["period"] = dcol, ncol, label
        res["n"] = int(len(t))
        res["series"] = {"x": [d.isoformat() for d in g.index], "mean": [_jsonable(v) for v in g["mean"]],
                         "min": [_jsonable(v) for v in g["min"]], "max": [_jsonable(v) for v in g["max"]],
                         "count": [int(v) for v in g["count"]]}
        ordinal = t["d"].map(pd.Timestamp.toordinal)
        res["measures"] = {"spearman": _jsonable(ordinal.corr(t["v"], method="spearman")) if len(t) > 2 else None}
        return res

    def _cat(col, kind):
        s = sub[col]
        if kind != "datetime":
            return s.astype(str)
        d = _to_dt(s)
        span = (d.max() - d.min()).days if d.notna().any() else 0
        return d.dt.strftime("%Y-%m" if span > 120 else "%Y-%m-%d").fillna("NaT")

    if kx == "numeric" and ky == "numeric":
        xs, ys = sub[request.x].astype(float), sub[request.y].astype(float)
        pts = sub.sample(min(len(sub), 2000), random_state=0)
        res["mode"] = "scatter"
        res["points"] = {"x": [_jsonable(v) for v in pts[request.x]], "y": [_jsonable(v) for v in pts[request.y]]}
        if len(sub) > 2 and xs.nunique() > 1:
            slope, intercept = np.polyfit(xs, ys, 1)
            res["trend"] = {"slope": _jsonable(slope), "intercept": _jsonable(intercept),
                            "x": [_jsonable(xs.min()), _jsonable(xs.max())],
                            "y": [_jsonable(slope * xs.min() + intercept), _jsonable(slope * xs.max() + intercept)]}
            res["measures"] = {"pearson": _jsonable(xs.corr(ys)), "spearman": _jsonable(xs.corr(ys, method="spearman")),
                               "r2": _jsonable(xs.corr(ys) ** 2)}
        return res

    if (kx == "numeric") != (ky == "numeric"):
        num, cat = (request.x, request.y) if kx == "numeric" else (request.y, request.x)
        groups = _cat(cat, kx if cat == request.x else ky)
        top = groups.value_counts().head(12).index
        res["mode"] = "box"
        res["numeric"], res["category"] = num, cat
        res["groups"] = []
        for g in top:
            vals = sub.loc[groups == g, num].astype(float)
            res["groups"].append({"name": g, "n": int(len(vals)), "mean": _jsonable(vals.mean()), "median": _jsonable(vals.median()),
                                  "values": [_jsonable(v) for v in vals.sample(min(len(vals), 400), random_state=0)]})
        # Correlation ratio (eta squared)
        y = sub[num].astype(float)
        ss_tot = float(((y - y.mean()) ** 2).sum())
        ss_between = float(sum(len(v) * (v.mean() - y.mean()) ** 2 for _, v in y.groupby(groups)))
        res["measures"] = {"eta2": round(ss_between / ss_tot, 4) if ss_tot else None}
        return res

    a, b = _cat(request.x, kx), _cat(request.y, ky)
    ta, tb = a.value_counts().head(12).index, b.value_counts().head(12).index
    mask = a.isin(ta) & b.isin(tb)
    ct = pd.crosstab(a[mask], b[mask])
    res["mode"] = "heatmap"
    res["table"] = {"x": [str(c) for c in ct.columns], "y": [str(i) for i in ct.index], "z": ct.values.tolist()}
    full = pd.crosstab(a, b)
    try:
        from scipy.stats import chi2_contingency
        chi2 = chi2_contingency(full)[0]
        r, k = full.shape
        v = np.sqrt(chi2 / (full.values.sum() * max(1, min(r - 1, k - 1))))
        res["measures"] = {"cramers_v": _jsonable(v)}
    except Exception:
        res["measures"] = {}
    return res
