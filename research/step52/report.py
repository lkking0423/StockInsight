"""Pack the numeric results into a single offline HTML file."""

import json

from models import BASE, pd


def rows(f):
    return json.loads(
        pd.read_csv(BASE / (f + ".csv")).to_json(orient="records", double_precision=7)
    )


out = {"sector": rows("sector")[0], "delta": rows("text_delta")[0]}
for tag in ["long", "recent"]:
    data = {k: rows(tag + "_" + k) for k in ("runs", "ic", "paired", "years")}
    curves = pd.read_csv(BASE / (tag + "_curves.csv"))
    data["paths"] = [
        g.round(6).to_dict(orient="list") for _, g in curves.groupby("phase")
    ]
    out[tag] = data
doc = (BASE / "template.html").read_text(encoding="utf8")
(BASE / "index.html").write_text(
    doc.replace("/*DATA*/", json.dumps(out, ensure_ascii=False, separators=(",", ":"))),
    encoding="utf8",
)
