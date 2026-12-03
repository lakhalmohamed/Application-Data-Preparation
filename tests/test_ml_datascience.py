"""Feature selection, ordinal advisor (rules + LLM fallback), extended CV and MLflow tracking."""
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api.main import app
from core import ordinal_advisor
from core.feature_selection import rank_features
from core.ml_preprocessor import MLPreprocessor, OrderedCategoryEncoder

SID = "ml-ds-test"


def _df(n=300, seed=0):
    rng = np.random.default_rng(seed)
    lvl = rng.choice(["faible", "moyen", "élevé"], n)
    x = rng.normal(size=n)
    score = x + pd.Series(lvl).map({"faible": 0, "moyen": 1, "élevé": 2}).to_numpy() + rng.normal(scale=0.5, size=n)
    return pd.DataFrame({
        "x": x, "x_dup": x * 2 + 0.001, "noise": rng.normal(size=n), "niveau": lvl,
        "ville": rng.choice(["Paris", "Lyon", "Nice"], n), "taille": rng.choice(["S", "M", "L", "XL"], n),
        "const": 1, "y": (score > 1.5).astype(int),
    })


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("AUTODATAPREP_MLRUNS", str(tmp_path / "mlruns"))
    for k in ("LLM_API_KEY", "OPENAI_API_KEY", "LLM_PROVIDER", "LLM_BASE_URL", "LLM_MODEL"):
        monkeypatch.delenv(k, raising=False)
    c = TestClient(app)
    r = c.post("/api/dataset/upload", files={"file": ("ds.csv", _df().to_csv(index=False), "text/csv")}, data={"session_id": SID})
    assert r.status_code == 200
    return c


def test_rank_features_flags_and_recommendation():
    res = rank_features(_df(), "y")
    by = {r["feature"]: r for r in res["features"]}
    top, twin = res["features"][0]["feature"], res["features"][1]["feature"]
    assert {top, twin} == {"x", "x_dup"}
    assert "constante" in by["const"]["flags"]
    assert any(f.startswith("redondante") for f in by[twin]["flags"]) and not by[top]["flags"]
    assert top in res["recommended"] and "niveau" in res["recommended"]
    assert "const" not in res["recommended"] and twin not in res["recommended"]
    assert res["computed_on"] == "train" and res["n_rows_used"] == 240


def test_rank_features_uses_train_split_only():
    df = _df()
    a = rank_features(df, "y", methods=["f_test"], split_strategy="random", random_state=1)
    poisoned = df.copy()
    from sklearn.model_selection import train_test_split
    _, test_idx = train_test_split(df.index, test_size=0.2, random_state=1)
    poisoned.loc[test_idx, "noise"] = poisoned.loc[test_idx, "y"] * 100
    b = rank_features(poisoned, "y", methods=["f_test"], split_strategy="random", random_state=1)
    score = lambda r: next(f["scores"]["f_test"] for f in r["features"] if f["feature"] == "noise")
    assert score(a) == pytest.approx(score(b))


@pytest.mark.parametrize("values,ordinal,order", [
    (["moyen", "faible", "élevé"], True, ["faible", "moyen", "élevé"]),
    (["XL", "S", "M", "L"], True, ["S", "M", "L", "XL"]),
    (["26-40", "<18", "56+", "18-25"], True, ["<18", "18-25", "26-40", "56+"]),
    (["Master", "PhD", "High School", "Bachelor"], True, ["High School", "Bachelor", "Master", "PhD"]),
    (["Paris", "Lyon", "Nice"], False, None),
    (["oui", "non"], False, None),
])
def test_rule_based_detector(values, ordinal, order):
    res = ordinal_advisor.rule_based(values)
    assert res["ordinal"] is ordinal
    if order:
        assert res["order"] == order


def test_llm_answer_is_validated(monkeypatch):
    df = pd.DataFrame({"note": ["bon", "mauvais", "excellent", "moyen"] * 5, "ville": ["Rabat", "Fès", "Tanger", "Agadir"] * 5})
    monkeypatch.setattr(ordinal_advisor, "ask_llm", lambda cols, cfg: {
        "note": {"column": "note", "ordinal": True, "order": ["Mauvais", "moyen", "invented", "bon"], "confidence": 3, "reason": "échelle"},
    })
    res = ordinal_advisor.suggest_orders(df, llm={"provider": "openai", "api_key": "k"})
    note = next(c for c in res["columns"] if c["column"] == "note")
    ville = next(c for c in res["columns"] if c["column"] == "ville")
    assert res["engine"] == "llm" and note["source"] == "llm"
    assert note["order"] == ["mauvais", "moyen", "bon", "excellent"] and note["confidence"] == 1.0
    assert ville["source"] == "rules" and not ville["ordinal"]


