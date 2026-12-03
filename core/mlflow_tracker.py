"""Optional MLflow tracking (local file store in ./mlruns by default)."""
import json
import os
import socket
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

DEFAULT_EXPERIMENT = "AutoDataPrep"
UI_PORT = int(os.getenv("MLFLOW_UI_PORT", "5000"))
_ui_process: Optional[subprocess.Popen] = None


def available() -> bool:
    try:
        import mlflow  # noqa: F401
        return True
    except ImportError:
        return False


def tracking_uri() -> str:
    uri = os.getenv("MLFLOW_TRACKING_URI")
    if uri:
        return uri
    return Path(os.getenv("AUTODATAPREP_MLRUNS", "mlruns")).resolve().as_uri()


def _mlflow():
    import mlflow
    mlflow.set_tracking_uri(tracking_uri())
    return mlflow


def _metric_name(name: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "_-./ " else "_" for ch in name)


def _log_json(mlflow, obj: Any, name: str) -> None:
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / name
        p.write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        mlflow.log_artifact(str(p))


def _clean_params(params: Dict[str, Any]) -> Dict[str, Any]:
    out = {}
    for k, v in params.items():
        if v is None:
            continue
        if isinstance(v, (list, dict)):
            v = json.dumps(v, ensure_ascii=False, default=str)
        out[k] = str(v)[:500]
    return out


def log_pipeline(results: Dict[str, Any], params: Dict[str, Any], dataset: Optional[str] = None,
                 experiment: str = DEFAULT_EXPERIMENT, log_model: bool = True) -> Dict[str, Any]:
    mlflow = _mlflow()
    mlflow.set_experiment(experiment or DEFAULT_EXPERIMENT)
    with mlflow.start_run(run_name=f"pipeline · {results.get('target_col')}") as run:
        mlflow.set_tags({"autodataprep.kind": "pipeline", "task_type": results.get("task_type"),
                         "dataset": dataset or "", "target": results.get("target_col")})
        mlflow.log_params(_clean_params(params))
        mlflow.log_metrics({
            "n_train": float(results["X_train"].shape[0]), "n_test": float(results["X_test"].shape[0]),
            "n_features_out": float(results["X_train"].shape[1]),
        })
        cv = results.get("cv_results") or {}
        for name, m in (cv.get("metrics") or {}).items():
            mlflow.log_metric(f"cv_{_metric_name(name)}_mean", float(m["mean"]))
            mlflow.log_metric(f"cv_{_metric_name(name)}_std", float(m["std"]))
            for step, v in enumerate(m.get("folds", [])):
                mlflow.log_metric(f"cv_{_metric_name(name)}", float(v), step=step)
        _log_json(mlflow, {"cv_results": cv, "feature_names_out": results.get("feature_names_out"),
                           "ordinal_orders": results.get("ordinal_orders"),
                           "leakage_warnings": results.get("leakage_warnings")}, "pipeline_summary.json")
        if log_model and results.get("pipeline") is not None:
            import mlflow.sklearn
            mlflow.sklearn.log_model(results["pipeline"], artifact_path="preprocessor")
        return {"run_id": run.info.run_id, "experiment_id": run.info.experiment_id, "experiment": experiment}


def log_leaderboard(board: Dict[str, Any], params: Dict[str, Any], best_model=None, dataset: Optional[str] = None,
                    experiment: str = DEFAULT_EXPERIMENT) -> Dict[str, Any]:
    mlflow = _mlflow()
    mlflow.set_experiment(experiment or DEFAULT_EXPERIMENT)
    with mlflow.start_run(run_name=f"leaderboard · {board.get('best_model')}") as parent:
        mlflow.set_tags({"autodataprep.kind": "leaderboard", "task_type": board.get("task_type"),
                         "dataset": dataset or "", "best_model": board.get("best_model")})
        mlflow.log_params(_clean_params(params))
        rows = [r for r in board.get("leaderboard", []) if not r.get("error")]
        for row in rows:
            with mlflow.start_run(run_name=row.get("model"), nested=True):
                mlflow.set_tags({"autodataprep.kind": "model", "model": row.get("model")})
                mlflow.log_metrics({_metric_name(k): float(v) for k, v in row["metrics"].items()})
                mlflow.log_metric("rank", float(row.get("rank", 0)))
                if row.get("fit_seconds") is not None:
                    mlflow.log_metric("fit_seconds", float(row["fit_seconds"]))
        best = next((r for r in rows if r.get("model") == board.get("best_model")), None)
        if best:
            mlflow.log_metrics({f"best_{_metric_name(k)}": float(v) for k, v in best["metrics"].items()})
        if board.get("lift_vs_baseline") is not None:
            mlflow.log_metric("lift_vs_baseline", float(board["lift_vs_baseline"]))
        _log_json(mlflow, board, "leaderboard.json")
        if best_model is not None:
            import mlflow.sklearn
            mlflow.sklearn.log_model(best_model, artifact_path="best_model")
        return {"run_id": parent.info.run_id, "experiment_id": parent.info.experiment_id, "experiment": experiment}


def list_runs(experiment: str = DEFAULT_EXPERIMENT, max_results: int = 25) -> List[Dict[str, Any]]:
    mlflow = _mlflow()
    exp = mlflow.get_experiment_by_name(experiment or DEFAULT_EXPERIMENT)
    if exp is None:
        return []
    runs = mlflow.search_runs([exp.experiment_id], max_results=max_results, order_by=["attributes.start_time DESC"],
                              output_format="list")
    out = []
    for r in runs:
        tags = r.data.tags
        if tags.get("autodataprep.kind") == "model":
            continue
        out.append({
            "run_id": r.info.run_id,
            "name": tags.get("mlflow.runName"),
            "kind": tags.get("autodataprep.kind"),
            "status": r.info.status,
            "start_time": r.info.start_time,
            "dataset": tags.get("dataset"),
            "params": dict(r.data.params),
            "metrics": {k: round(v, 6) for k, v in r.data.metrics.items()},
        })
    return out


def _port_open(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", port)) == 0


def ui_status() -> Dict[str, Any]:
    return {"running": _port_open(UI_PORT), "url": f"http://127.0.0.1:{UI_PORT}"}


def start_ui() -> Dict[str, Any]:
    global _ui_process
    if not _port_open(UI_PORT):
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        _ui_process = subprocess.Popen(
            [sys.executable, "-m", "mlflow", "ui", "--backend-store-uri", tracking_uri(),
             "--host", "127.0.0.1", "--port", str(UI_PORT)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags)
    return {**ui_status(), "starting": not _port_open(UI_PORT)}
