"""
Module: core/smart.py
Description: "Smart" helpers for the web app: a 0-100 data quality score, a one-click Auto-Prep plan
             built from the audit recommendations, and a quick baseline model leaderboard.
"""

import time
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

QUALITY_WEIGHTS = {"completeness": 0.30, "uniqueness": 0.15, "validity": 0.20, "consistency": 0.15, "usefulness": 0.20}


def _grade(score: float) -> str:
    return "A" if score >= 90 else "B" if score >= 80 else "C" if score >= 65 else "D" if score >= 50 else "E"


def quality_score(df: pd.DataFrame, analysis: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Weighted score over five dimensions, each in [0, 100]."""
    n_rows, n_cols = df.shape
    cells = max(n_rows * n_cols, 1)
    penalties: List[Dict[str, Any]] = []

    missing = int(df.isna().sum().sum())
    completeness = 100 - missing / cells * 100
    if missing:
        penalties.append({"dimension": "completeness", "label": f"{missing} cellule(s) manquante(s)", "impact": round((100 - completeness) * QUALITY_WEIGHTS["completeness"], 1)})

    dups = int(df.duplicated().sum()) if n_rows else 0
    uniqueness = 100 - (dups / n_rows * 100 if n_rows else 0)
    if dups:
        penalties.append({"dimension": "uniqueness", "label": f"{dups} ligne(s) dupliquée(s)", "impact": round((100 - uniqueness) * QUALITY_WEIGHTS["uniqueness"], 1)})

    num = df.select_dtypes(include="number")
    outlier_cells, num_cells = 0, 0
    for col in num.columns:
        x = num[col].dropna()
        if len(x) < 4:
            continue
        q1, q3 = x.quantile(0.25), x.quantile(0.75)
        iqr = q3 - q1
        if iqr == 0:
            continue
        n_out = int(((x < q1 - 3 * iqr) | (x > q3 + 3 * iqr)).sum())
        outlier_cells += n_out
        num_cells += len(x)
        if n_out:
            penalties.append({"dimension": "validity", "label": f"{n_out} valeur(s) extrême(s) dans « {col} »", "impact": None})
    validity = 100 - (min(outlier_cells / num_cells * 100 * 5, 100) if num_cells else 0)

    text_cols = df.select_dtypes(include=["object", "string"]).columns
    inconsistent_cols = 0
    for col in text_cols:
        s = df[col].dropna().astype(str)
        if s.empty:
            continue
        stripped = s.str.strip()
        has_ws = bool((s != stripped).any())
        has_case = stripped.nunique() > stripped.str.lower().nunique()
        if has_ws or has_case:
            inconsistent_cols += 1
            what = " et ".join(w for w, flag in (("espaces superflus", has_ws), ("casse incohérente", has_case)) if flag)
            penalties.append({"dimension": "consistency", "label": f"« {col} » : {what}", "impact": None})
    consistency = 100 - (inconsistent_cols / len(text_cols) * 100 if len(text_cols) else 0)

    useless = 0
    for col in df.columns:
        s = df[col]
        nun = s.nunique(dropna=True)
        reason = None
        if nun <= 1:
            reason = "constante"
        elif s.isna().mean() > 0.7:
            reason = "plus de 70 % de valeurs manquantes"
        elif s.dtype == object and n_rows > 20 and nun == n_rows:
            reason = "identifiant unique (aucun pouvoir prédictif)"
        if reason:
            useless += 1
            penalties.append({"dimension": "usefulness", "label": f"« {col} » : {reason}", "impact": None})
    usefulness = 100 - (useless / n_cols * 100 if n_cols else 0)

    dims = {"completeness": completeness, "uniqueness": uniqueness, "validity": validity, "consistency": consistency, "usefulness": usefulness}
    dims = {k: round(max(0.0, min(100.0, v)), 1) for k, v in dims.items()}
    score = round(sum(dims[k] * w for k, w in QUALITY_WEIGHTS.items()), 1)
    for p in penalties:
        if p["impact"] is None:
            p["impact"] = round((100 - dims[p["dimension"]]) * QUALITY_WEIGHTS[p["dimension"]], 1)
    penalties.sort(key=lambda p: -p["impact"])
    return {"score": score, "grade": _grade(score), "dimensions": dims, "weights": QUALITY_WEIGHTS, "penalties": penalties[:10]}


def _fill_value(strategy: str, value: Any) -> Any:
    """The audit counts placeholders such as "" or "Inconnu" as missing, so fill with a label it accepts."""
    from core.data_analyzer import COMMON_MISSING_STRINGS
    if strategy != "constant":
        return value
    if value is None or str(value).strip().lower() in COMMON_MISSING_STRINGS:
        return "Non renseigné"
    return value


def build_autoprep_plan(analysis: Dict[str, Any], protected: Optional[List[str]] = None,
                        include_outliers: bool = True, include_drop_columns: bool = True) -> List[Dict[str, Any]]:
    """Ordered list of executable steps derived from the audit recommendations."""
    protected = set(protected or [])
    profiles = analysis.get("profiles", {})
    steps: List[Dict[str, Any]] = []
    if (analysis.get("summary") or {}).get("total_duplicates", 0) > 0:
        steps.append({"id": "dedup", "op": "drop_duplicates", "column": None, "label": "Supprimer les lignes dupliquées",
                      "reason": f"{analysis['summary']['total_duplicates']} doublon(s) détecté(s)."})
    drops = []
    for col, prof in profiles.items():
        for rec in prof.get("recommendations", []):
            strat = rec.get("strategy")
            base = {"column": col, "reason": rec.get("justification", "")}
            if strat == "drop_column":
                if include_drop_columns and col not in protected:
                    drops.append({**base, "id": f"drop:{col}", "op": "drop_column", "label": f"Supprimer la colonne « {col} »"})
                break
            if col in protected:
                continue
            if strat in ("mean", "median", "mode", "constant"):
                steps.append({**base, "id": f"impute:{col}", "op": "impute", "strategy": strat, "fill_value": _fill_value(strat, rec.get("fill_value")),
                              "label": f"{rec.get('action')} — « {col} »"})
            elif strat == "clip_iqr" and include_outliers:
                steps.append({**base, "id": f"clip:{col}", "op": "clip_outliers", "label": f"Écrêter les valeurs aberrantes (IQR) — « {col} »"})
            elif strat == "strip_whitespace":
                steps.append({**base, "id": f"strip:{col}", "op": "text", "casing": None, "label": f"Supprimer les espaces superflus — « {col} »"})
            elif strat == "normalize_case":
                steps.append({**base, "id": f"case:{col}", "op": "text", "casing": "lower", "label": f"Harmoniser la casse (minuscules) — « {col} »"})
            elif strat == "group_rare":
                steps.append({**base, "id": f"rare:{col}", "op": "group_rare", "label": f"Regrouper les modalités rares — « {col} »"})
    # Drop useless columns first, then text normalisation before imputation (so mode/rare grouping see clean values).
    order = {"drop_duplicates": 0, "drop_column": 1, "text": 2, "group_rare": 3, "clip_outliers": 4, "impute": 5}
    return sorted(drops + steps, key=lambda s: order[s["op"]])


def apply_autoprep_step(cleaner, step: Dict[str, Any]) -> None:
    op, col = step["op"], step.get("column")
    if op == "drop_duplicates":
        cleaner.remove_duplicates()
    elif op == "drop_column":
        cleaner.drop_columns([col])
    elif op == "impute":
        if col in cleaner.df.columns and cleaner.df[col].isna().any():
            cleaner.impute_missing(column=col, strategy=step["strategy"], fill_value=step.get("fill_value"))
    elif op == "clip_outliers":
        cleaner.handle_outliers(column=col, method="iqr", action="clip", threshold=1.5)
    elif op == "text":
        cleaner.clean_text_column(column=col, strip=True, casing=step.get("casing"), empty_to_nan=True)
    elif op == "group_rare":
        cleaner.harmonize_rare_categories(column=col, threshold_pct=1.0)


def model_leaderboard(results: Dict[str, Any], random_state: int = 42, max_train_rows: int = 20000,
                      return_model: bool = False) -> Dict[str, Any]:
    """Fit quick baseline models on the prepared train split and score them on the untouched test split."""
    from sklearn import metrics as skm
    from sklearn.dummy import DummyClassifier, DummyRegressor
    from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor, GradientBoostingClassifier, GradientBoostingRegressor
    from sklearn.linear_model import LogisticRegression, Ridge
    from sklearn.neighbors import KNeighborsClassifier, KNeighborsRegressor
    from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor
    from sklearn.inspection import permutation_importance

    X_train = results["X_train"].astype(float)
    X_test = results["X_test"].astype(float)
    y_train, y_test = np.asarray(results["y_train"]), np.asarray(results["y_test"])
    if len(X_train) > max_train_rows:
        idx = np.random.default_rng(random_state).choice(len(X_train), max_train_rows, replace=False)
        X_train, y_train = X_train.iloc[idx], y_train[idx]

    task = str(results.get("task_type", ""))
    is_clf = "Classification" in task or "classification" in task
    binary = is_clf and len(np.unique(np.concatenate([y_train, y_test]))) == 2
    rs = random_state
    if is_clf:
        models = {
            "Baseline (classe majoritaire)": DummyClassifier(strategy="most_frequent"),
            "Régression Logistique": LogisticRegression(max_iter=2000),
            "Arbre de Décision": DecisionTreeClassifier(max_depth=8, random_state=rs),
            "Random Forest": RandomForestClassifier(n_estimators=200, n_jobs=2, random_state=rs),
            "Gradient Boosting": GradientBoostingClassifier(n_estimators=150, max_depth=3, random_state=rs),
            "KNN": KNeighborsClassifier(n_neighbors=7),
        }
        primary = "f1_macro"
    else:
        models = {
            "Baseline (moyenne)": DummyRegressor(),
            "Ridge": Ridge(),
            "Arbre de Décision": DecisionTreeRegressor(max_depth=8, random_state=rs),
            "Random Forest": RandomForestRegressor(n_estimators=200, n_jobs=2, random_state=rs),
            "Gradient Boosting": GradientBoostingRegressor(n_estimators=150, max_depth=3, random_state=rs),
            "KNN": KNeighborsRegressor(n_neighbors=7),
        }
        primary = "r2"

    rows, fitted = [], {}
    for name, model in models.items():
        t0 = time.perf_counter()
        try:
            model.fit(X_train, y_train)
            fit_s = time.perf_counter() - t0
            pred = model.predict(X_test)
            if is_clf:
                m = {"accuracy": skm.accuracy_score(y_test, pred), "balanced_accuracy": skm.balanced_accuracy_score(y_test, pred),
                     "f1_macro": skm.f1_score(y_test, pred, average="macro", zero_division=0)}
                if binary and hasattr(model, "predict_proba"):
                    try:
                        m["roc_auc"] = skm.roc_auc_score(y_test, model.predict_proba(X_test)[:, 1])
                    except ValueError:
                        pass
            else:
                m = {"r2": skm.r2_score(y_test, pred), "rmse": float(np.sqrt(skm.mean_squared_error(y_test, pred))),
                     "mae": skm.mean_absolute_error(y_test, pred)}
            rows.append({"model": name, "metrics": {k: round(float(v), 4) for k, v in m.items()}, "fit_seconds": round(fit_s, 3),
                         "baseline": name.startswith("Baseline")})
            fitted[name] = model
        except Exception as exc:
            rows.append({"model": name, "error": str(exc), "metrics": {}, "fit_seconds": None, "baseline": name.startswith("Baseline")})

    ranked = sorted([r for r in rows if not r.get("error")], key=lambda r: -r["metrics"].get(primary, -1e9))
    ranked += [r for r in rows if r.get("error")]
    for i, r in enumerate(ranked):
        r["rank"] = i + 1

    best = next((r for r in ranked if not r.get("error") and not r["baseline"]), None)
    importance = []
    if best:
        model = fitted[best["model"]]
        sample = min(len(X_test), 2000)
        Xs, ys = X_test.iloc[:sample], y_test[:sample]
        try:
            pi = permutation_importance(model, Xs, ys, n_repeats=5, random_state=rs, n_jobs=1,
                                        scoring="f1_macro" if is_clf else "r2")
            order = [i for i in np.argsort(-pi.importances_mean) if pi.importances_mean[i] > 0][:15] or list(np.argsort(-pi.importances_mean)[:5])
            importance = [{"feature": str(X_test.columns[i]), "importance": round(float(pi.importances_mean[i]), 4),
                           "std": round(float(pi.importances_std[i]), 4)} for i in order]
        except Exception:
            importance = []

    baseline = next((r for r in ranked if r["baseline"] and not r.get("error")), None)
    out = {
        "task_type": task,
        "primary_metric": primary,
        "n_train": int(len(X_train)),
        "n_test": int(len(X_test)),
        "leaderboard": ranked,
        "best_model": best["model"] if best else None,
        "lift_vs_baseline": round(best["metrics"][primary] - baseline["metrics"][primary], 4) if best and baseline else None,
        "feature_importance": importance,
        "importance_method": "Importance par permutation sur le jeu de test",
    }
    if return_model:
        out["best_estimator"] = fitted.get(best["model"]) if best else None
    return out
