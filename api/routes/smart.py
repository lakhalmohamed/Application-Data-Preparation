"""
Module: api/routes/smart.py
Description: Quality score, one-click Auto-Prep and quick model leaderboard endpoints.
"""

from typing import List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from api.routes.cleaning import get_cleaner, sync_session_after_cleaning
from api.routes.ml import convert_numpy_types
from api.session import session_store
from core.smart import apply_autoprep_step, build_autoprep_plan, model_leaderboard, quality_score

router = APIRouter()


class AutoPrepRequest(BaseModel):
    include_outliers: bool = True
    include_drop_columns: bool = True
    step_ids: Optional[List[str]] = None  # None = every step of the plan


def get_session_data(session_id: str):
    if session_id not in session_store:
        raise HTTPException(status_code=404, detail="Session not found. Please upload a dataset first.")
    return session_store[session_id]


def _analysis(session_data: dict) -> dict:
    from core.data_analyzer import DataAnalyzer
    results = DataAnalyzer().analyze_dataset(session_data["df"])
    session_data["analysis_results"] = results
    return results


def _protected(session_data: dict) -> List[str]:
    cols = [session_data.get("target_column"), session_data.get("target_col"), (session_data.get("ml_prep_results") or {}).get("target_col")]
    return [c for c in cols if c]


@router.get("/quality")
async def get_quality(session_id: str):
    session_data = get_session_data(session_id)
    return convert_numpy_types(quality_score(session_data["df"]))


@router.post("/autoprep/plan")
async def autoprep_plan(request: AutoPrepRequest, session_id: str):
    session_data = get_session_data(session_id)
    analysis = session_data.get("analysis_results") or _analysis(session_data)
    plan = build_autoprep_plan(analysis, _protected(session_data), request.include_outliers, request.include_drop_columns)
    return {"steps": convert_numpy_types(plan), "protected_columns": _protected(session_data),
            "quality": convert_numpy_types(quality_score(session_data["df"]))}


@router.post("/autoprep/apply")
async def autoprep_apply(request: AutoPrepRequest, session_id: str):
    session_data = get_session_data(session_id)
    before = quality_score(session_data["df"])
    rows_before, cols_before = session_data["df"].shape
    analysis = _analysis(session_data)
    plan = build_autoprep_plan(analysis, _protected(session_data), request.include_outliers, request.include_drop_columns)
    if request.step_ids is not None:
        plan = [s for s in plan if s["id"] in set(request.step_ids)]

    cleaner = get_cleaner(session_data)
    applied, skipped = [], []
    for step in plan:
        try:
            apply_autoprep_step(cleaner, step)
            applied.append(step)
        except Exception as exc:
            skipped.append({**step, "error": str(exc)})
    sync_session_after_cleaning(session_data, cleaner)
    session_data["ml_prep_results"] = None  # the data changed: the pipeline must be rebuilt
    new_analysis = _analysis(session_data)
    after = quality_score(session_data["df"])
    rows_after, cols_after = session_data["df"].shape
    return convert_numpy_types({
        "applied": applied,
        "skipped": skipped,
        "quality_before": before,
        "quality_after": after,
        "shape_before": [rows_before, cols_before],
        "shape_after": [rows_after, cols_after],
        "analysis_results": new_analysis,
    })


@router.post("/leaderboard")
async def leaderboard(session_id: str):
    session_data = get_session_data(session_id)
    ml_results = session_data.get("ml_prep_results")
    if not ml_results or ml_results.get("mode") != "supervised":
        raise HTTPException(status_code=400, detail="Construisez d'abord une pipeline supervisée (page Configuration ML).")
    from api.routes.export import rebuild_ml_results
    try:
        full = rebuild_ml_results(session_data["df"], ml_results)
        board = model_leaderboard(full, random_state=ml_results.get("random_state", 42), return_model=True)
        best_estimator = board.pop("best_estimator", None)
        if ml_results.get("track_mlflow"):
            board["mlflow_run"] = _track_leaderboard(board, ml_results, best_estimator, session_data)
        session_data["leaderboard"] = board
        return convert_numpy_types(board)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Leaderboard error: {exc}")


def _track_leaderboard(board, ml_results, best_estimator, session_data):
    from core import mlflow_tracker
    if not mlflow_tracker.available():
        return {"error": "MLflow n'est pas installé (pip install mlflow)."}
    params = {k: ml_results.get(k) for k in ("target_col", "task_type", "split_strategy", "test_size", "numeric_scaler",
                                             "categorical_encoder", "resampling", "random_state", "ordinal_orders")}
    params["n_features_in"] = len(ml_results.get("feature_names_in") or [])
    params["primary_metric"] = board.get("primary_metric")
    meta = session_data.get("metadata") or {}
    try:
        return mlflow_tracker.log_leaderboard(board, params, best_model=best_estimator,
                                              dataset=str(meta.get("filename") or meta.get("file_name") or ""),
                                              experiment=ml_results.get("mlflow_experiment") or "AutoDataPrep")
    except Exception as exc:
        return {"error": f"Échec du suivi MLflow : {exc}"}
