"""Optional. Build numeric inputs from the private 4.1 cache, no network."""

import os, sys
from pathlib import Path
import pandas as pd

base = Path(__file__).resolve().parent
os.chdir(sys.argv[1])
sys.path.insert(0, str(base.parent / "cpu41"))
from panel import MKT, cols, prices, POOL

features = MKT + cols("strict")
df = pd.read_parquet(
    "data/panel.parquet",
    columns=["code", "day", "up5", "target5", *features],
    filters=[("day", ">=", "2025-10-01")],
)
assert len(df) == 33230
df.to_parquet(base / "inputs.parquet", index=False, compression="zstd")
days = prices("000300")[0].loc["2025-10-01":].index
frames = [prices(c)[0].reindex(days)[["open", "close"]].assign(code=c) for c in POOL]
pd.concat(frames).reset_index().to_parquet(
    base / "bars.parquet", index=False, compression="zstd"
)
print(len(df), len(days), len(POOL))
