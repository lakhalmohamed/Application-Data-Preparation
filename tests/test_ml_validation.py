"""
Tests for categorical encoders, SMOTE oversampling and cross-validation in MLPreprocessor,
and their exposure through the web API.
"""

import joblib
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from core.ml_preprocessor import MLPreprocessor, MLTaskType


@pytest.fixture
def imbalanced_df():
    rng = np.random.default_rng(7)
    n = 400
    y = np.where(rng.random(n) < 0.15, "fraud", "ok")
    return pd.DataFrame({
        "amount": rng.normal(100, 20, n) + (y == "fraud") * 40,
        "age": rng.integers(18, 80, n).astype(float),
        "channel": rng.choice(["web", "shop", "phone"], n),
        "target": y,
    })


@pytest.mark.parametrize("encoder", ["onehot", "ordinal", "target", "frequency"])
def test_encoders_produce_numeric_features(imbalanced_df, encoder):
    res = MLPreprocessor(imbalanced_df).build_supervised_pipeline(
        target_col="target", categorical_encoder=encoder
    )
    assert all(pd.api.types.is_numeric_dtype(t) for t in res["X_train"].dtypes)
    assert not res["X_train"].isna().any().any()
    unseen = pd.DataFrame({"amount": [90.0], "age": [30.0], "channel": ["never_seen"]})
    assert res["pipeline"].transform(unseen).shape[1] == res["X_train"].shape[1]


def test_target_encoder_requires_supervised(imbalanced_df):
    with pytest.raises(ValueError):
        MLPreprocessor(imbalanced_df).build_unsupervised_pipeline(categorical_encoder="target")


def test_smote_balances_train_only(imbalanced_df):
    base = MLPreprocessor(imbalanced_df).build_supervised_pipeline(target_col="target", test_size=0.25)
    res = MLPreprocessor(imbalanced_df).build_supervised_pipeline(
        target_col="target", test_size=0.25, resampling="smote"
    )
    info = res["resampling_info"]
    assert info["applied"]
    counts = res["y_train"].value_counts()
    assert counts.nunique() == 1
    assert len(res["X_train"]) == len(res["y_train"]) == sum(info["class_counts_after"].values())
    assert info["n_synthetic_samples"] == len(res["y_train"]) - len(base["y_train"])
    # Test split must be identical with or without SMOTE
    pd.testing.assert_frame_equal(res["X_test"], base["X_test"])
    assert list(res["y_test"]) == list(base["y_test"])


def test_smote_skipped_for_regression(imbalanced_df):
    df = imbalanced_df.drop(columns="target")
    res = MLPreprocessor(df).build_supervised_pipeline(
        target_col="amount", split_strategy="random", resampling="smote"
    )
    assert res["task_type"] == MLTaskType.REGRESSION
    assert res["resampling_info"]["applied"] is False


def test_smote_requires_encoding(imbalanced_df):
    with pytest.raises(ValueError):
        MLPreprocessor(imbalanced_df).build_supervised_pipeline(
            target_col="target", categorical_encoder="none", resampling="smote"
        )


def test_cross_validation_classification_with_smote(imbalanced_df):
    res = MLPreprocessor(imbalanced_df).build_supervised_pipeline(
        target_col="target", resampling="smote", cv_folds=5
    )
    cv = res["cv_results"]
    assert "error" not in cv
    assert cv["splitter"] == "StratifiedKFold"
    assert cv["smote_in_folds"] is True
    assert set(cv["metrics"]) == {"accuracy", "balanced_accuracy", "f1_macro", "roc_auc"}
    assert all(len(m["folds"]) == 5 for m in cv["metrics"].values())
    assert cv["metrics"]["roc_auc"]["mean"] > 0.7


def test_cross_validation_regression(imbalanced_df):
    df = imbalanced_df.drop(columns="target")
    res = MLPreprocessor(df).build_supervised_pipeline(
        target_col="amount", split_strategy="random", cv_folds=3, cv_model="random_forest"
    )
    cv = res["cv_results"]
    assert cv["splitter"] == "KFold"
    assert set(cv["metrics"]) == {"r2", "rmse", "mae"}
    assert cv["metrics"]["rmse"]["mean"] > 0


def test_cross_validation_disabled_by_default(imbalanced_df):
    res = MLPreprocessor(imbalanced_df).build_supervised_pipeline(target_col="target")
    assert res["cv_results"] is None


def test_api_supervised_with_smote_and_cv(imbalanced_df):
    from api.main import app
    from api.session import session_store

    session_store["test-smote-cv"] = {"df": imbalanced_df}
    client = TestClient(app)
    resp = client.post(
        "/api/ml/supervised",
        params={"session_id": "test-smote-cv"},
        json={"target_col": "target", "categorical_encoder": "target", "resampling": "smote", "cv_folds": 3},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["resampling_info"]["applied"] is True
    assert body["cv_results"]["n_folds"] == 3
    assert "roc_auc" in body["cv_results"]["metrics"]

    resp = client.get("/api/ml/results", params={"session_id": "test-smote-cv"})
    assert resp.json()["cv_results"]["metrics"]["accuracy"]["mean"] > 0
    session_store.pop("test-smote-cv", None)


def test_api_reports_include_smote_and_cv(imbalanced_df, tmp_path, monkeypatch):
    import io
    from api.main import app

    monkeypatch.chdir(tmp_path)
    (tmp_path / "temp_uploads").mkdir()
    client = TestClient(app)
    sid = "test-report-smote-cv"
    csv = io.BytesIO(imbalanced_df.to_csv(index=False).encode())
    assert client.post("/api/dataset/upload", files={"file": ("d.csv", csv, "text/csv")},
                       data={"session_id": sid}).status_code == 200
    assert client.post("/api/ml/supervised", params={"session_id": sid},
                       json={"target_col": "target", "resampling": "smote", "cv_folds": 3}).status_code == 200
    resp = client.post("/api/export/pipeline", params={"session_id": sid}, json={})
    assert resp.status_code == 200
    bundle = joblib.load(io.BytesIO(resp.content))
    assert bundle["cv_results"]["n_folds"] == 3
    assert bundle["resampling_info"]["applied"] is True
    for fmt in ["html", "markdown"]:
        resp = client.post("/api/export/report", params={"session_id": sid}, json={"format_type": fmt})
        assert resp.status_code == 200, resp.text
        assert "SMOTE" in resp.text and "Validation croisée" in resp.text
