"""Build a portable, local comparison screen from experiment CSVs."""

import json

from signal_model import ROOT, pd


def records(name):
    return json.loads(
        pd.read_csv(ROOT / f"{name}.csv").to_json(orient="records", double_precision=8)
    )


data = {
    name: records(name)
    for name in ["runs", "paired", "years", "ic", "matched", "no_cost"]
}
c = pd.read_csv(ROOT / "curves.csv")
matched = pd.read_csv(ROOT / "matched_path.csv")
data["paths"] = []
for phase, g in c.groupby("phase"):
    if not phase:
        g = g.merge(matched[["day", "matched"]], on="day", validate="1:1")
    else:
        g = g.drop(columns="random")
    data["paths"].append(g.round(7).to_dict(orient="list"))
data["peerPct"] = json.loads((ROOT / "checks.json").read_text())[
    "same_sector_percentile"
]
html = (ROOT / "template.html").read_text(encoding="utf8")
(ROOT / "index.html").write_text(
    html.replace("/*DATA*/", json.dumps(data, allow_nan=False, separators=(",", ":"))),
    encoding="utf8",
)
