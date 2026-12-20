"""Collect public historical titles, news excerpts and quotes. Caches stay local."""

import html
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

import httpx

CODES = """002594 300750 000063 002415 002475 002230 002027 002049 002371 002459
002460 002466 002714 002812 002920 300014 300015 300033 300059 300122
300124 300274 300308 300408 300433 300498 300760 300782 000725 000938""".split()
ROOT = Path("raw")


def save(p, x):
    tmp = p.with_suffix(".part")
    tmp.write_text(json.dumps(x, ensure_ascii=False), encoding="utf8")
    tmp.replace(p)


def clean(v):
    return re.sub(r"<[^>]+>|\s+", "", html.unescape(str(v or "")))


def fetch(client, url, params):
    for n in range(3):
        time.sleep(0.45 + 1.5 * n)
        try:
            r = client.get(url, params=params)
            r.raise_for_status()
            return json.loads(r.text.strip().removeprefix("callback(").rstrip(";").removesuffix(")"))
        except (httpx.HTTPError, ValueError):
            if n == 2:
                raise


def articles(c, code, name, kind, page):
    if kind == "notice":
        p = dict(sr=-1, page_size=100, page_index=page, ann_type="A", stock_list=code)
        data = fetch(c, "https://np-anotice-stock.eastmoney.com/api/security/ann", p)["data"]["list"]
        for r in data:
            if code not in [x["stock_code"] for x in r["codes"]]:
                continue
            stamp = (r.get("display_time") or "")[:19]
            ident = r["art_code"]
            yield [
                stamp,
                clean(r["title"]),
                "",
                f"https://data.eastmoney.com/notices/detail/{code}/{ident}.html",
            ]
    else:
        p = dict(
            uid="",
            keyword=name,
            type=["cmsArticleWebOld"],
            client="web",
            clientType="web",
            clientVersion="curr",
            param={
                "cmsArticleWebOld": dict(
                    searchScope="title", sort="time", pageIndex=page, pageSize=100, preTag="", postTag=""
                )
            },
        )
        data = fetch(
            c,
            "https://search-api-web.eastmoney.com/search/jsonp",
            {"cb": "callback", "param": json.dumps(p, ensure_ascii=False, separators=(",", ":"))},
        )
        for r in data["result"]["cmsArticleWebOld"]:
            title = clean(r["title"])
            url = r.get("url", "")
            if name in title and urlsplit(url).scheme in ("https", "http"):
                yield [r["date"][:19], title, clean(r["content"])[:320], url]


def collect(code):
    p = ROOT / code
    p.mkdir(parents=True, exist_ok=True)
    with httpx.Client(
        trust_env=False,
        headers={"Referer": "https://so.eastmoney.com/", "User-Agent": "Mozilla/5.0"},
        timeout=12,
    ) as c:
        sym = "sz" + code if code != "000300" else "sh000300"
        q = p / "prices.json"
        if not q.exists():
            data = fetch(
                c, "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get", {"param": sym + ",day,,,600,qfq"}
            )["data"][sym]
            rows = data.get("qfqday") or data.get("day")
            assert rows and len(rows) > 300 and data["qt"][sym][2] == code
            save(
                q,
                dict(
                    name=data["qt"][sym][1],
                    rows=[r[:6] for r in rows],
                    adjustment="qfq" if data.get("qfqday") else "day",
                ),
            )
        obj = json.loads(q.read_text("utf8"))
        name = obj["name"]
        if code == "000300":
            return
        msg = [code, name]
        for kind, pages in [("notice", 6), ("news", 10)]:
            records = {}
            for page in range(1, pages + 1):
                dest = p / f"{kind}-{page}.json"
                if not dest.exists():
                    values = list(articles(c, code, name, kind, page))
                    save(dest, {"retrieved": datetime.now(timezone.utc).isoformat(), "items": values})
                items = json.loads(dest.read_text("utf8"))["items"]
                for row in items:
                    if row[0] and row[1]:
                        records[row[3]] = row
                if not items or min((r[0] for r in items if r[0]), default="") < "2026-01-01":
                    break
            msg.extend([kind, len(records), min([r[0][:10] for r in records.values()] or ["none"])])
        print(*msg, flush=True)


def run(code):
    try:
        collect(code)
    except Exception as e:
        print("ERROR", code, type(e).__name__, str(e)[:110], flush=True)


if __name__ == "__main__":
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(run, sys.argv[1:] or ["000300", *CODES]))
