"""Optional rebuild from the local cpu41 research cache. No downloads."""

import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

out = Path(__file__).resolve().parent
os.chdir(sys.argv[1])
sys.path.insert(0, str(out.parent / "cpu41"))
from panel import MKT, POOL, aggregate, cols, extract, prices

idx = prices("000300")[0]
events = pd.read_parquet("data/screened.parquet")
events = events[
    events.eligible & events.source.eq("notice") & events.precision.ne("date")
]
frames = []
for code, sector in POOL.items():
    bars = prices(code)[0]
    f = extract(bars, idx.close)
    # Never import legacy future-dependent membership, even at training time.
    f = f[MKT[:-2] + ["history", "close"]].copy()
    f["open"] = bars.open
    g = events[events.code == code].sort_values("time")
    a = aggregate(g, idx.index, "strict")
    frames.append(
        pd.concat([f, a], axis=1).loc["2023":].assign(code=code, sector=sector)
    )
p = pd.concat(frames).reset_index().sort_values(["day", "code"])
p["sector5"] = p.groupby(["day", "sector"]).r5.transform("mean")
p["relative5"] = p.r5 - p.sector5
fields = MKT + cols("strict")
p["eligible"] = p.history & np.isfinite(p[fields]).all(axis=1)
p = p[["day", "code", "sector", "open", "close", "eligible"] + fields]
assert not p.duplicated(["day", "code"]).any()
assert (p.groupby("day").size() == 116).all()
legacy = pd.read_parquet(out.parent / "step51/inputs.parquet")
match = legacy.merge(p, on=["day", "code"], validate="1:1")
assert len(match) == len(legacy) and match.eligible.all()
for col in fields:
    np.testing.assert_allclose(match[col + "_x"], match[col + "_y"], atol=1e-10)
p.to_parquet(out / "panel.parquet", compression="zstd", index=False)
idx.loc["2023":, ["open", "close"]].to_csv(out / "index.csv")
print(len(p), p.eligible.sum(), len(match), p.day.nunique(), p.day.min(), p.day.max())
print(
    p[p.eligible]
    .groupby(p.day.str[:4])
    .agg(n=("code", "size"), timed=("strict_count", lambda x: (x > 0).sum()))
)
print(p[p.eligible & p.day.between("2025-10", "2026-12-11")].shape)
