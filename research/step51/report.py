"""Make an offline single-file comparison using the freshly computed outputs."""

import csv, json
from pathlib import Path

base = Path(__file__).resolve().parent
out = json.loads((base / "results.json").read_text())
checks = json.loads((base / "checks.json").read_text())
with (base / "curves.csv").open() as f:
    rows = list(csv.DictReader(f))
s = (base / "template.html").read_text("utf8")
s = s.replace("/*DATA*/", json.dumps([out, checks, rows], separators=(",", ":")))
(base / "index.html").write_text(s, "utf8")
