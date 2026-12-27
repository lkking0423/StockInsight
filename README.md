# StockInsight · A-Share Terminal

[![Course Server](https://img.shields.io/badge/Course_Server-21773-42f0b2?style=flat-square)](http://bupt.ibyteai.com:21773/)
[![CI](https://github.com/lkking0423/StockInsight/actions/workflows/ci.yml/badge.svg)](https://github.com/lkking0423/StockInsight/actions/workflows/ci.yml)

StockInsight 是基于 React、FastAPI 和 SQLite 的沪深行情与新闻看板。

## 第五次作业 · 从多模态决策到低换手选股

[研究报告 · 7 页](docs/StockInsight_Report_5.pdf) · [项目复盘 · 2 页](docs/Review_5.pdf) · [校园回测](http://bupt.ibyteai.com:21773/?q=002594#backtest) · [校园选股实验](http://bupt.ibyteai.com:21773/research.html#521) · [备用 IP](http://10.122.239.20:21773/?q=002594#backtest)

若校园网不可用，可以下载 5.1、5.2、5.2.1 目录中的 index.html，用浏览器直接打开，不需要启动服务。前两项与后两项使用不同区间及资金预算，收益不能跨表直接归因。

| 实验 | 研究范围 | 核心结果 |
|---|---|---|
| [5.0 决策与回放](research/step5/README.md) | 27 股、99 日，新闻与行情投票 | 组合 −0.87%，平均仓位 8.99%。比亚迪 9 月 24 日信号在下个交易日开盘成交 |
| [5.1 净盈利标签](research/step51/README.md) | 同期重训与退出规则对照 | 组合 −0.78%，每百万元少亏约 962 元，其中约 950 元来自摩擦下降 |
| [5.2 横截面排序](research/step52/README.md) | 116 股，2024 年起按季验证 | 日均 Rank IC 0.0376。预定起点的十股全换累计 51.76% |
| [5.2.1 行业与换手](research/step521/README.md) | 固定原评分改变持股规则，另训行业模型 | 十股缓冲累计 94.62%，最大回撤 23.93%。行业新模型缓冲累计 24.95% |

回测选择比亚迪可追踪买入、止损与观望。选股实验支持切换三份报告和导出净值。预定起点的历史模拟存在选样、复权和重复使用历史的限制。跨起点比较和匹配随机实验见各目录。所有展示都可直接读取冻结数据，重训不是启动服务的前提。

**第四次作业**　[智能研判 · 校园网或 VPN](http://10.122.239.20:21773/?q=002594#fusion) · [一页论文](docs/StockInsight_Report_4.pdf) · [比亚迪综合分析](docs/Fusion_002594.md) · [训练与复现](research/fusion/README.md)

选择「智能研判」，切换 27 只深市股票，核对截至 2026-12-18 15:00 的新闻证据、盘面指标、KiT 路径和 LightGBM 评分。切换路径日期、查看屏蔽文本前后的评分差，或在滚动验证表切换逻辑回归。点击「下载个股报告」保存自动生成的分析说明。

2,673 个带标签样本中有 2,290 个含近期文本。三轮合计 1,215 次样本外预测。加入文本后 LightGBM 的 AUC 从 0.502 降至 0.475，逻辑回归从 0.546 降至 0.536。实验没有显示稳定的预测增益，模型评分未经校准。研判使用历史快照，行情和资讯保留在线查询。

![比亚迪综合研判与滚动验证](docs/fusion-dashboard.png)

**第三次作业**　[学校服务器 · 校园网或 VPN](http://10.122.239.20:21773/)　[学校域名](http://bupt.ibyteai.com:21773/)　[接口文档](http://10.122.239.20:21773/docs)　[代码](https://github.com/lkking0423/StockInsight)

![比亚迪日 K、均线、成交量与 MACD](docs/market-dashboard.png)

### 课堂验收

1. 首页默认显示比亚迪（002594）。移动十字光标核对同一天的开高低收、MA5/10/20、成交量及 MACD。滚轮缩放，拖动回看。切换 1 月、3 月、6 月、1 年（约 22、66、132、250 个交易日）。
2. 点击「分时」核对最近交易日的分钟成交量。切回日 K，将副图从 MACD 换到 RSI。点击「放量」切换金色标记，点击右上角展开全屏，按 Esc 退出。
3. 输入 `600519.SH` 或选择常用股名称。点击星标保存到本机自选。右栏对比同一收盘区间内个股和沪深 300 的价格变化。点击「查看个股资讯」切到第二次作业的新闻对照。
4. [日线 JSON](http://10.122.239.20:21773/api/v1/market/002594?period=day&limit=2) · [分时 JSON](http://10.122.239.20:21773/api/v1/market/002594?period=minute) · [分时截图](docs/market-minute.png) · [手机截图](docs/market-mobile.png)

**第二次作业**　[场外资讯](http://10.122.239.20:21773/?q=002594#intel) · [一页报告](docs/StockInsight_Report.pdf) · [原始与清洗文本](docs/intel-comparison-002594.png) · [CP1](docs/CP1.md)

[部署说明](docs/CLASS_SERVER.md) · [交接记录](docs/HANDOFF.md)。学校域名在部分网络上超时，备用 IP 为 `10.122.239.20`，Web 端口为 `21773`。

## 1. 数据与方法

- [腾讯财经适配器](backend/app/market/tencent.py)读取沪深 A 股日线 OHLCV 和最近交易日分钟价。分时对累计成交手数求一阶差分，保留 09:30–11:30 与 13:00–15:00，过滤盘后数据。时间以北京为准。行情和新闻均不消耗课程基座 API 配额。
- [行情接口](backend/app/market/routes.py)按代码和周期在 SQLite 保存最新快照，每次请求复用 60 秒内的记录。可点击刷新按钮重新查询。响应包含采集时间、数据源和状态。上游失败时标出历史缓存，首次查询无缓存则返回 502。前端拒绝模拟行情。
- [特征计算](backend/app/market/features.py)从最多 600 根日线递推，计算完再截取请求区间。MA 使用含当日的简单均值。DIF 为 EMA12 减 EMA26，DEA 为 DIF 的 EMA9，MACD 柱为两者之差的两倍。EMA 以首个观测值初始化。RSI14 用 Wilder 平滑，波动率为最近 20 个日收益的总体标准差。样本不足时窗口指标为 null。
- 当日量除以前 20 个交易日的均量，收盘后达到 2 倍时标记。同期比较只保留双方均已收盘的共同日期，各自以首日收盘价归一化。未收盘日线标记 `complete=false`，图中相应指标为暂定值。
- 2026-12-12 抽查比亚迪 12 月 11 日数据，242 个分时点成交量合计 332,167 手，末价 73.36 元，两项均与当日日线一致。示例为历史截面，行情随源站更新。

## 2. 目录结构

```text
StockInsight/
├── backend/
│   ├── app/
│   │   ├── main.py          # FastAPI 应用、CORS、旧版 + v1 路由
│   │   ├── mock_data.py     # 10 只股票 + 确定性历史价格
│   │   ├── market_adapter.py# 旧版模拟适配器
│   │   ├── market/          # 真实行情、特征计算与快照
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
│   │   └── components/      # Lightweight Charts、行情与新闻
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
- 贵州茅台：<http://127.0.0.1:8000/api/v1/market/600519>
- 不存在的代码：<http://127.0.0.1:8000/api/v1/market/999999>（HTTP 422）
- 自动生成的接口文档：<http://127.0.0.1:8000/docs>

### 3.2 启动前端

另开一个终端：

```powershell
cd D:\AAA\StockInsight\frontend
npm install
Copy-Item .env.example .env
npm run dev
```

打开 <http://127.0.0.1:5173>。页面默认加载 `002594`，输入 `300750` 后按回车。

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
Invoke-RestMethod http://127.0.0.1:8000/api/v1/market/600519 |
  Select-Object code, name, data_source, fetched_at, is_mock
```

## 4. API 设计

| 方法 | 路径 | 说明 | 状态码 |
| --- | --- | --- | --- |
| GET | `/api/v1/market/{code}?period=day&limit=300` | 真实日线和指标，limit 为 1 至 600 | 200 / 422 / 502 |
| GET | `/api/v1/market/{code}?period=minute` | 最近交易日分钟价格与增量成交量 | 200 / 422 / 502 |
| GET | `/api/v1/intel?q=600519` | 真实新闻、清洗与去重 | 200 / 422 / 502 |
| GET | `/api/health`、`/api/v1/health` | 服务状态，mixed 表示同时保留旧模拟接口 | 200 |
| GET | `/docs` | Swagger UI | 200 |

第一次作业的 `/api/stock/{code}`、`/api/stocks` 和 `/api/v1/stocks/...` 仅用于模拟数据兼容测试。

## 5. 前端与场外新闻

[StockDashboard.jsx](frontend/src/components/StockDashboard.jsx) 按代码和周期加载数据并取消过时请求。[PriceChart.jsx](frontend/src/components/PriceChart.jsx) 使用 TradingView Lightweight Charts 的共享时间轴绘制价格、成交量及指标。区间对比按选定的交易日数量计算，拖动主图只改变视口。

### 5.1 第二次作业 CP1：真实场外新闻

[adapter.py](backend/adapter.py) 调用 [eastmoney.py](backend/app/intel/eastmoney.py) 的东方财富新闻搜索接口，并把 CP1 命令行快照写入 `backend/data/sample_raw_600519.json` 和相应 JSONP。

### 5.2 第二次作业 CP2 / CP3：场外资讯

本地启动两端后，在页面顶部切换到「场外资讯」。输入 `600519`、`贵州茅台` 或 `量子通信`，点击「搜索资讯」，再在任意一条结果点击「查看原始文本」。也可直接请求 `GET /api/v1/intel?q=600519`。

接口最多抓取 15 条片段，并在同一事务保存原始和清洗文本，通过原文链接和清洗文本 SHA-256 哈希去重。数据库默认位于 `backend/data/intel.sqlite3`，可用 `STOCKINSIGHT_INTEL_DB` 指向可写的持久化目录。源站超时或返回异常时，接口可返回该查询的已入库记录，页面会标记；无记录则提示重试。

实时响应中的 `fetched_count = discarded_count + duplicate_count + count`。其中 `duplicate_count` 统计同一批内合并的记录，`inserted_count` 统计首次写入数据库的记录。前端按关键词相关性排序时，标题命中计 2 分、仅片段命中计 1 分，同分按发布时间排。

## 6. 测试

```powershell
# 后端：25 个测试
cd backend
.\.venv\Scripts\python.exe -m pytest

# 前端：10 个测试
cd ..\frontend
npm test

# 生产构建
npm run build
```

测试覆盖行情契约、CORS、CP1 JSONP、资讯清洗与重复写入、缺失字段、上游故障回退和空结果，以及前端请求与格式化。

## 7. 环境变量

| 位置 | 变量 | 默认值 | 用途 |
| --- | --- | --- | --- |
| backend | `STOCKINSIGHT_MARKET_DB` | backend/data/market.sqlite3 | 行情快照 |
| backend | `ALLOWED_ORIGINS` | 本地 5173/4173 | 逗号分隔的 CORS 白名单 |
| backend | `ALLOWED_ORIGIN_REGEX` | `https://.*\.vercel\.app` | 允许 Vercel 预览域名 |
| frontend | `VITE_API_BASE_URL` | 开发环境 `http://127.0.0.1:8000`，生产环境同源 | 后端 API 根地址 |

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

浏览器打开 Vercel 地址，依次查询 `600519`、`300750`、`999999`，确认结果卡片、走势图、422 提示和 Network 面板均正常。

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

行情按需查询，可能延迟，只支持沪深 A 股代码和沪深 300（000300）。名称搜索限常用股。日线不复权，分红、拆股和送转会造成价格跳变，区间表现未计入股息和交易成本。SQLite 保留每个周期的最新快照，分时没有跨日归档。新闻为东方财富返回的摘要。项目仅供教学，不构成投资建议。
