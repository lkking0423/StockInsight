# StockInsight 交接说明

## 作业五最终交接 · 5.2.1

主分支已整合 5.0 回测与 5.1、5.2、5.2.1 三个选股实验。复现入口和结果在 [README](../README.md)，部署核验见 [CLASS_SERVER](CLASS_SERVER.md)。选股实验地址为 /research.html#521，交易 API 沿用 5.0.0。5.2.1 的 94.62% 对应原始行情评分加十股缓冲，24.95% 对应新行业模型。论文共 7 页，项目复盘 2 页。无声路演供作者自行配音。校园版本需独立核对 Git 提交和 PDF，不能依据 GitHub 推送推断已上线。

以下为过往阶段记录，版本与待办以最新交付为准。


更新时间：2026-12-12

## 第三次作业 · 真实行情

[学校行情看板](http://10.122.239.20:21773/) · [真实日线](http://10.122.239.20:21773/api/v1/market/002594?limit=2) · [验收与算法说明](../README.md)

- 首页已改成腾讯财经真实日线与分时，React 使用 Lightweight Charts。新闻保留在 `?q=002594#intel`。下文的模拟行情、旧截图和 PDF 记录前两次作业。
- 真实行情在 `backend/app/market/`，使用独立的 `market.sqlite3`。旧版 `/api/stock/` 和 `/api/v1/stocks/` 仍是模拟接口。新看板只请求 `/api/v1/market/`。
- 后续融合按北京时间、新闻原始发布时间和已收盘交易日对齐。正式回测应补充除权处理、交易成本和可成交性检查。当前区间表现只比较未复权收盘价格变化，尚未训练模型或实现交易策略。
- 服务器更新要重建前端，保留 `StockInsight_Report.pdf` 和两个 SQLite 文件。不要提交缓存或登录信息。

## 以下为前两次作业的历史交接（2026-12-08）

项目目录：`D:\AAA\StockInsight`  
仓库：<https://github.com/lkking0423/StockInsight>  
交接基线：以 GitHub `main` 最新提交为准

> **接手先读**：本文件 → [README](../README.md) → [CP1.md](CP1.md) → [CLASS_SERVER.md](CLASS_SERVER.md)。
>
> **资源约束**：本课程提供的基座 API 仅用于本门课程，禁止拿去做其他用途。当前 CP1 只使用东方财富公开新闻搜索，不调用课程基座 API。

## 1. 当前结论

| 阶段 | 状态 |
|---|---|
| 上节课：React + FastAPI Mock 行情、Vercel/Render、课程服务器单端口 | ✅ 已完成 |
| 上节课指导对齐：`/api/v1` 契约、股票搜索、`MarketDataAdapter` | ✅ 已完成 |
| 本节课 CP1：东方财富真实场外新闻抓取，命令行输出 15 条 | ✅ 已完成 |
| 本节课 CP2：HTML 清洗、SQLite 去重入库 | ✅ 已完成 |
| 本节课 CP3：`/api/v1/intel`、前端信息流展示 | ✅ 已完成 |

CP1 详细说明和证据：[docs/CP1.md](CP1.md)。

## 2. 在线地址

课程服务器（校园网/VPN），**优先使用主机名**：

```text
http://bupt.ibyteai.com:21773/
```

IP 备用：

```text
http://10.122.239.20:21773/
```

> 2026-12-06 实测：IP `10.122.239.20` 稳定返回 200；主机名曾返回 200，但当前网络解析会漂移到 `198.18.0.32` 并超时。**优先尝试主机名，失败立刻切 IP**。SSH 主机名偶尔会卡在 banner，同样改用 IP，端口仍是 `20002`。

- API 文档：`http://bupt.ibyteai.com:21773/docs`（备用 `http://10.122.239.20:21773/docs`）
- 场外资讯：[校园网 IP（验收入口）](http://10.122.239.20:21773/?q=002594#intel) · [课程服务器域名](http://bupt.ibyteai.com:21773/?q=002594#intel)
- 报告 PDF：`http://bupt.ibyteai.com:21773/StockInsight_Report.pdf`（备用 `http://10.122.239.20:21773/StockInsight_Report.pdf`）
- 备用公网 Vercel：<https://stock-insight-orcin.vercel.app/>（当前网络未复核，课堂验收以课程服务器为准）
- Render API：<https://stockinsight-api.onrender.com/docs>

## 3. 服务器与部署

| 项目 | 值 |
|---|---|
| SSH 主机（优先） | `bupt.ibyteai.com` |
| SSH 主机（备用） | `10.122.239.20` |
| SSH 端口 | `20002` |
| SSH 用户 | `s2026111773`（小写 `s`） |
| SSH 密码 | 不在仓库中，由项目所有者保管 |
| 应用端口 | `21773` |
| 项目目录 | `~/StockInsight` |
| 启动脚本 | `~/start_stockinsight.sh` |
| 日志 | `~/stockinsight.log` |
| 运行方式 | `nohup` 启动 Uvicorn，单端口同时托管前端与 API |

服务器上启动/重启：

```bash
ssh -p 20002 s2026111773@bupt.ibyteai.com
~/start_stockinsight.sh
```

若主机名 banner 超时：

```bash
ssh -p 20002 s2026111773@10.122.239.20
```

本机启动（开发）：

```powershell
cd D:\AAA\StockInsight\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

前端：

```powershell
cd D:\AAA\StockInsight\frontend
npm.cmd run dev
```

课程服务器单端口构建（在服务器上）：

```bash
cd ~/StockInsight/frontend
npm ci
VITE_API_BASE_URL=/ npm run build:server
cp ../docs/StockInsight_Report.pdf ../backend/static/StockInsight_Report.pdf
~/start_stockinsight.sh
```

## 4. 当前代码结构

```text
backend/
├── app/
│   ├── main.py              # FastAPI、/api、/api/v1、静态前端
│   ├── mock_data.py         # 10 只股票的 Mock 行情
│   ├── intel/
│   │   ├── eastmoney.py     # 东方财富公开新闻适配器
│   │   ├── cleaner.py       # HTML 清洗与内容哈希
│   │   ├── store.py         # SQLite 原始、清洗与查询关联
│   │   └── routes.py        # 实时检索与上游故障回退
│   └── ...
├── adapter.py               # CP1 命令行入口
├── data/
│   ├── sample_raw_600519.json
│   └── sample_raw_600519.jsonp
└── tests/                   # 20 个后端测试

frontend/                    # React + Vite + Recharts
docs/
├── CP1.md                   # CP1 交付说明
├── CLASS_SERVER.md          # 课程服务器部署
├── HANDOFF.md               # 本文件
├── StockInsight_Report.pdf  # 一页纸报告
└── ...
```

主要接口：

```text
GET /api/health
GET /api/stock/{code}
GET /api/stocks
GET /api/v1/health
GET /api/v1/stocks/search?q=
GET /api/v1/stocks/{code}/quote
GET /api/v1/stocks/{code}/history?range=1M|3M|1Y
GET /api/v1/intel?q=600519
```

## 5. CP1 运行方式与已验证结果

在 `backend/` 下：

```powershell
.\.venv\Scripts\python.exe adapter.py 600519
```

默认抓取 15 条；每条输出：

```text
标题
发布时间
来源
原文链接
原始正文片段
```

数据源：东方财富新闻搜索 `search-api-web.eastmoney.com`，搜索词优先使用股票中文名。

已实测：

```text
CP1_PASS: 15 real records
```

证据：

- [docs/cp1_output.txt](cp1_output.txt)
- [docs/cp1_server_output.txt](cp1_server_output.txt)
- `backend/data/sample_raw_600519.json`
- `backend/data/sample_raw_600519.jsonp`

CP1 命令行保留抓取证据。Web 端通过 CP2 / CP3 处理并展示实时查询结果。

## 6. 上节课指导对齐的边界

已补齐：

- `/api/v1` 健康检查、搜索、报价、历史接口；
- `MarketDataAdapter` 适配器层（当前 `MockMarketAdapter`）；
- 旧 `/api/stock/{code}` 保留，课程服务器前端不需要改环境变量。

**没有做**：

- 没有把现有 Recharts 面积图重做成 Lightweight Charts 的 K 线 + 成交量；
- 没有整体重做 Apple 风格 UI；
- 没有接入 AkShare/Tushare 真实行情。

上节课的 Mock 行情、前后端链路和部署已验收。本节课继续完成场外资讯链路。

## 7. CP2 / CP3 验收

1. 打开比亚迪示例链接，页面自动展示原始／清洗对照。手动输入股票代码或关键词也会触发采集，支持按关键词相关性或发布时间排序。
2. 点击「查看原始文本」并核对原始与清洗片段。每条记录保留媒体名、发布时间及原文链接。
3. 对同一组数据重复搜索，检查界面的「新增入库」与响应的 `inserted_count` 均为 0。页面单列本批抓取、无效、重复和入库数。数据库默认位于 `backend/data/intel.sqlite3`，可由 `STOCKINSIGHT_INTEL_DB` 指定路径。
4. 源站不可用时，接口优先返回当前关键词的已入库结果并标记；首次查询无可用缓存时返回 502 和重试提示。

2026-12-08 本地生产构建实测比亚迪抓取 15 条、入库 15 条，重复查询与改用「比亚迪」均新增 0 条。「量子通信」抓取 15 条，批内去重 3 条。[前端截图](intel-comparison-002594.png) · [单页报告](StockInsight_Report.pdf)

## 8. 已知问题与风险

- 课程服务器地址变更过：当前主机名 `bupt.ibyteai.com`、IP `10.122.239.20`，SSH 端口 `20002`；
- 主机名 DNS/SSH banner 偶尔不稳定；SSH 超时改用 IP 备用，Web 入口两个都保留；
- 课程服务器版本以服务器上的 `git log -1` 和 `/api/v1/intel` 实际响应为准；
- `build:server` 会清空 `backend/static`，重新构建后需要重新上传 `StockInsight_Report.pdf`；
- 运行 `adapter.py` 会改写 `backend/data/sample_raw_600519.json/jsonp`，这是预期的抓取快照更新；
- 行情为 Mock。资讯使用真实公开搜索片段，覆盖范围受东方财富搜索结果影响；
- 若 GitHub HTTPS 被网络阻断，可临时使用已验证 edge IP（不保证长期有效）：
  `git -c http.curloptResolve=github.com:443:140.82.112.3 push origin main`；
- 免费 Render 实例会冷启动；Render 不是当前课程服务器主部署；
- Vercel 公网页未作为课堂验收主链接，当前网络未复核。

## 9. 验收状态

- 后端测试：`20 passed`
- 前端测试：`6 passed`
- CP1 命令行：`CP1_PASS: 15 real records`
- 课程服务器：`/api/health` 返回 200
- 报告：A4 单页，姓名/学号已填写

交接时请优先确认：

1. `http://bupt.ibyteai.com:21773/` 是否可访问（备用 `http://10.122.239.20:21773/`）；
2. 服务器上 `~/start_stockinsight.sh` 是否存在；
3. `python adapter.py 600519` 是否仍返回至少 10 条；
4. 最新报告 PDF 是否已上传到 `backend/static/StockInsight_Report.pdf`。

## 10. 接手后的最小验证命令

```powershell
# 1. 页面
curl.exe -sS -o NUL -w "%{http_code}`n" http://bupt.ibyteai.com:21773/

# 2. v1 API
curl.exe -sS http://bupt.ibyteai.com:21773/api/v1/health
curl.exe -sS --get --data-urlencode "q=茅台" http://bupt.ibyteai.com:21773/api/v1/stocks/search
curl.exe -sS --get --data-urlencode "q=600519" http://bupt.ibyteai.com:21773/api/v1/intel

# 3. CP1（本地）
cd D:\AAA\StockInsight\backend
.\.venv\Scripts\python.exe adapter.py 600519
```

```bash
# 4. CP1（课程服务器）
ssh -p 20002 s2026111773@bupt.ibyteai.com
cd ~/StockInsight/backend
source .venv/bin/activate
python adapter.py 600519
```

如果 SSH 主机名 banner 超时：

```bash
ssh -p 20002 s2026111773@10.122.239.20
```

## 11. 交接原则

1. 不要提交 `.env`、密码、SSH 私钥或课程基座 API Key；
2. 不要用课程基座 API 做与课程无关的请求；
3. 不要直接删除 `backend/static` 或正在运行的 `21773` 进程；
4. 先保留已上线的旧 `/api/stock/{code}`，再新增接口；
5. 每完成一个 CP，先提交 GitHub，再同步课程服务器并做公网/校园网验收。
