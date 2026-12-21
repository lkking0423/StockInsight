"""Resumable public title archive. One active request per host, bounded retries."""

import os

os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
import html
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import httpx

POOL = {
    c: line.split()[0]
    for line in Path("pool.txt").read_text(encoding="utf8").splitlines()
    for c in line.split()[1:]
}
DATA = Path("raw")


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


def sym(c):
    return ("sh" if c.startswith("6") or c == "000300" else "sz") + c


def strip(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html.unescape(s or ""))).strip()


def save(p, d):
    p.parent.mkdir(parents=True, exist_ok=True)
    t = p.with_suffix(".part")
    d["retrieved"] = datetime.now(timezone.utc).isoformat()
    t.write_text(json.dumps(d, ensure_ascii=False), encoding="utf8")
    t.replace(p)


def http(client, url, params):
    for i in range(3):
        time.sleep(0.32 + 1.8 * i)
        try:
            r = client.get(url, params=params)
            if r.status_code in (403, 429, 501):
                raise PermissionError(r.status_code)
            r.raise_for_status()
            if "sina.com" in url:
                return r.content.decode("gb18030", "replace")
            return json.loads(r.text.strip().removeprefix("callback(").rstrip(";").removesuffix(")"))
        except (httpx.HTTPError, ValueError):
            if i == 2:
                raise


def quote(cl, c, dates):
    ticker = sym(c)
    a = http(
        cl,
        "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get",
        dict(param=f"{ticker},day,{dates},640,qfq"),
    )["data"][ticker]
    assert a["qt"][ticker][2] == c
    bars = a.get("qfqday") or a["day"]
    assert len(bars) > 30
    return dict(
        code=c,
        name=a["qt"][ticker][1],
        adjustment="qfq" if a.get("qfqday") else "day",
        rows=[r[:6] for r in bars],
    )


def titles(cl, c, src, page, name):
    rows = []
    if src == "notice":
        p = dict(sr=-1, page_size=100, page_index=page, ann_type="A", stock_list=c)
        vals = http(cl, "https://np-anotice-stock.eastmoney.com/api/security/ann", p)["data"]["list"]
        for r in vals:
            if c not in [x["stock_code"] for x in r["codes"]]:
                continue
            stamp = (r.get("display_time") or "")[:19]
            day = (r.get("notice_date") or "")[:10]
            rows.append(
                [
                    stamp,
                    strip(r["title"]),
                    "",
                    f"https://data.eastmoney.com/notices/detail/{c}/{r['art_code']}.html",
                    day,
                ]
            )
    elif src == "news":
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
        vals = http(
            cl,
            "https://search-api-web.eastmoney.com/search/jsonp",
            {"cb": "callback", "param": json.dumps(p, ensure_ascii=False, separators=(",", ":"))},
        )["result"]["cmsArticleWebOld"]
        for v in vals:
            rows.append([v["date"][:19], strip(v["title"]), strip(v.get("content"))[:400], v["url"], ""])
    else:
        doc = http(
            cl,
            "https://vip.stock.finance.sina.com.cn/corp/go.php/vCB_AllNewsStock/symbol/"
            + sym(c)
            + ".phtml",
            dict(Page=page),
        )
        vals = re.findall(
            r"(\d{4}-\d\d-\d\d)&nbsp;(\d\d:\d\d)&nbsp;&nbsp;<a[^>]*?href=['"
            + '"'
            + r"]([^'"
            + '"'
            + r"]+)['"
            + '"'
            + r"][^>]*>(.*?)</a>",
            doc,
        )
        for day, t, url, title in vals:
            rows.append([day + " " + t + ":59", strip(title), "", url, ""])
        if not rows and "暂时没有数据" not in doc:
            raise ValueError("unrecognized Sina page")
    return dict(code=c, src=src, items=rows, n=len(vals))


def worker(src):
    codes = list(POOL)
    if src in ["q", "older"]:
        codes = ["000300"] + codes
    with httpx.Client(
        timeout=12,
        trust_env=False,
        follow_redirects=True,
        headers={
            "User-Agent": "Mozilla/5.0",
            "Referer": "https://so.eastmoney.com/"
            if src == "news"
            else "https://finance.sina.com.cn/"
            if src == "sina"
            else "https://finance.qq.com/"
            if src in ("q", "older")
            else "https://data.eastmoney.com/",
        },
    ) as cl:
        total = 0
        failed = 0
        for i, c in enumerate(codes):
            folder = DATA / c
            try:
                if src in ["q", "older"]:
                    p = folder / (src + ".json")
                    if not p.exists():
                        save(p, quote(cl, c, "," if src == "q" else "2022-06-01,2024-09-30"))
                    items = read(p)["rows"]
                    total += len(items)
                    if i < 2:
                        print(src, c, len(items), items[0][0], items[-1][0], flush=True)
                else:
                    name = read(folder / "q.json")["name"].replace(" ", "") if src == "news" else ""
                    last = None
                    for page in range(1, {"notice": 15, "news": 10, "sina": 8}[src] + 1):
                        p = folder / f"{src}-{page}.json"
                        if not p.exists() or (src == "news" and page == 1 and not read(p)["items"]):
                            save(p, titles(cl, c, src, page, name))
                        a = read(p)
                        rows = a["items"]
                        if not rows or rows[0][3] == last:
                            break
                        last = rows[0][3]
                        total += len(rows)
                        earliest = min((x[0][:10] or x[4] for x in rows if x[0] or x[4]), default="9999")
                        if earliest < "2022-12-15" or (src != "sina" and a["n"] < 100):
                            break
                if i % 10 == 0:
                    print(src, i + 1, c, total, flush=True)
                failed = 0
            except PermissionError as e:
                print("PAUSE", src, c, e, flush=True)
                return
            except Exception as e:
                print("ERROR", src, c, repr(e)[:130], flush=True)
                failed += 1
                if failed >= 4:
                    return
        print("DONE", src, total, flush=True)


if __name__ == "__main__":
    jobs = sys.argv[1:] or ["q", "notice", "sina"]
    with ThreadPoolExecutor(len(jobs)) as pool:
        list(pool.map(worker, jobs))
