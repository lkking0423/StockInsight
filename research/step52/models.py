"""Quarterly, expanding, purged cross-sectional models. Run via run.py."""

import os

for k in [
    "MKL_NUM_THREADS",
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "POLARS_MAX_THREADS",
]:
    os.environ[k] = "4"
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
from pathlib import Path

import numpy as np
import pandas as pd
from lightgbm import LGBMRanker, LGBMRegressor

BASE = Path(__file__).resolve().parent
SEED = 52
PARAM = {
    "n_estimators": 70,
    "num_leaves": 9,
    "learning_rate": 0.04,
    "min_child_samples": 100,
    "reg_lambda": 8,
    "random_state": SEED,
    "n_jobs": 4,
    "device_type": "cpu",
    "deterministic": True,
    "force_col_wise": True,
    "verbosity": -1,
}


def panel():
    p = (
        pd.read_parquet(BASE / "panel.parquet")
        .sort_values(["day", "code"])
        .reset_index(drop=True)
    )
    assert (
        p.columns[6] == "r1" and p.columns[20] == "relative5" and len(p.columns) == 41
    )
    daily = p.groupby("code", sort=False)
    p["exit_day"] = daily.day.shift(-6)
    p["forward"] = daily.open.shift(-6) / daily.open.shift(-1) - 1
    p["forward"] = p.forward.where(p.eligible)
    p["excess"] = p.forward - p.groupby("day").forward.transform("mean")
    r = p.groupby("day").forward.rank(pct=True)
    p["grade"] = np.ceil(r * 5) - 1
    return p


def train(p, kind):
    short = kind == "recent"
    cut = "2026-04" if short else "2024-01"
    features = p.columns[6:21].tolist()
    both = p.columns[6:41].tolist()
    assert all(s.startswith("strict_") for s in both[15:])
    data = p[p.eligible & (p.day >= ("2025-10" if short else "2023-01"))].copy()
    pred = []
    splits = []
    for q, v in data[data.day >= cut].groupby(
        pd.to_datetime(data.day).dt.to_period("Q")
    ):
        first = v.day.min()
        t = data[(data.exit_day < first) & data.excess.notna()]
        assert t.day.max() < t.exit_day.max() < first and t.day.is_monotonic_increasing
        sizes = t.groupby("day", sort=False).size().to_numpy()
        assert sizes.min() > 10 and sizes.sum() == len(t)
        splits.append(
            {
                "scope": kind,
                "fold": str(q),
                "train": len(t),
                "days": len(sizes),
                "start": t.day.min(),
                "last": t.day.max(),
                "mature": t.exit_day.max(),
                "first": first,
                "last_scored": v.day.max(),
                "scored": len(v),
            }
        )
        v = (
            v[["day", "code", "exit_day", "forward", "excess", "r5"]]
            .copy()
            .assign(quarter=str(q))
        )
        for key in ["rank", "text"] if short else ["rank", "reg"]:
            cols = both if key == "text" else features
            if key == "reg":
                model = LGBMRegressor(**PARAM)
                model.fit(t[cols], t.excess)
            else:
                model = LGBMRanker(
                    **PARAM,
                    objective="lambdarank",
                    label_gain=list(range(5)),
                    lambdarank_truncation_level=13,
                )
                model.fit(t[cols], t.grade.astype("int32"), group=sizes)
            v[key] = model.predict(data.loc[v.index, cols], num_threads=4)
            path = BASE / "models"
            path.mkdir(exist_ok=True)
            model.booster_.save_model(str(path / f"{kind}-{q}-{key}.txt"))
        pred.append(v)
    scores = pd.concat(pred)
    if short:
        # Last signal for which an old score was saved. Do not pad later days.
        old = pd.read_csv(BASE.parent / "step51/predictions.csv", dtype={"code": str})[
            ["day", "code", "new"]
        ].rename(columns={"new": "prior"})
        scores = scores[scores.day <= old.day.max()].merge(
            old, on=["day", "code"], how="left", validate="1:1"
        )
        scores["imputed"] = scores.prior.isna()
        scores["prior"] = scores.prior.fillna(
            scores.groupby("day").prior.transform("median")
        )
        assert scores.prior.notna().all()
    scores["mom"] = scores.r5
    scores["rev"] = -scores.r5
    return scores, splits


def main():
    p = panel()
    rows = []
    for name in ["long", "recent"]:
        s, f = train(p, name)
        s.to_parquet(BASE / f"{name}.parquet", index=False, compression="zstd")
        print(
            name,
            len(s),
            s.forward.count(),
            s.day.min(),
            s.loc[s.forward.notna(), "day"].max(),
            s.get("imputed", pd.Series(dtype=float)).sum(),
            flush=True,
        )
        rows.extend(f)
    pd.DataFrame(rows).to_csv(BASE / "folds.csv", index=False)


if __name__ == "__main__":
    main()
