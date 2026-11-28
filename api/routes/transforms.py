"""
Module: api/routes/transforms.py
Description: API endpoints for feature engineering and transformations.
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import numpy as np
import pandas as pd
from api.session import session_store
from core.data_cleaner import CleaningOperation

router = APIRouter()


class DateTimeExtractionRequest(BaseModel):
    """Request for datetime feature extraction."""
    column: str
    extract_year: bool = True
    extract_month: bool = True
    extract_day: bool = True
    extract_dayofweek: bool = True
    extract_hour: bool = False
    extract_is_weekend: bool = True
    extract_quarter: bool = True
    reference_date: Optional[str] = None


class NumericInteractionRequest(BaseModel):
    """Request for numeric interaction features."""
    col_a: str
    col_b: str
    operation: str  # ratio, multiply, sum, diff
    output_name: Optional[str] = None


class BinningRequest(BaseModel):
    """Request for binning/discretization."""
    column: str
    n_bins: int = 5
    strategy: str = "quantile"  # quantile, uniform
    output_name: Optional[str] = None


class TextFeaturesRequest(BaseModel):
    """Request for text feature extraction."""
    column: str
    extract_char_length: bool = True
    extract_word_count: bool = True
    vectorize_method: Optional[str] = None  # tfidf, bow, None
    max_features: int = 50


class DateDiffRequest(BaseModel):
    """Request for the duration between two datetime columns."""
    start_col: str
    end_col: str
    unit: str = "days"  # days, hours, minutes
    output_name: Optional[str] = None


class MathTransformRequest(BaseModel):
    """Request for a mathematical transformation of a numeric column."""
    column: str
    method: str = "log1p"
    output_name: Optional[str] = None


class PreviewRequest(BaseModel):
    """Dry-run of a transformation: kind is datetime, interaction, binning, text, date_diff or math."""
    kind: str
    params: Dict[str, Any] = {}


def get_session_data(session_id: str):
    """Get session data or raise 404."""
    if session_id not in session_store:
        raise HTTPException(status_code=404, detail="Session not found. Please upload a dataset first.")
    return session_store[session_id]


def sync_session_after_transform(
    session_data: dict,
    df,
    transformer,
    op_type: str,
    col: str,
    strategy: str,
    details: str,
    params: dict
):
    """Synchronize DataFrame, metadata, created_features, and cleaning history."""
    session_data["df"] = df
    
    if "created_features" not in session_data or not isinstance(session_data["created_features"], list):
        session_data["created_features"] = []
    if hasattr(transformer, "created_features") and transformer.created_features:
        session_data["created_features"].extend(transformer.created_features)
    
    if "metadata" in session_data and isinstance(session_data["metadata"], dict):
        session_data["metadata"]["columns"] = list(df.columns)
        session_data["metadata"]["total_columns"] = len(df.columns)
        session_data["metadata"]["total_rows"] = len(df)
        
    cleaner = session_data.get("cleaner")
    if cleaner is not None:
        cleaner.df = df
        op = CleaningOperation(
            op_type=op_type,
            column=col,
            strategy=strategy,
            details=details,
            params=params
        )
        cleaner._save_state(op)
        session_data["cleaning_history"] = cleaner.history


@router.post("/datetime")
async def extract_datetime_features(request: DateTimeExtractionRequest, session_id: str):
    """
    Extract temporal features from a datetime column.
    """
    session_data = get_session_data(session_id)
    from core.feature_transformer import FeatureTransformer
    transformer = FeatureTransformer(session_data["df"])
    
    try:
        df, new_cols = transformer.extract_datetime_features(
            column=request.column,
            extract_year=request.extract_year,
            extract_month=request.extract_month,
            extract_day=request.extract_day,
            extract_dayofweek=request.extract_dayofweek,
            extract_hour=request.extract_hour,
            extract_is_weekend=request.extract_is_weekend,
            extract_quarter=request.extract_quarter,
            reference_date=request.reference_date
        )
        
        sync_session_after_transform(
            session_data=session_data,
            df=df,
            transformer=transformer,
            op_type="Ingénierie Temporelle",
            col=request.column,
            strategy="Décomposition temporelle",
            details=f"Création de {len(new_cols)} variables temporelles : {', '.join(new_cols)}",
            params={"created_columns": new_cols}
        )
        
        return {
            "message": f"{len(new_cols)} caractéristiques temporelles extraites de '{request.column}'",
            "new_columns": new_cols,
            "columns": list(df.columns)
        }
    
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Erreur d'extraction temporelle : {str(e)}")


@router.post("/numeric-interaction")
async def create_numeric_interaction(request: NumericInteractionRequest, session_id: str):
    """
    Create interaction features between two numeric columns.
    """
    session_data = get_session_data(session_id)
    from core.feature_transformer import FeatureTransformer
    transformer = FeatureTransformer(session_data["df"])
    
    try:
        df, new_col = transformer.create_numeric_interaction(
            col_a=request.col_a,
            col_b=request.col_b,
            operation=request.operation,
            output_name=request.output_name
        )
        
        sync_session_after_transform(
            session_data=session_data,
            df=df,
            transformer=transformer,
            op_type="Interaction Numérique",
            col=f"{request.col_a} & {request.col_b}",
            strategy=request.operation,
            details=f"Nouvelle variable créée : '{new_col}'",
            params={"output_column": new_col, "operation": request.operation}
        )
        
        return {
            "message": f"Caractéristique d'interaction '{new_col}' créée",
            "new_column": new_col,
            "columns": list(df.columns)
        }
    
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Erreur interaction numérique : {str(e)}")


@router.post("/binning")
async def bin_numeric_column(request: BinningRequest, session_id: str):
    """
    Discretize a continuous numeric column into bins.
    """
    session_data = get_session_data(session_id)
    from core.feature_transformer import FeatureTransformer
    transformer = FeatureTransformer(session_data["df"])
    
    try:
        df, new_col = transformer.bin_numeric_column(
            column=request.column,
            n_bins=request.n_bins,
            strategy=request.strategy,
            output_name=request.output_name
        )
        
        sync_session_after_transform(
            session_data=session_data,
            df=df,
            transformer=transformer,
            op_type="Discrétisation (Binning)",
            col=request.column,
            strategy=f"{request.strategy} ({request.n_bins} classes)",
            details=f"Variable discrétisée créée : '{new_col}'",
            params={"output_column": new_col, "n_bins": request.n_bins}
        )
        
        return {
            "message": f"Colonne '{request.column}' discrétisée en {request.n_bins} tranches dans '{new_col}'",
            "new_column": new_col,
            "columns": list(df.columns)
        }
    
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Erreur binning : {str(e)}")


@router.post("/text-features")
async def extract_text_features(request: TextFeaturesRequest, session_id: str):
    """
    Extract features from a text column.
    """
    session_data = get_session_data(session_id)
    from core.feature_transformer import FeatureTransformer
    transformer = FeatureTransformer(session_data["df"])
    
    try:
        df, new_cols = transformer.extract_text_features(
            column=request.column,
            extract_char_length=request.extract_char_length,
            extract_word_count=request.extract_word_count,
            vectorize_method=request.vectorize_method,
            max_features=request.max_features
        )
        
        sync_session_after_transform(
            session_data=session_data,
            df=df,
            transformer=transformer,
            op_type="Ingénierie Textuelle",
            col=request.column,
            strategy="Statistiques textuelles",
            details=f"Création de {len(new_cols)} caractéristiques textuelles : {', '.join(new_cols)}",
            params={"created_columns": new_cols}
        )
        
        return {
            "message": f"{len(new_cols)} caractéristiques textuelles extraites de '{request.column}'",
            "new_columns": new_cols,
            "columns": list(df.columns)
        }
    
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Erreur extraction texte : {str(e)}")


@router.get("/log")
async def get_features_log(session_id: str):
    """
    Get the log of created features.
    """
    session_data = get_session_data(session_id)
    log = session_data.get("created_features", [])
    return {"features_log": log}


@router.post("/date-diff")
async def compute_date_difference(request: DateDiffRequest, session_id: str):
    """
    Create a duration feature between two datetime columns.
    """
    session_data = get_session_data(session_id)
    from core.feature_transformer import FeatureTransformer
    transformer = FeatureTransformer(session_data["df"])

    try:
        df, new_col = transformer.compute_date_difference(
            start_col=request.start_col,
            end_col=request.end_col,
            unit=request.unit,
            output_name=request.output_name
        )
        sync_session_after_transform(
            session_data=session_data,
            df=df,
            transformer=transformer,
            op_type="Durée Temporelle",
            col=f"{request.start_col} → {request.end_col}",
            strategy=f"Différence en {request.unit}",
            details=f"Nouvelle variable créée : '{new_col}'",
            params={"output_column": new_col, "unit": request.unit}
        )
        return {
            "message": f"Durée '{new_col}' créée",
            "new_column": new_col,
            "columns": list(df.columns)
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Erreur durée temporelle : {str(e)}")


@router.post("/math")
async def math_transform(request: MathTransformRequest, session_id: str):
    """
    Apply a mathematical transformation (log, sqrt, z-score...) to a numeric column.
    """
    session_data = get_session_data(session_id)
    from core.feature_transformer import FeatureTransformer
    transformer = FeatureTransformer(session_data["df"])

    try:
        df, new_col = transformer.math_transform(
            column=request.column,
            method=request.method,
            output_name=request.output_name
        )
        sync_session_after_transform(
            session_data=session_data,
            df=df,
            transformer=transformer,
            op_type="Transformation Mathématique",
            col=request.column,
            strategy=request.method,
            details=f"Nouvelle variable créée : '{new_col}'",
            params={"output_column": new_col, "method": request.method}
        )
        return {
            "message": f"Transformation '{request.method}' appliquée dans '{new_col}'",
            "new_column": new_col,
            "columns": list(df.columns)
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Erreur transformation : {str(e)}")


def _run_transform(transformer, kind: str, p: Dict[str, Any]):
    """Runs a transformation on the transformer's copy; returns (df, new_cols, source_cols)."""
    if kind == "datetime":
        df, cols = transformer.extract_datetime_features(
            column=p["column"],
            extract_year=p.get("extract_year", True),
            extract_month=p.get("extract_month", True),
            extract_day=p.get("extract_day", True),
            extract_dayofweek=p.get("extract_dayofweek", True),
            extract_hour=p.get("extract_hour", False),
            extract_is_weekend=p.get("extract_is_weekend", True),
            extract_quarter=p.get("extract_quarter", True),
            reference_date=p.get("reference_date") or None
        )
        return df, cols, [p["column"]]
    if kind == "interaction":
        df, col = transformer.create_numeric_interaction(p["col_a"], p["col_b"], p.get("operation", "ratio"), p.get("output_name") or None)
        return df, [col], list(dict.fromkeys([p["col_a"], p["col_b"]]))
    if kind == "binning":
        df, col = transformer.bin_numeric_column(p["column"], int(p.get("n_bins", 5)), p.get("strategy", "quantile"), p.get("output_name") or None)
        return df, [col], [p["column"]]
    if kind == "text":
        df, cols = transformer.extract_text_features(
            column=p["column"],
            extract_char_length=p.get("extract_char_length", True),
            extract_word_count=p.get("extract_word_count", True),
            vectorize_method=p.get("vectorize_method") or None,
            max_features=int(p.get("max_features", 50))
        )
        return df, cols, [p["column"]]
    if kind == "date_diff":
        df, col = transformer.compute_date_difference(p["start_col"], p["end_col"], p.get("unit", "days"), p.get("output_name") or None)
        return df, [col], list(dict.fromkeys([p["start_col"], p["end_col"]]))
    if kind == "math":
        df, col = transformer.math_transform(p["column"], p.get("method", "log1p"), p.get("output_name") or None)
        return df, [col], [p["column"]]
    raise ValueError(f"Type de transformation inconnu : {kind}")


