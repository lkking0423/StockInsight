"""One command: test the ledger, rebuild comparisons and check the frozen study."""

from pathlib import Path
import hashlib
import os
import sys
import math
import csv
import json
import subprocess

root = Path(__file__).resolve().parents[2]
folder = root / "research" / "step5"
for var in ["OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"]:
    os.environ[var] = "4"
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
os.environ["PYTHONUTF8"] = "1"


def main():
    expected = json.loads((folder / "summary.json").read_text("utf8"))
    raw = (root / "backend/data/step5.json.gz").read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected["sha256"]:
        raise ValueError("Input snapshot checksum mismatch")
    subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "tests/test_step5.py"],
        cwd=root / "backend",
        check=True,
    )
    from evaluate import evaluate
    from audit import audit

    result = evaluate()
    check = audit()
    for name in ("kit", "swarm", "review", "full", "free"):
        for k in ("nav", "hold", "index"):
            for metric in ("ret", "dd"):
                if not math.isclose(
                    result[name][k][metric], expected[name][k][metric], abs_tol=1e-10
                ):
                    raise ValueError(f"{name}/{k}/{metric} does not match reference")
    with open(folder / "trades.csv", encoding="utf8") as f:
        trades = list(csv.DictReader(f))
    closed = [float(t["pnl"]) for t in trades if t["pnl"]]
    v = result["full"]
    assert len(trades) == 218 and len(closed) == v["closed"] == 105
    assert sum(x > 0 for x in closed) == v["wins"] == 38
    assert math.isclose(
        sum(float(t["fee"]) + float(t["impact"]) for t in trades),
        27 * (v["fees"] + v["impact"]),
    )
    assert check["bootstrap"][10]["low"] < 0 < check["bootstrap"][10]["high"]
    print("MATCH | 27 x 99 | net {ret:.4%} | max drawdown {dd:.4%}".format(**v["nav"]))


if __name__ == "__main__":
    main()
