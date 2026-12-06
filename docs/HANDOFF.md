# StockInsight 交接说明

更新时间：2026-12-06  
项目目录：`D:\AAA\StockInsight`  
仓库：<https://github.com/lkking0423/StockInsight>

## 1. 当前结论

| 阶段 | 状态 |
|---|---|
| 上节课：React + FastAPI Mock 行情、Vercel/Render、课程服务器单端口 | ✅ 已完成 |
| 上节课指导对齐：`/api/v1` 契约、股票搜索、`MarketDataAdapter` | ✅ 已完成 |
| 本节课 CP1：东方财富真实场外新闻抓取，命令行输出 15 条 | ✅ 已完成 |
| 本节课 CP2：HTML 清洗、SQLite 去重入库 | ⏳ 未开始 |
| 本节课 CP3：`/api/intel`、前端信息流展示 | ⏳ 未开始 |

CP1 详细说明和证据：[docs/CP1.md](CP1.md)。

## 2. 在线地址

课程服务器（校园网/VPN）：

```text
http://10.122.239.20:21773/
```

主机名：

```text
http://bupt.ibyteai.com:21773/
```

> 当前这台机器访问主机名会出现 DNS 异常，IP `10.122.239.20` 实测稳定可用；部分校园网络可能相反。两个地址都保留。

- API 文档：`http://10.122.239.20:21773/docs`
- 报告 PDF：`http://10.122.239.20:21773/StockInsight_Report.pdf`
- 备用公网 Vercel：<https://stock-insight-orcin.vercel.app/>（当前从本机访问返回 403，未复核）
- Render API：<https://stockinsight-api.onrender.com/docs>

## 3. 服务器与部署

| 项目 | 值 |
|---|---|
| SSH 主机 | `10.122.239.20` |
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
ssh -p 20002 s2026111773@10.122.239.20
~/start_stockinsight.sh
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
~/start_stockinsight.sh
```

## 4. 当前代码结构

```text
backend/
├── app/
│   ├── main.py              # FastAPI、/api、/api/v1、静态前端
│   ├── mock_data.py         # 10 只股票的 Mock 行情
│   ├── intel/
│   │   └── eastmoney.py     # CP1 东方财富真实新闻适配器
│   └── ...
├── adapter.py               # CP1 命令行入口
├── data/
│   ├── sample_raw_600519.json
│   └── sample_raw_600519.jsonp
└── tests/                   # 17 个后端测试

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

CP1 只保留原始文本，**没有** HTML 清洗、免责声明剔除、SQLite 去重入库和前端展示。

## 6. CP2 / CP3 待办

### CP2

1. `backend/app/intel/cleaner.py`
   - 去 HTML 标签、空白折叠；
   - 去免责声明、编辑署名、推荐阅读；
   - 生成 `clean_content`；
   - `sha256` 内容哈希用于幂等去重。
2. SQLite
   - `raw_intel` 表保存原始 `raw_content`；
   - `clean_intel` 表保存 `clean_content`；
   - `content_hash UNIQUE`；
   - 增加抓取时间、发布时间、来源、URL。
3. 测试
   - 清洗前后对照；
   - 重复内容只入库一次；
   - 缺少标题/URL/时间的记录处理。

### CP3

1. FastAPI 增加 `/api/intel` 或 `/api/v1/intel`；
2. 前端增加“资讯/情报”信息流；
3. 显示标题、来源、时间、清洗后摘要、原文链接；
4. 保留“原始文本/清洗后文本”对照，满足课程验收；
5. 加入加载态、空态和错误提示。

## 7. 已知问题与风险

- 课程服务器 IP 近期变更过：旧 `.244.107` 已不可用，当前 `.239.20` 可用；主机名在部分网络 DNS 异常。
- Vercel 公网页当前本机访问返回 **403**，未复核；课程验收优先使用课程服务器。
- 服务器上的 Git 检出可能落后于 GitHub 的 docs 提交；代码以 `backend/app` 为准。
- `build:server` 会清空 `backend/static`，重新构建后需要重新上传 `StockInsight_Report.pdf`。
- 运行 `adapter.py` 会改写 `backend/data/sample_raw_600519.json/jsonp`，这是预期的抓取快照更新。
- 行情仍是 Mock；CP1 的新闻是真实公开数据，但尚未清洗/去重/入库。
- 免费 Render 实例会冷启动；Render 不是当前课程服务器主部署。

## 8. 验收状态

- 后端测试：`17 passed`
- 前端测试：`6 passed`
- CP1 命令行：`CP1_PASS: 15 real records`
- 课程服务器：`/api/health` 返回 200
- 报告：A4 单页，姓名/学号已填写

交接时请优先确认：

1. `.239.20:21773` 是否可访问；
2. 服务器上 `~/start_stockinsight.sh` 是否存在；
3. `python adapter.py 600519` 是否仍返回至少 10 条；
4. 最新报告 PDF 是否已上传到 `backend/static/StockInsight_Report.pdf`。
