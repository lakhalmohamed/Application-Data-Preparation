"""Supervised feature ranking computed on the training split only (no leakage from the test split)."""
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.feature_selection import f_classif, f_regression, mutual_info_classif, mutual_info_regression
from sklearn.model_selection import train_test_split

from core.ml_preprocessor import MLPreprocessor, MLTaskType

SELECTION_METHODS = ["mutual_info", "f_test", "random_forest"]
METHOD_LABELS = {
    "mutual_info": "Information mutuelle",
    "f_test": "ANOVA / F-test",
    "random_forest": "Importance Random Forest",
}


def _encode(X: pd.DataFrame) -> pd.DataFrame:
    """Numeric matrix with one column per original feature (categories -> integer codes, NA -> median/-1)."""
    out = pd.DataFrame(index=X.index)
    for c in X.columns:
        s = X[c]
        if pd.api.types.is_bool_dtype(s):
            out[c] = s.astype(float)
        elif pd.api.types.is_numeric_dtype(s):
            out[c] = s.astype(float).fillna(s.median() if s.notna().any() else 0.0)
        elif pd.api.types.is_datetime64_any_dtype(s):
            v = s.map(lambda d: d.toordinal() if pd.notna(d) else np.nan).astype(float)
            out[c] = v.fillna(v.median() if v.notna().any() else 0.0)
        else:
            out[c] = pd.Series(pd.factorize(s.astype("string"))[0], index=X.index).astype(float)
    return out


def _normalize(values: np.ndarray) -> np.ndarray:
    v = np.nan_to_num(np.asarray(values, dtype=float), nan=0.0, posinf=0.0, neginf=0.0)
    v = np.clip(v, 0, None)
    return v / v.max() if v.max() > 0 else v


def rank_features(
    df: pd.DataFrame,
    target_col: str,
    feature_cols: Optional[List[str]] = None,
    methods: Optional[List[str]] = None,
    test_size: float = 0.2,
    split_strategy: str = "stratified",
    random_state: int = 42,
    corr_threshold: float = 0.95,
    max_rows: int = 20000,
) -> Dict[str, Any]:
    if target_col not in df.columns:
        raise ValueError(f"Colonne cible introuvable : {target_col}")
    methods = [m for m in (methods or SELECTION_METHODS) if m in SELECTION_METHODS] or SELECTION_METHODS
    data = df[df[target_col].notna()]
    features = [c for c in (feature_cols or df.columns) if c != target_col and c in df.columns]
    if not features:
        raise ValueError("Aucune variable explicative à classer.")

    task_type, _ = MLPreprocessor.infer_task_type(data[target_col])
    is_clf = task_type != MLTaskType.REGRESSION
    y = data[target_col]
    if is_clf:
        y = pd.Series(pd.factorize(y.astype(str))[0], index=y.index)
    else:
        y = y.astype(float)

    X = data[features]
    if 0 < test_size < 1 and len(data) >= 10:
        stratify = y if (is_clf and split_strategy == "stratified" and y.value_counts().min() >= 2) else None
        shuffle = split_strategy != "chronological"
        X, _, y, _ = train_test_split(X, y, test_size=test_size, random_state=random_state,
                                      stratify=stratify if shuffle else None, shuffle=shuffle)
    if len(X) > max_rows:
        X = X.sample(max_rows, random_state=random_state)
        y = y.loc[X.index]

    Xn = _encode(X)
    discrete = np.array([not pd.api.types.is_numeric_dtype(X[c]) or pd.api.types.is_bool_dtype(X[c]) for c in features])
    scores: Dict[str, np.ndarray] = {}
    if "mutual_info" in methods:
        fn = mutual_info_classif if is_clf else mutual_info_regression
        scores["mutual_info"] = fn(Xn.values, y.values, discrete_features=discrete, random_state=random_state)
    if "f_test" in methods:
        with np.errstate(divide="ignore", invalid="ignore"):
            f, p = (f_classif if is_clf else f_regression)(Xn.values, y.values)
        scores["f_test"] = np.nan_to_num(f, nan=0.0, posinf=0.0)
        p_values = np.nan_to_num(p, nan=1.0)
    if "random_forest" in methods:
        rf = (RandomForestClassifier if is_clf else RandomForestRegressor)(
            n_estimators=150, max_depth=12, n_jobs=-1, random_state=random_state)
        rf.fit(Xn.values, y.values)
        scores["random_forest"] = rf.feature_importances_

    normalized = {m: _normalize(v) for m, v in scores.items()}
    combined = np.mean(np.vstack(list(normalized.values())), axis=0)

    variances = X.nunique(dropna=False)
    missing = X.isna().mean()
    corr = Xn.corr().abs().fillna(0.0)
    order = np.argsort(-combined)
    rank_of = {features[i]: r + 1 for r, i in enumerate(order)}

    rows = []
    for i, c in enumerate(features):
        flags = []
        if variances[c] <= 1:
            flags.append("constante")
        elif X[c].value_counts(normalize=True, dropna=False).iloc[0] > 0.98:
            flags.append("quasi-constante")
        if missing[c] > 0.5:
            flags.append("plus de 50 % manquants")
        partners = [o for o in features if o != c and corr.loc[c, o] >= corr_threshold]
        redundant_with = [o for o in partners if rank_of[o] < rank_of[c]]
        if redundant_with:
            flags.append(f"redondante avec {redundant_with[0]}")
        row = {
            "feature": c,
            "dtype": str(X[c].dtype),
            "score": round(float(combined[i]), 4),
            "rank": rank_of[c],
            "scores": {m: round(float(scores[m][i]), 6) for m in scores},
            "normalized": {m: round(float(normalized[m][i]), 4) for m in normalized},
            "missing_pct": round(float(missing[c]) * 100, 2),
            "flags": flags,
        }
        if "f_test" in scores:
            row["p_value"] = float(p_values[i])
        rows.append(row)
    rows.sort(key=lambda r: r["rank"])

    # Recommended set: keep features covering 95 % of the cumulative combined score, minus flagged ones
    clean = [r for r in rows if not any(f.startswith(("constante", "redondante")) for f in r["flags"]) and r["score"] > 0]
    total = sum(r["score"] for r in clean) or 1.0
    recommended, acc = [], 0.0
    for r in clean:
        recommended.append(r["feature"])
        acc += r["score"]
        if acc / total >= 0.95:
            break
    for r in rows:
        r["recommended"] = r["feature"] in recommended

    return {
        "task_type": task_type,
        "target_col": target_col,
        "methods": list(scores),
        "method_labels": {m: METHOD_LABELS[m] for m in scores},
        "n_rows_used": int(len(X)),
        "computed_on": "train" if 0 < test_size < 1 and len(data) >= 10 else "full",
        "features": rows,
        "recommended": recommended,
    }