def test_llm_failure_falls_back_to_rules(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("HTTP 401: bad key")
    monkeypatch.setattr(ordinal_advisor, "ask_llm", boom)
    res = ordinal_advisor.suggest_orders(pd.DataFrame({"t": ["S", "M", "L"] * 4}), llm={"provider": "groq", "api_key": "x"})
    assert res["engine"] == "rules" and "401" in res["llm"]["error"]
    assert res["columns"][0]["ordinal"] and res["columns"][0]["order"] == ["S", "M", "L"]


def test_ordered_category_encoder_unknown():
    enc = OrderedCategoryEncoder(orders=[["faible", "moyen", "élevé"]]).fit(pd.DataFrame({"a": ["faible"]}))
    out = enc.transform(pd.DataFrame({"a": ["élevé", "faible", "??"]}))
    assert out[:, 0].tolist() == [2.0, 0.0, -1.0]


@pytest.mark.parametrize("model", ["gradient_boosting", "decision_tree", "knn"])
def test_new_cv_models_and_repeats(model):
    res = MLPreprocessor(_df()).build_supervised_pipeline(
        "y", cv_folds=3, cv_repeats=2, cv_model=model, ordinal_orders={"niveau": ["faible", "moyen", "élevé"]})
    cv = res["cv_results"]
    assert cv["splitter"] == "RepeatedStratifiedKFold" and cv["n_repeats"] == 2
    assert len(cv["metrics"]["accuracy"]["folds"]) == 6
    assert "niveau_rank" in res["feature_names_out"]
    assert not any(n.startswith("niveau_") and n != "niveau_rank" for n in res["feature_names_out"])


def test_chronological_ignores_repeats():
    df = _df()
    df["d"] = pd.date_range("2024-01-01", periods=len(df), freq="D")
    res = MLPreprocessor(df).build_supervised_pipeline("y", split_strategy="chronological", temporal_col="d", cv_folds=3, cv_repeats=3)
    assert res["cv_results"]["splitter"] == "TimeSeriesSplit" and res["cv_results"]["n_repeats"] == 1


def test_api_ordinal_and_feature_selection(client):
    o = client.post("/api/ml/ordinal-suggestions", params={"session_id": SID}, json={"target_col": "y"}).json()
    assert o["engine"] == "rules"
    cols = {c["column"]: c for c in o["columns"]}
    assert cols["niveau"]["ordinal"] and cols["taille"]["ordinal"] and not cols["ville"]["ordinal"]
    fs = client.post("/api/ml/feature-selection", params={"session_id": SID}, json={"target_col": "y"}).json()
    assert fs["features"][0]["feature"] in ("x", "x_dup")
    assert client.get("/api/ml/llm/status").json()["configured"] is False


def test_mlflow_tracking_pipeline_and_leaderboard(client):
    pytest.importorskip("mlflow")
    r = client.post("/api/ml/supervised", params={"session_id": SID}, json={
        "target_col": "y", "feature_cols": ["x", "noise", "niveau", "ville"], "cv_folds": 3,
        "ordinal_orders": {"niveau": ["faible", "moyen", "élevé"]}, "track_mlflow": True, "mlflow_experiment": "tests"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["mlflow_run"]["run_id"] and body["ordinal_orders"] == {"niveau": ["faible", "moyen", "élevé"]}
    board = client.post("/api/smart/leaderboard", params={"session_id": SID}).json()
    assert board["mlflow_run"]["run_id"]
    runs = client.get("/api/ml/mlflow/runs", params={"experiment": "tests"}).json()["runs"]
    kinds = {r["kind"] for r in runs}
    assert kinds == {"pipeline", "leaderboard"}
    pipe = next(r for r in runs if r["kind"] == "pipeline")
    assert "cv_accuracy_mean" in pipe["metrics"] and pipe["params"]["cv_folds"] == "3"
    status = client.get("/api/ml/mlflow/status").json()
    assert status["available"] and status["tracking_uri"].startswith("sqlite:")


def test_tracking_off_by_default(client, tmp_path):
    r = client.post("/api/ml/supervised", params={"session_id": SID}, json={"target_col": "y", "cv_folds": 0})
    assert r.status_code == 200 and r.json()["mlflow_run"] is None
    assert not (tmp_path / "mlruns").exists()
