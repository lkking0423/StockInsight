"""Reproduce the 2026-12-18 experiment, including out-of-time predictions."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, brier_score_loss, f1_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from features import CROSS, KIT, MARKET, TEXT, dataset, text_features

GROUPS = dict(market=MARKET, text=TEXT, kit=KIT, cross=CROSS)
FULL = MARKET + TEXT + KIT + CROSS
SETS = dict(
    market=MARKET, text=TEXT, kit=KIT, marketText=MARKET + TEXT + CROSS, marketKit=MARKET + KIT, full=FULL
)
MODELS = Path("models/fusion")
FREEZE = Path("snapshot")


def save(path, value):
    path.write_text(
        json.dumps(value, allow_nan=False, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf8",
    )


def freeze():
    train, latest = dataset("paths/k4-s8-b4-d1")
    if len(train) != 2673 or len(latest) != 27:
        raise ValueError(f"Incomplete experiment: {len(train)} rows, {len(latest)} cases")
    demo = json.loads(Path("paths/k64-s16-b1-d1/00000.json").read_text())[0]
    assert (demo["code"], demo["day"]) == ("002594", latest["002594"]["x"]["day"])
    latest["002594"]["illustration"] = demo["paths"]
    # Retain high-weight headlines plus the strongest evidence on either side.
    for case in latest.values():
        items = case["items"]
        case["n"] = len(items)
        chosen = items[:4]
        for direction in (1, -1):
            item = next((r for r in items if r["score"] * direction > 0.25), None)
            if item and item not in chosen:
                chosen.append(item)
        case["items"] = sorted(chosen, key=lambda r: -r["weight"])
    FREEZE.mkdir(exist_ok=True)
    save(FREEZE / "cases.json", latest)
    pd.DataFrame(train).sort_values(["day", "code"]).to_csv(
        FREEZE / "panel.csv.gz", index=False, compression={"method": "gzip", "mtime": 0}
    )


def splits(df):
    days = sorted(df.day.unique())
    # All stocks from one date must stay together. Purge immature labels.
    for j in range(len(days) - 45, len(days), 15):
        valid = df[df.day.isin(days[j : j + 15])]
        past = df[df.target < days[j]]
        assert past.target.max() < valid.day.min() and len(valid) == 15 * 27
        yield past, valid


def estimator(name):
    if name == "logit":
        return make_pipeline(StandardScaler(), LogisticRegression(alpha=10, max_iter=500))
    return LGBMClassifier(
        n_estimators=60,
        learning_rate=0.04,
        num_leaves=7,
        min_child_samples=45,
        reg_lambda=3,
        n_jobs=4,
        deterministic=True,
        force_col_wise=True,
        random_state=42,
        verbosity=-1,
    )


def metrics(df, col):
    p, y = df[col], df.label
    ranks = df.groupby("day")[[col, "ret"]].rank()
    daily = [
        a[col].corr(a.ret)
        for _, a in ranks.groupby(df.day)
        if a[col].nunique() > 1 and a.ret.nunique() > 1
    ]
    return dict(
        auc=roc_auc_score(y, p),
        accuracy=accuracy_score(y, p >= 0.5),
        brier=brier_score_loss(y, p),
        f1=f1_score(y, p >= 0.5, zero_division=0),
        rankIC=float(np.mean(daily)) if daily else None,
        rankDays=len(daily),
    )


def validate(df):
    parts, folds = [], []
    for past, valid in splits(df):
        out = valid[["code", "day", "target", "label", "ret", "missing"]].copy()
        out["base"] = past.label.mean()
        for model in ("logit", "tree"):
            for key, cols in SETS.items():
                fitted = estimator(model).fit(past[cols], past.label)
                out[model + "_" + key] = fitted.predict_proba(valid[cols])[:, 1]
        parts.append(out)
        folds.append(
            dict(
                train=len(past),
                trainEnd=past.day.max(),
                labelEnd=past.target.max(),
                start=valid.day.min(),
                end=valid.day.max(),
                size=len(out),
                auc={col: roc_auc_score(out.label, out[col]) for col in out if col.startswith("tree_")},
            )
        )
    oof = pd.concat(parts)
    oof.to_csv(MODELS / "out_of_time.csv", index=False)
    print("Folds", folds)
    result = dict(
        folds=folds,
        n=len(df),
        evaluated=len(oof),
        stocks=df.code.nunique(),
        start=df.day.min(),
        end=df.day.max(),
        mature=df.target.max(),
        active=int((df.missing == 0).sum()),
        positive=float(oof.label.mean()),
        base=metrics(oof, "base"),
    )
    for model in ("tree", "logit"):
        result[model] = {key: metrics(oof, model + "_" + key) for key in SETS}
        print(model, pd.DataFrame(result[model]).T.round(5))
    return result


def fit_cases(df, cases):
    tree = estimator("tree").fit(df[FULL], df.label)
    tree.booster_.save_model(str(MODELS / "lightgbm.txt"))
    scale, lr = estimator("logit").fit(df[FULL], df.label).steps
    save(
        MODELS / "logistic.json",
        dict(
            columns=FULL,
            mean=scale[1].mean_.tolist(),
            scale=scale[1].scale_.tolist(),
            coef=lr[1].coef_[0].tolist(),
            intercept=lr[1].intercept_[0],
        ),
    )
    current = pd.DataFrame([r["x"] for r in cases.values()])[FULL]
    masked = current.assign(**text_features([]), agreement=0.0, shock=0.0)
    contrib = tree.booster_.predict(current, pred_contrib=True)
    score = tree.predict_proba(current)[:, 1]
    without = tree.predict_proba(masked)[:, 1]
    assert np.allclose(score, 1 / (1 + np.exp(-contrib.sum(axis=1))))
    for i, case in enumerate(cases.values()):
        case.update(
            score=score[i],
            masked=without[i],
            effects={name: sum(contrib[i, FULL.index(f)] for f in cols) for name, cols in GROUPS.items()},
            bias=contrib[i, -1],
        )
    print(
        "BYD", score[list(cases).index("002594")], cases["002594"]["masked"], cases["002594"]["effects"]
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--freeze", action="store_true", help="build numeric panel from local raw and GPU outputs"
    )
    if parser.parse_args().freeze:
        freeze()
    MODELS.mkdir(exist_ok=True, parents=True)
    df = pd.read_csv(FREEZE / "panel.csv.gz", dtype={"code": str}, float_precision="round_trip")
    cases = json.loads((FREEZE / "cases.json").read_text("utf8"))
    assert len(df) == 2673 and len(cases) == 27 and set(df.code) == set(cases)
    assert df.groupby("day").code.nunique().eq(27).all() and np.isfinite(df[FULL]).all().all()
    assert (df.day < df.target).all() and ((df.ret > 0) == df.label).all()
    assert all(df.target.max() == v["x"]["day"] for v in cases.values())
    # Check five-session maturity against the actual sorted trading calendar.
    dates = sorted(set(df.day) | set(df.target))
    offsets = {date: i for i, date in enumerate(dates)}
    assert (df.target.map(offsets) - df.day.map(offsets)).eq(5).all()
    result = validate(df)
    fit_cases(df, cases)
    save(MODELS / "fusion.json", dict(study=result, cases=cases))
    save(MODELS / "metrics.json", result)


if __name__ == "__main__":
    main()
