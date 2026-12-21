"""CPU baselines, expanding windows and matched comparisons."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from lightgbm import LGBMClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from panel import MKT, OUT, cols

MODELS = Path("models")
MODELS.mkdir(exist_ok=True)


def learner(m):
    if m == "LR":
        return make_pipeline(StandardScaler(), LogisticRegression(alpha=100, max_iter=300))
    if m == "LGB":
        return LGBMClassifier(
            device_type="cpu",
            n_jobs=4,
            n_estimators=70,
            num_leaves=9,
            min_child_samples=100,
            learning_rate=0.04,
            reg_lambda=8,
            random_state=41,
            deterministic=True,
            force_col_wise=True,
            verbosity=-1,
        )
    return CatBoostClassifier(
        task_type="CPU",
        thread_count=4,
        iterations=70,
        depth=4,
        learning_rate=0.05,
        l2_leaf_reg=8,
        random_seed=41,
        verbose=False,
        allow_writing_files=False,
    )


def subsets(df):
    recent = df[(df.day >= "2026-08-01") & df.media_observed].copy()
    # Require 20 full prior exchange sessions after first observable headline for the news count baseline.
    from archive import OUT

    cov = pd.read_csv(OUT / "coverage.csv", dtype={"code": str}).set_index("code")
    idx = sorted(df.day.unique())
    start = np.searchsorted(idx, recent.code.map(cov.first_news), side="right")
    recent = recent[np.searchsorted(idx, recent.day) - start >= 20]
    yield (
        "long",
        df,
        ["2024-01", "2024-07", "2025-01", "2025-07", "2026-01", "2026-07"],
        {"price": MKT, "plus_ann": MKT + cols("ann")},
    )
    yield (
        "timed",
        df[df.day >= "2025-10-01"],
        ["2026-04", "2026-07", "2026-10"],
        {"price": MKT, "plus_ann": MKT + cols("strict")},
    )
    yield (
        "recent",
        recent,
        ["2026-10", "2026-11", "2026-12"],
        {
            "price": MKT,
            "plus_ann": MKT + cols("strict"),
            "plus_news": MKT + cols("media"),
            "both": MKT + cols("strict") + cols("media"),
        },
    )


def partitions(df, starts):
    for start, end in zip(starts, starts[1:] + ["9999-12"]):
        v = df[(df.day >= start) & (df.day < end)]
        t = df[df.target5 < v.day.min()]
        assert t.target5.max() < v.day.min() and len(v) > 0
        yield start, t, v


def summarize(g):
    y = g.y.to_numpy()
    p = g.score.to_numpy()
    return dict(
        n=len(y),
        days=g.day.nunique(),
        positive=y.mean(),
        AUC=roc_auc_score(y, p),
        Brier=brier_score_loss(y, p),
        accuracy=((p >= 0.5) == y).mean(),
    )


def main():
    df = pd.read_parquet(OUT / "panel.parquet")
    pieces = []
    folds = []
    for task, frame, dates, sets in subsets(df):
        for fold, t, v in partitions(frame, dates):
            print(task, fold, len(t), len(v), t.target5.max(), v.day.min(), flush=True)
            folds.append(
                dict(
                    task=task,
                    fold=fold,
                    n_train=len(t),
                    n_valid=len(v),
                    train_end=t.day.max(),
                    label_end=t.target5.max(),
                    start=v.day.min(),
                    end=v.day.max(),
                )
            )
            for target in ("up5", "up1", "up3", "excess_up", "vol_up"):
                for algo in ["LR", "LGB", "CAT"] if target == "up5" else ["LR"]:
                    for label, features in sets.items():
                        assert not any(
                            s.startswith(("target", "future", "up", "vol_up", "excess_up"))
                            for s in features
                        )
                        model = learner(algo).fit(t[features], t[target])
                        score = model.predict_proba(v[features])[:, 1]
                        pieces.append(
                            pd.DataFrame(
                                dict(
                                    task=task,
                                    fold=fold,
                                    algo=algo,
                                    inputs=label,
                                    target=target,
                                    day=v.day,
                                    code=v.code,
                                    y=v[target],
                                    score=score,
                                )
                            )
                        )
    oof = pd.concat(pieces, ignore_index=True)
    keys = ["task", "target", "algo", "inputs"]
    assert not oof.duplicated(keys + ["day", "code"]).any()
    oof.to_parquet(OUT / "oof.parquet", index=False)
    pd.DataFrame(folds).to_csv(OUT / "splits.csv", index=False)
    for path, cols_ in [("metrics", keys), ("fold_metrics", keys + ["fold"])]:
        res = pd.DataFrame([{**dict(zip(cols_, k)), **summarize(g)} for k, g in oof.groupby(cols_)])
        res.to_csv(OUT / (path + ".csv"), index=False)
        if path == "metrics":
            print(res[res.target == "up5"].round(4).to_string(index=False))
    for task, frame, dates, sets in subsets(df):
        fs = list(sets.values())[-1]
        for algo in ["LR", "LGB", "CAT"]:
            model = learner(algo).fit(frame[fs], frame.up5)
            path = MODELS / (task + "_" + algo)
            meta = dict(features=fs, train=len(frame), last_label=frame.target5.max(), predict="up5")
            if algo == "LR":
                scale, lr = model.steps[0][1], model.steps[1][1]
                meta.update(
                    mean=scale.mean_.tolist(),
                    std=scale.scale_.tolist(),
                    coef=lr.coef_[0].tolist(),
                    bias=float(lr.intercept_[0]),
                )
            elif algo == "LGB":
                model.booster_.save_model(str(path) + ".txt")
            else:
                model.save_model(str(path) + ".cbm")
            path.with_suffix(".json").write_text(json.dumps(meta), encoding="utf8")


if __name__ == "__main__":
    main()
