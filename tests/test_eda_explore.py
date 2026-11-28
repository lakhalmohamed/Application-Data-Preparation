import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api.main import app

SID = "test_eda_session"


@pytest.fixture()
def client():
    rng = np.random.default_rng(0)
    n = 120
    df = pd.DataFrame({
        "date": pd.date_range("2024-01-01", periods=n, freq="D").strftime("%Y-%m-%d"),
        "amount": rng.lognormal(4, 1, n),
        "age": rng.integers(18, 80, n).astype(float),
        "channel": rng.choice(["web", "store", "app"], n),
        "target": rng.choice(["yes", "no"], n),
    })
    df.loc[:9, "age"] = np.nan
    return TestClient(app), df


def _upload(client_df):
    c, df = client_df
    csv = df.to_csv(index=False).encode()
    r = c.post("/api/dataset/upload", files={"file": ("eda.csv", csv, "text/csv")}, data={"session_id": SID})
    assert r.status_code == 200, r.text
    return c


def test_overview_and_explore(client):
    c = _upload(client)
    ov = c.get("/api/analysis/overview", params={"session_id": SID}).json()
    assert ov["rows"] == 120 and ov["kinds"]["date"] == "datetime" and ov["kinds"]["amount"] == "numeric"
    assert any(m["column"] == "age" for m in ov["missing"])
    for col, kind in [("amount", "numeric"), ("date", "datetime"), ("channel", "categorical")]:
        r = c.get(f"/api/analysis/explore/{col}", params={"session_id": SID})
        assert r.status_code == 200 and r.json()["kind"] == kind
    assert c.get("/api/analysis/explore/nope", params={"session_id": SID}).status_code == 404


@pytest.mark.parametrize("method", ["pearson", "spearman", "kendall"])
def test_correlation_methods(client, method):
    c = _upload(client)
    r = c.get("/api/analysis/correlation-matrix", params={"session_id": SID, "method": method})
    assert r.status_code == 200 and set(r.json()["x"]) == {"amount", "age"}


def test_bivariate_modes(client):
    c = _upload(client)
    modes = {}
    for x, y in [("amount", "age"), ("amount", "channel"), ("channel", "target"), ("date", "amount"), ("date", "channel")]:
        r = c.post("/api/analysis/bivariate", params={"session_id": SID}, json={"x": x, "y": y})
        assert r.status_code == 200, r.text
        modes[(x, y)] = r.json()["mode"]
    assert modes == {("amount", "age"): "scatter", ("amount", "channel"): "box", ("channel", "target"): "heatmap",
                     ("date", "amount"): "line", ("date", "channel"): "heatmap"}
    assert c.post("/api/analysis/bivariate", params={"session_id": SID}, json={"x": "age", "y": "age"}).status_code == 400
