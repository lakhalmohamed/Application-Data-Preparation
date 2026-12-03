"""
Module: api/routes/ml.py
Description: API endpoints for Machine Learning preparation.
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
import numpy as np

from core.ml_preprocessor import MLPreprocessor
from api.session import session_store


def convert_numpy_types(obj):
    """Convert numpy types to Python native types for JSON serialization."""
    if isinstance(obj, np.integer):
        return int(obj)
    elif isinstance(obj, np.floating):
        return float(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    elif isinstance(obj, np.bool_):
        return bool(obj)
    elif isinstance(obj, dict):
        return {k: convert_numpy_types(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_numpy_types(item) for item in obj]
    return obj

router = APIRouter()


class SupervisedMLRequest(BaseModel):
    """Request for supervised ML pipeline."""
    target_col: str
    feature_cols: Optional[List[str]] = None
    test_size: float = 0.2
    split_strategy: str = "stratified"  # stratified, random, chronological
    temporal_col: Optional[str] = None
    numeric_scaler: str = "standard"  # standard, minmax, robust, none
    categorical_encoder: str = "onehot"  # onehot, ordinal, target, frequency, none
    random_state: int = 42
    resampling: str = "none"  # none, smote (training split only)
    cv_folds: int = Field(default=5, ge=0, le=20)  # 0 disables cross-validation
    cv_model: str = "auto"  # auto, logistic_regression, ridge, random_forest, gradient_boosting, decision_tree, knn
    cv_repeats: int = Field(default=1, ge=1, le=10)  # >1 -> repeated (stratified) K-fold
    ordinal_orders: Optional[Dict[str, List[str]]] = None  # column -> ordered categories (low -> high)
    track_mlflow: bool = False
    mlflow_experiment: str = "AutoDataPrep"


class UnsupervisedMLRequest(BaseModel):
    """Request for unsupervised ML pipeline."""
    feature_cols: Optional[List[str]] = None
    numeric_scaler: str = "standard"
    categorical_encoder: str = "onehot"


def get_session_data(session_id: str):
    """Get session data or raise 404."""
    if session_id not in session_store:
        raise HTTPException(status_code=404, detail="Session not found. Please upload a dataset first.")
    return session_store[session_id]


@router.post("/supervised")
async def build_supervised_pipeline(request: SupervisedMLRequest, session_id: str):
    """
    Build and fit a supervised ML pipeline with zero data leakage.
    """
    session_data = get_session_data(session_id)
    
    # Get df from session - it might be stored directly or in cleaner
    if "df" in session_data:
        df = session_data["df"]
    elif "cleaner" in session_data and hasattr(session_data["cleaner"], "df"):
        df = session_data["cleaner"].df
    else:
        raise HTTPException(status_code=400, detail="No dataset found in session. Please upload a dataset first.")
    
    try:
        preprocessor = MLPreprocessor(df)
        results = preprocessor.build_supervised_pipeline(
            target_col=request.target_col,
            feature_cols=request.feature_cols,
            test_size=request.test_size,
            split_strategy=request.split_strategy,
            temporal_col=request.temporal_col,
            numeric_scaler=request.numeric_scaler,
            categorical_encoder=request.categorical_encoder,
            random_state=request.random_state,
            resampling=request.resampling,
            cv_folds=request.cv_folds,
            cv_model=request.cv_model,
            cv_repeats=request.cv_repeats,
            ordinal_orders=request.ordinal_orders
        )

        mlflow_run = None
        if request.track_mlflow:
            mlflow_run = _track_pipeline(results, request, session_data)
        
        # Store results in session (convert non-serializable objects)
        session_data["ml_prep_results"] = {
            "mode": results["mode"],
            "task_type": results["task_type"],
            "target_col": results["target_col"],
            "dropped_target_na": convert_numpy_types(results["dropped_target_na"]),
            "imbalance_info": convert_numpy_types(results["imbalance_info"]),
            "leakage_warnings": convert_numpy_types(results["leakage_warnings"]),
            "split_strategy": results["split_strategy"],
            "temporal_col": request.temporal_col,
            "test_size": results["test_size"],
            "random_state": results["random_state"],
            "numeric_scaler": results["numeric_scaler"],
            "categorical_encoder": results["categorical_encoder"],
            "resampling": results["resampling"],
            "resampling_info": convert_numpy_types(results["resampling_info"]),
            "cv_folds": results["cv_folds"],
            "cv_model": results["cv_model"],
            "cv_results": convert_numpy_types(results["cv_results"]),
            "cv_repeats": results["cv_repeats"],
            "ordinal_orders": results["ordinal_orders"],
            "track_mlflow": request.track_mlflow,
            "mlflow_experiment": request.mlflow_experiment,
            "mlflow_run": mlflow_run,
            # Don't store pipeline and label_encoder in session (non-serializable)
            # They will be reconstructed when needed for export
            "feature_names_in": results["feature_names_in"],
            "feature_names_out": results["feature_names_out"],
            "X_train_shape": results["X_train"].shape,
            "X_test_shape": results["X_test"].shape,
            "y_train": results["y_train"].tolist(),
            "y_test": results["y_test"].tolist(),
            "recommended_models": results["recommended_models"]
        }
        
        return {
            "message": "Supervised ML pipeline built successfully",
            "task_type": results["task_type"],
            "X_train_shape": results["X_train"].shape,
            "X_test_shape": results["X_test"].shape,
            "feature_names_out": results["feature_names_out"],
            "leakage_warnings": convert_numpy_types(results["leakage_warnings"]),
            "imbalance_info": convert_numpy_types(results["imbalance_info"]),
            "categorical_encoder": results["categorical_encoder"],
            "resampling_info": convert_numpy_types(results["resampling_info"]),
            "cv_results": convert_numpy_types(results["cv_results"]),
            "ordinal_orders": results["ordinal_orders"],
            "feature_names_in": results["feature_names_in"],
            "mlflow_run": mlflow_run,
            "recommended_models": results["recommended_models"]
        }
    
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"ML pipeline error: {str(e)}")


def _dataset_name(session_data) -> str:
    meta = session_data.get("metadata") or {}
    return str(meta.get("filename") or meta.get("file_name") or "")


def _track_pipeline(results, request: "SupervisedMLRequest", session_data) -> Dict[str, Any]:
    from core import mlflow_tracker
    if not mlflow_tracker.available():
        return {"error": "MLflow n'est pas installé (pip install mlflow)."}
    params = request.model_dump(exclude={"track_mlflow", "mlflow_experiment", "feature_cols"}) if hasattr(request, "model_dump") \
        else request.dict(exclude={"track_mlflow", "mlflow_experiment", "feature_cols"})
    params["n_features_in"] = len(results["feature_names_in"])
    params["features"] = results["feature_names_in"]
    try:
        return mlflow_tracker.log_pipeline(results, params, dataset=_dataset_name(session_data),
                                           experiment=request.mlflow_experiment)
    except Exception as exc:
        return {"error": f"Échec du suivi MLflow : {exc}"}


class FeatureSelectionRequest(BaseModel):
    target_col: str
    feature_cols: Optional[List[str]] = None
    methods: Optional[List[str]] = None  # mutual_info, f_test, random_forest
    test_size: float = 0.2
    split_strategy: str = "stratified"
    random_state: int = 42
    corr_threshold: float = Field(default=0.95, gt=0, le=1)


@router.post("/feature-selection")
async def feature_selection(request: FeatureSelectionRequest, session_id: str):
    """Rank the explanatory variables (computed on the training split only)."""
    from core.feature_selection import rank_features
    df = get_session_data(session_id)["df"]
    try:
        return convert_numpy_types(rank_features(
            df, request.target_col, request.feature_cols, request.methods, request.test_size,
            request.split_strategy, request.random_state, request.corr_threshold))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


class LLMSettings(BaseModel):
    provider: Optional[str] = None  # openai, groq, mistral, openrouter, ollama
    base_url: Optional[str] = None
    model: Optional[str] = None
    api_key: Optional[str] = None


class OrdinalRequest(BaseModel):
    columns: Optional[List[str]] = None
    target_col: Optional[str] = None
    use_llm: bool = True
    llm: Optional[LLMSettings] = None


@router.post("/ordinal-suggestions")
async def ordinal_suggestions(request: OrdinalRequest, session_id: str):
    """Decide (LLM or rules) whether each categorical column has a meaningful order and propose it."""
    from core.ordinal_advisor import suggest_orders
    df = get_session_data(session_id)["df"]
    llm = request.llm.model_dump() if request.llm and hasattr(request.llm, "model_dump") else (request.llm.dict() if request.llm else None)
    exclude = [request.target_col] if request.target_col else None
    return convert_numpy_types(suggest_orders(df, request.columns, request.use_llm, llm, exclude))


@router.get("/llm/status")
async def llm_status():
    from core.ordinal_advisor import LLM_PRESETS, llm_config
    cfg = llm_config()
    return {"configured": cfg["configured"], "provider": cfg["provider"], "model": cfg["model"],
            "base_url": cfg["base_url"], "presets": LLM_PRESETS}


@router.get("/mlflow/status")
async def mlflow_status():
    from core import mlflow_tracker
    ok = mlflow_tracker.available()
    version = None
    if ok:
        import mlflow
        version = mlflow.__version__
    return {"available": ok, "version": version, "tracking_uri": mlflow_tracker.tracking_uri(),
            "ui": mlflow_tracker.ui_status()}


@router.get("/mlflow/runs")
async def mlflow_runs(experiment: str = "AutoDataPrep", limit: int = 25):
    from core import mlflow_tracker
    if not mlflow_tracker.available():
        raise HTTPException(status_code=400, detail="MLflow n'est pas installé (pip install mlflow).")
    return {"experiment": experiment, "runs": mlflow_tracker.list_runs(experiment, limit)}


@router.post("/mlflow/ui")
async def mlflow_ui():
    from core import mlflow_tracker
    if not mlflow_tracker.available():
        raise HTTPException(status_code=400, detail="MLflow n'est pas installé (pip install mlflow).")
    return mlflow_tracker.start_ui()


@router.post("/unsupervised")
async def build_unsupervised_pipeline(request: UnsupervisedMLRequest, session_id: str):
    """
    Build and fit an unsupervised ML pipeline.
    """
    session_data = get_session_data(session_id)
    
    # Get df from session - it might be stored directly or in cleaner
    if "df" in session_data:
        df = session_data["df"]
    elif "cleaner" in session_data and hasattr(session_data["cleaner"], "df"):
        df = session_data["cleaner"].df
    else:
        raise HTTPException(status_code=400, detail="No dataset found in session. Please upload a dataset first.")
    
    try:
        preprocessor = MLPreprocessor(df)
        results = preprocessor.build_unsupervised_pipeline(
            feature_cols=request.feature_cols,
            numeric_scaler=request.numeric_scaler,
            categorical_encoder=request.categorical_encoder
        )
        
        # Store results in session (convert non-serializable objects)
        session_data["ml_prep_results"] = {
            "mode": results["mode"],
            "task_type": results["task_type"],
            "numeric_scaler": results["numeric_scaler"],
            "categorical_encoder": results["categorical_encoder"],
            # Don't store pipeline in session (non-serializable)
            # It will be reconstructed when needed for export
            "feature_names_in": results["feature_names_in"],
            "feature_names_out": results["feature_names_out"],
            "X_prepared_shape": results["X_prepared"].shape,
            "recommended_models": results["recommended_models"]
        }
        
        return {
            "message": "Unsupervised ML pipeline built successfully",
            "X_prepared_shape": results["X_prepared"].shape,
            "feature_names_out": results["feature_names_out"],
            "recommended_models": results["recommended_models"]
        }
    
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Unsupervised pipeline error: {str(e)}")


@router.get("/results")
async def get_ml_results(session_id: str):
    """
    Get ML preparation results.
    """
    session_data = get_session_data(session_id)
    results = session_data.get("ml_prep_results")
    
    if results is None:
        raise HTTPException(status_code=404, detail="No ML results found. Please build a pipeline first.")
    
    # Return serializable data only
    return {
        "mode": results.get("mode"),
        "task_type": results.get("task_type"),
        "target_col": results.get("target_col"),
        "imbalance_info": results.get("imbalance_info"),
        "leakage_warnings": results.get("leakage_warnings"),
        "split_strategy": results.get("split_strategy"),
        "test_size": results.get("test_size"),
        "numeric_scaler": results.get("numeric_scaler"),
        "categorical_encoder": results.get("categorical_encoder"),
        "resampling_info": results.get("resampling_info"),
        "cv_results": results.get("cv_results"),
        "feature_names_in": results.get("feature_names_in"),
        "feature_names_out": results.get("feature_names_out"),
        "X_train_shape": results.get("X_train_shape"),
        "X_test_shape": results.get("X_test_shape"),
        "X_prepared_shape": results.get("X_prepared_shape"),
        "recommended_models": results.get("recommended_models")
    }
