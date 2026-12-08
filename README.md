# StockInsight · A-Share Terminal

[![Course Server](https://img.shields.io/badge/Course_Server-21773-42f0b2?style=flat-square)](http://bupt.ibyteai.com:21773/)
[![CI](https://github.com/lkking0423/StockInsight/actions/workflows/ci.yml/badge.svg)](https://github.com/lkking0423/StockInsight/actions/workflows/ci.yml)

StockInsight 是 A 股课程项目，支持模拟行情查询和真实财经新闻检索。React + Vite 负责展示，FastAPI 负责查询、清洗与存储。

- **场外资讯验收**：[校园网 IP（实测可用）](http://10.122.239.20:21773/?q=002594#intel) · [学校域名](http://bupt.ibyteai.com:21773/?q=002594#intel)
- **提交材料**：[单页报告](docs/StockInsight_Report.pdf) · [比亚迪清洗对照截图](docs/intel-comparison-002594.png)
- **备用公网演示**：<https://stock-insight-orcin.vercel.app/>
- **代码仓库**：<https://github.com/lkking0423/StockInsight>
- **后端 API 文档**：<https://stockinsight-api.onrender.com/docs>
- **交接文档**：[docs/HANDOFF.md](docs/HANDOFF.md)

2026 年 12 月 8 日复测，学校域名在当前网络超时，校园网 IP 可用。请连接校园网或 VPN。FastAPI 在 `21773` 同时托管页面、API 和报告。[课程服务器部署](docs/CLASS_SERVER.md)

## 课堂验收

1. 打开[比亚迪示例](http://10.122.239.20:21773/?q=002594#intel)。页面自动查询 `002594`，并展开一条有清洗变化的新闻。可核对源站标签、清洗后文本、发布时间和原文链接。
2. 点击「搜索资讯」，查看本次抓取、无效跳过、批内重复及新增入库。源站结果相同时，重复查询应显示「新增入库 0」。
3. 输入「量子通信」验证自由关键词检索，再切换「关键词相关性」和「最新发布」。搜索结果随源站更新。可直接检查 [JSON 接口](http://10.122.239.20:21773/api/v1/intel?q=002594)。

## 1. 项目概览

用户输入 6 位 A 股代码（也支持 `600519.SH`、`sh600519`），前端调用 `GET /api/stock/{code}`，后端从 mock 数据集中读取标的，返回最新价、涨跌幅、成交量、OHLC 和 90 个交易日的模拟收盘价，前端使用 Recharts 绘制面积折线图。

- **前端**：React 19、Vite 6、Recharts、Lucide Icons
- **后端**：Python 3.12/3.14、FastAPI、Pydantic、Uvicorn
- **数据**：行情为 10 只 A 股的确定性 Mock JSON。场外资讯来自东方财富公开新闻搜索，存入 SQLite。
- **测试**：pytest + Vitest
- **部署**：Vercel（前端）+ Render（后端），配置见 [render.yaml](render.yaml) 与 [frontend/vercel.json](frontend/vercel.json)；课程服务器单端口部署见 [docs/CLASS_SERVER.md](docs/CLASS_SERVER.md)

> **数据声明**：价格、涨跌幅、成交量与历史走势均为模拟行情。新闻保留来源媒体和原文链接，页面展示东财搜索返回的片段。

> 资讯采集仅使用东方财富公开新闻搜索，课程基座 API 用量为 0。

## 当前进度（两次作业）

| 阶段 | 内容 | 状态 |
| --- | --- | --- |
| 上节课 | Mock 行情查询、前后端分离、课程服务器单端口部署、1 页报告 | ✅ 已完成 |
| 上节课指导对齐 | 新增 `/api/v1` 契约、股票搜索、`MarketDataAdapter` 适配器层 | ✅ 已完成 |
| 本节课 CP1 | 东方财富真实新闻抓取，命令行输出 15 条含标题/时间/URL/原始正文 | ✅ 已完成 |
| 本节课 CP2 / CP3 | HTML 清洗、SQLite 去重入库、前端场外资讯 | ✅ 本地端到端验证通过 |

CP1 的说明与终端证据见 [docs/CP1.md](docs/CP1.md)。项目状态与服务器入口见 [docs/HANDOFF.md](docs/HANDOFF.md)。

## 2. 目录结构

```text
StockInsight/
├── backend/
│   ├── app/
│   │   ├── main.py          # FastAPI 应用、CORS、旧版 + v1 路由
│   │   ├── mock_data.py     # 10 只股票 + 确定性历史价格
│   │   ├── market_adapter.py# 行情适配器（当前 Mock，可换真实源）
│   │   ├── models.py        # Pydantic 响应契约
│   │   └── intel/
│   │       ├── eastmoney.py  # 东方财富公开新闻适配器
│   │       ├── cleaner.py    # 文本清洗与内容哈希
│   │       ├── store.py      # SQLite 原始、清洗与查询关联
│   │       └── routes.py     # 资讯检索与故障回退
│   ├── adapter.py           # CP1 命令行入口
│   ├── data/                # CP1 快照与本地 SQLite 数据
│   ├── tests/               # 行情、资讯与清洗去重测试
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── App.jsx          # 查询状态机与页面骨架
│   │   ├── lib/api.js       # fetch 封装、超时/错误处理
│   │   ├── lib/format.js    # 代码校验与数字格式化
│   │   └── components/      # 行情卡片、Recharts 图表、状态组件
│   ├── package.json
│   ├── vercel.json
│   └── .env.example
├── docs/
│   ├── CP1.md               # 本节课 CP1 交付说明
│   ├── cp1_output.txt       # CP1 终端输出证据
│   ├── StockInsight_Report.tex
│   └── StockInsight_Report.pdf
├── .github/workflows/ci.yml
├── render.yaml
└── README.md
```

## 3. 本地启动（Windows PowerShell）

前置要求：Node.js ≥ 20、Python ≥ 3.10。以下命令在项目根目录执行。

### 3.1 启动后端

```powershell
cd D:\AAA\StockInsight\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
```

如果 PowerShell 禁止执行激活脚本，可以不激活虚拟环境，直接使用其中的解释器：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

验证后端：

- 健康检查：<http://127.0.0.1:8000/api/health>
- 贵州茅台：<http://127.0.0.1:8000/api/stock/600519>
- 不存在的代码：<http://127.0.0.1:8000/api/stock/999999>（HTTP 404）
- 自动生成的接口文档：<http://127.0.0.1:8000/docs>

### 3.2 启动前端

另开一个终端：

```powershell
cd D:\AAA\StockInsight\frontend
npm install
Copy-Item .env.example .env
npm run dev
```

打开 <http://127.0.0.1:5173>。页面默认加载 `600519`，输入 `300750` 等代码后点击「查询行情」。

> 若终端提示 `npm.ps1 无法加载`，请把命令中的 `npm` 改成 `npm.cmd`，这是 Windows 执行策略问题，不是项目错误。

### 3.3 运行本节课 CP1（真实场外新闻）

在 `backend` 目录执行：

```powershell
.\.venv\Scripts\python.exe adapter.py 600519
```

输出会包含 15 条真实新闻的标题、发布时间、来源、原文链接和原始正文，并保存：

```text
backend/data/sample_raw_600519.json
backend/data/sample_raw_600519.jsonp
```

完整终端输出已保存为 [docs/cp1_output.txt](docs/cp1_output.txt)。

### 3.4 一条命令验证行情通信

后端启动后：

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/stock/600519 |
  Select-Object code, name, price, change_percent, volume
```

应输出 `600519 / 贵州茅台 / 1588 / 1.63 / 2845600`。前端打开浏览器开发者工具 → Network，点击查询后应看到 `stock/600519` 返回 `200`，响应头包含 `access-control-allow-origin: http://127.0.0.1:5173`。

## 4. API 设计

| 方法 | 路径 | 说明 | 状态码 |
| --- | --- | --- | --- |
| GET | `/api/health` | 健康检查（兼容旧版） | 200 |
| GET | `/api/stock/{code}` | 查询单只股票（兼容旧版） | 200 / 404 |
| GET | `/api/stocks` | 返回演示股票池 | 200 |
| GET | `/api/v1/health` | v1 健康检查 | 200 |
| GET | `/api/v1/stocks/search?q=茅台` | 按代码/中文名搜索 | 200 |
| GET | `/api/v1/stocks/{code}/quote` | v1 单股报价 | 200 / 404 |
| GET | `/api/v1/stocks/{code}/history?range=1M` | v1 历史收盘序列 | 200 / 404 |
| GET | `/api/v1/intel?q=600519` | 抓取新闻、清洗去重入库和返回资讯 | 200 / 422 / 502 |
| GET | `/docs` | Swagger UI | 200 |

> `/api/v1` 是上节课指导书建议的契约；旧的 `/api/stock/{code}` 保留给已经上线的前端，避免破坏课程服务器部署。

成功响应（节选）：

```json
{
  "code": "600519",
  "name": "贵州茅台",
  "exchange": "SH",
  "price": 1588.0,
  "change_percent": 1.63,
  "volume": 2845600,
  "history": [{ "date": "2026-11-30", "close": 1562.1 }],
  "is_mock": true,
  "data_source": "SIMULATED_DEMO_DATA",
  "disclaimer": "本接口返回的全部行情均为教学演示用模拟数据……"
}
```

未知代码返回：

```json
{
  "detail": {
    "error": "stock_not_found",
    "message": "未找到股票代码“999999”。本演示仅收录 10 只 A 股，请尝试 600519、300750 或 000001。",
    "code": "999999",
    "suggestions": ["600519", "300750", "000001"]
  }
}
```

## 5. 关键代码讲解

### 5.1 后端如何返回 Mock 数据

[mock_data.py](backend/app/mock_data.py) 中的 `MOCK_STOCKS` 是手工编写的演示数据；`_build_history()` 使用固定随机种子生成 90 个交易日的确定性走势，因此刷新页面不会出现完全不同的图形。`get_stock_payload()` 每次响应都会附带 `is_mock`、`data_source` 与免责声明。

[main.py](backend/app/main.py) 做了三件事：

1. 从 `ALLOWED_ORIGINS` 读取允许的前端域名，配置 CORS；
2. `normalize_code()` 把 `600519.SH`、`sh600519` 统一成 `600519`；
3. 找不到代码时抛出 `HTTPException(404, detail={...})`，而不是让前端拿到 500。

### 5.2 前端如何请求并展示

[api.js](frontend/src/lib/api.js) 从 `VITE_API_BASE_URL` 读取后端地址，默认是 `http://127.0.0.1:8000`。它区分三种失败：网络断开、HTTP 404、响应 JSON 不完整，并把后端的 `detail.message` 转成页面提示。

[App.jsx](frontend/src/App.jsx) 用 `idle → loading → success / error` 状态机控制页面；`AbortController` 会取消上一次请求，避免快速点击时旧结果覆盖新结果。输入不合法时在本地直接提示，不发送无意义请求。

### 5.3 行情图

[PriceChart.jsx](frontend/src/components/PriceChart.jsx) 用 Recharts 的 `AreaChart` 展示模拟收盘价，`1M / 3M` 按钮实际切换 30 / 90 个数据点。图表、卡片和工具栏中的每个按钮都有真实行为，没有占位按钮。

### 5.4 上节课指导对齐：v1 与适配器

[market_adapter.py](backend/app/market_adapter.py) 提供 `MarketDataAdapter` 接口，当前实现是 `MockMarketAdapter`。`main.py` 在保留旧 `/api/stock/{code}` 的同时增加 `/api/v1/stocks/search`、`/quote`、`/history`，因此旧前端不受影响，后续可以把 Mock 适配器替换成 AkShare/Tushare。

### 5.5 本节课 CP1：真实场外新闻

[adapter.py](backend/adapter.py) 调用 [eastmoney.py](backend/app/intel/eastmoney.py) 的东方财富新闻搜索接口，并把 CP1 命令行快照写入 `backend/data/sample_raw_600519.json` 和相应 JSONP。

### 5.6 本节课 CP2 / CP3：场外资讯

本地启动两端后，在页面顶部切换到「场外资讯」。输入 `600519`、`贵州茅台` 或 `量子通信`，点击「搜索资讯」，再在任意一条结果点击「查看原始文本」。也可直接请求 `GET /api/v1/intel?q=600519`。

接口最多抓取 15 条片段，并在同一事务保存原始和清洗文本，通过原文链接和清洗文本 SHA-256 哈希去重。数据库默认位于 `backend/data/intel.sqlite3`，可用 `STOCKINSIGHT_INTEL_DB` 指向可写的持久化目录。源站超时或返回异常时，接口可返回该查询的已入库记录，页面会标记；无记录则提示重试。

实时响应中的 `fetched_count = discarded_count + duplicate_count + count`。其中 `duplicate_count` 统计同一批内合并的记录，`inserted_count` 统计首次写入数据库的记录。前端按关键词相关性排序时，标题命中计 2 分、仅片段命中计 1 分，同分按发布时间排。

## 6. 测试

```powershell
# 后端：20 个测试
cd backend
.\.venv\Scripts\python.exe -m pytest

# 前端：6 个测试
cd ..\frontend
npm test

# 生产构建
npm run build
```

测试覆盖行情契约、CORS、CP1 JSONP、资讯清洗与重复写入、缺失字段、上游故障回退和空结果，以及前端请求与格式化。

## 7. 环境变量

| 位置 | 变量 | 默认值 | 用途 |
| --- | --- | --- | --- |
| backend | `ALLOWED_ORIGINS` | 本地 5173/4173 | 逗号分隔的 CORS 白名单 |
| backend | `ALLOWED_ORIGIN_REGEX` | `https://.*\.vercel\.app` | 允许 Vercel 预览域名 |
| frontend | `VITE_API_BASE_URL` | `http://127.0.0.1:8000` | 后端 API 根地址 |

复制 `backend/.env.example` 为 `backend/.env`、`frontend/.env.example` 为 `frontend/.env` 后修改；`.env` 不提交到 Git。

## 8. 部署

### 8.1 推送到 GitHub

项目目录已在本地完成 Git 初始化和首次提交。登录 GitHub 后创建空仓库 `StockInsight`，然后执行：

```powershell
cd D:\AAA\StockInsight
git remote add origin https://github.com/<你的用户名>/StockInsight.git
git push -u origin main
```

如果目录被重新复制且没有 `.git`，先执行 `git init -b main`、`git add .`、`git commit -m "feat: StockInsight full-stack demo"`，再绑定远程仓库。

### 8.2 后端部署到 Render

1. 在 Render 新建 **Web Service**，连接刚创建的仓库；
2. Root Directory 填 `backend`；
3. Build Command：`pip install -r requirements.txt`；
4. Start Command：`uvicorn app.main:app --host 0.0.0.0 --port $PORT`；
5. Health Check Path：`/api/health`；
6. 环境变量设置 `ALLOWED_ORIGINS=https://<你的前端域名>.vercel.app`，并保留 `ALLOWED_ORIGIN_REGEX=https://.*\.vercel\.app`；
7. 部署完成后访问 `https://<服务名>.onrender.com/api/health` 验证。

也可以直接使用仓库根目录的 [render.yaml](render.yaml) 创建 Blueprint。免费实例会休眠，首次唤醒可能需要约 50 秒。

### 8.3 前端部署到 Vercel

1. 在 Vercel 导入同一仓库；
2. **Root Directory** 选择 `frontend`，Framework Preset 选择 Vite；
3. Build Command：`npm run build`，Output Directory：`dist`；
4. 环境变量 `VITE_API_BASE_URL=https://<服务名>.onrender.com`；
5. 点击 Deploy。环境变量修改后需要重新部署；
6. 把 Vercel 域名填回 Render 的 `ALLOWED_ORIGINS`，确保 CORS 放行。

### 8.4 部署后验收

```powershell
Invoke-RestMethod https://<服务名>.onrender.com/api/health
```

浏览器打开 Vercel 地址，依次查询 `600519`、`300750`、`999999`，确认结果卡片、走势图、404 提示和 Network 面板均正常。

## 9. 验收清单

- [x] React 前端能够正常启动
- [x] FastAPI 后端能够正常启动
- [x] 后端 API 能够返回 JSON 数据
- [x] 前端可以输入股票代码并发送请求
- [x] 前端可以正确显示后端返回的数据
- [x] 无效股票代码能够正确处理
- [x] 浏览器 Network 中没有通信错误
- [x] GitHub 仓库已上传
- [x] 云端网页已上线
- [x] 课程服务器 `21773` 端口可访问
- [x] CP1 真实新闻抓取可打印至少 10 条记录
- [x] CP2 / CP3 真实新闻清洗、去重入库与前端对照
- [x] LaTeX 报告控制在一页以内

## 10. LaTeX 报告

报告源码为 [docs/StockInsight_Report.tex](docs/StockInsight_Report.tex)，编译产物为 [docs/StockInsight_Report.pdf](docs/StockInsight_Report.pdf)。本机使用 TeX Live 2026：

```powershell
cd D:\AAA\StockInsight\docs
D:\texlive\2026\bin\windows\xelatex.exe StockInsight_Report.tex
D:\texlive\2026\bin\windows\xelatex.exe StockInsight_Report.tex
```

连续编译两次以稳定目录与引用；最终 PDF 为 1 页 A4。

## 11. 已知限制

- 模拟行情覆盖 10 只股票。资讯查询支持自由关键词，覆盖范围与排序受东方财富分词和搜索结果影响。
- 资讯存储范围为搜索结果中返回的新闻片段，全文可通过原文链接阅读。
- 免费 Render 实例会冷启动，首次 API 请求可能较慢；
- 上节课指导书中的 K 线/成交量视觉是推荐方案，本项目当前仍使用 Recharts 面积折线图；
- 本项目用于课程演示，不构成投资建议。
