import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api.main import app
from core.feature_transformer import FeatureTransformer


@pytest.fixture
def client_session():
    client = TestClient(app)
    params = {"session_id": "test_transforms_preview"}
    df = pd.DataFrame({
        "start": pd.date_range("2024-01-01", periods=40).astype(str),
        "end": pd.date_range("2024-02-01", periods=40).astype(str),
        "a": np.linspace(1, 100, 40),
        "b": np.arange(40) % 4,
    })
    r = client.post("/api/dataset/upload", files={"file": ("t.csv", df.to_csv(index=False))}, data=params)
    assert r.status_code == 200
    return client, params


def test_math_transform_methods():
    df = pd.DataFrame({"x": [0.0, 1.0, 3.0, 8.0]})
    out, col = FeatureTransformer(df).math_transform("x", "minmax")
    assert col == "x_minmax"
    assert out[col].min() == 0 and out[col].max() == 1
    with pytest.raises(ValueError):
        FeatureTransformer(pd.DataFrame({"x": [-1.0, 2.0]})).math_transform("x", "log1p")


def test_preview_does_not_modify_session(client_session):
    client, params = client_session
    r = client.post("/api/transforms/preview", params=params, json={"kind": "interaction", "params": {"col_a": "a", "col_b": "b", "operation": "ratio"}})
    assert r.status_code == 200
    body = r.json()
    assert body["new_columns"] == ["ratio_a_b"]
    assert body["sample_columns"] == ["a", "b", "ratio_a_b"]
    assert body["profiles"][0]["kind"] == "numeric"
    cols = client.get("/api/dataset/metadata", params=params).json()["columns"]
    assert "ratio_a_b" not in cols


def test_date_diff_and_math_endpoints(client_session):
    client, params = client_session
    r = client.post("/api/transforms/date-diff", params=params, json={"start_col": "start", "end_col": "end", "unit": "days"})
    assert r.status_code == 200 and r.json()["new_column"] == "duration_start_end_days"
    r = client.post("/api/transforms/math", params=params, json={"column": "a", "method": "zscore"})
    assert r.status_code == 200
    cols = client.get("/api/dataset/metadata", params=params).json()["columns"]
    assert {"duration_start_end_days", "a_zscore"} <= set(cols)
    assert client.post("/api/transforms/preview", params=params, json={"kind": "math", "params": {"column": "a", "method": "nope"}}).status_code == 400
