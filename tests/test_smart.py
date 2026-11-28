import numpy as np
import pandas as pd

from core.data_analyzer import DataAnalyzer
from core.data_cleaner import DataCleaner
from core.ml_preprocessor import MLPreprocessor
from core.smart import apply_autoprep_step, build_autoprep_plan, model_leaderboard, quality_score


def _messy(n=200):
    rng = np.random.default_rng(0)
    df = pd.DataFrame({
        "amount": rng.gamma(2, 50, n).round(2),
        "age": rng.integers(18, 80, n).astype(float),
        "channel": rng.choice(["Shop", "web ", "app"], n),
        "target": np.where(rng.random(n) < 0.25, "fraud", "ok"),
    })
    df.loc[:20, "age"] = np.nan
    df.loc[:4, "amount"] = 10000
    return pd.concat([df, df.head(5)], ignore_index=True)


def test_quality_score_improves_after_autoprep():
    df = _messy()
    before = quality_score(df)
    assert 0 <= before["score"] <= 100 and before["grade"] in "ABCDE"
    analysis = DataAnalyzer().analyze_dataset(df)
    plan = build_autoprep_plan(analysis, protected=["target"])
    ops = {s["op"] for s in plan}
    assert {"drop_duplicates", "impute"} <= ops
    assert all(s.get("column") != "target" for s in plan)
    cleaner = DataCleaner(df)
    for step in plan:
        apply_autoprep_step(cleaner, step)
    after = quality_score(cleaner.df)
    assert cleaner.df.isna().sum().sum() == 0
    assert cleaner.df.duplicated().sum() == 0
    assert after["score"] > before["score"]


def test_model_leaderboard_ranks_models_and_explains_best():
    df = _messy().drop_duplicates()
    df["age"] = df["age"].fillna(df["age"].median())
    results = MLPreprocessor(df).build_supervised_pipeline("target", resampling="smote")
    board = model_leaderboard(results)
    assert board["primary_metric"] == "f1_macro"
    ranks = [r["rank"] for r in board["leaderboard"]]
    assert ranks == sorted(ranks) and len(ranks) == 6
    assert board["best_model"] and not board["best_model"].startswith("Baseline")
    assert board["feature_importance"]