def _json_value(v):
    if v is None or (isinstance(v, float) and not np.isfinite(v)):
        return None
    if pd.isna(v) if not isinstance(v, (list, dict)) else False:
        return None
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating,)):
        return None if not np.isfinite(v) else round(float(v), 4)
    if isinstance(v, float):
        return round(v, 4)
    if isinstance(v, (np.bool_, bool)):
        return bool(v)
    if isinstance(v, (int, str)):
        return v
    return str(v)


def _column_profile(s: pd.Series) -> Dict[str, Any]:
    n = len(s)
    missing = int(s.isna().sum())
    profile = {
        "name": str(s.name),
        "dtype": str(s.dtype),
        "missing": missing,
        "missing_pct": round(missing / n * 100, 2) if n else 0.0,
        "unique": int(s.nunique(dropna=True)),
    }
    if pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s):
        x = pd.to_numeric(s, errors="coerce").replace([np.inf, -np.inf], np.nan).dropna()
        profile["kind"] = "numeric"
        if len(x):
            profile.update({
                "min": _json_value(x.min()), "max": _json_value(x.max()),
                "mean": _json_value(x.mean()), "std": _json_value(x.std()) if len(x) > 1 else 0.0,
            })
            if x.nunique() <= 15:
                vc = x.value_counts().sort_index()
                profile["discrete"] = [{"value": _json_value(k), "count": int(c)} for k, c in vc.items()]
            else:
                counts, edges = np.histogram(x, bins=20)
                profile["histogram"] = {"counts": counts.tolist(), "edges": [round(float(e), 4) for e in edges]}
    else:
        vc = s.astype(str).where(s.notna()).value_counts().head(10)
        profile["kind"] = "categorical"
        profile["top_values"] = [{"value": str(k), "count": int(c)} for k, c in vc.items()]
    return profile


@router.post("/preview")
async def preview_transform(request: PreviewRequest, session_id: str):
    """
    Dry-run a transformation on a copy of the dataset: new columns, sample rows and distributions.
    Nothing is written to the session.
    """
    session_data = get_session_data(session_id)
    from core.feature_transformer import FeatureTransformer
    transformer = FeatureTransformer(session_data["df"].copy())

    try:
        df, new_cols, source_cols = _run_transform(transformer, request.kind, request.params)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    existing = set(session_data["df"].columns)
    shown = [c for c in source_cols if c in df.columns] + new_cols[:8]
    sample = df[shown].head(8)
    return {
        "new_columns": new_cols,
        "overwrites": [c for c in new_cols if c in existing],
        "source_columns": source_cols,
        "sample_columns": shown,
        "sample": [[_json_value(v) for v in row] for row in sample.itertuples(index=False, name=None)],
        "profiles": [_column_profile(df[c]) for c in new_cols[:6]],
        "total_new": len(new_cols),
        "shape_after": [int(df.shape[0]), int(df.shape[1])],
    }
