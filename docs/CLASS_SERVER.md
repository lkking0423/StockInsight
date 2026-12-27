# 课程服务器部署（单端口）

课程服务器只分配一个 Web 端口，因此本版本采用：

```text
浏览器
  └── http://bupt.ibyteai.com:21773/
        ├── /             React 构建产物（backend/static）
        └── /api/...      FastAPI 接口
```

前端和后端同源，不需要 CORS，也不依赖 Vercel/Render。

## 已验证信息

- SSH 端口：`20002`
- 服务器 IP：`10.122.239.20`（建议优先使用主机名 `bupt.ibyteai.com`）
- 登录用户名：`s<完整学号>`（实际是小写 `s`）
- 应用端口：`2 + 学号后四位`
- 本项目当前示例：学号后四位 `1773`，应用端口 `21773`
- 服务器：Ubuntu，Python 3.14（`/opt/miniconda3/bin/python`），Node 20，npm 10，Git 2.34
- 当前部署地址：`http://bupt.ibyteai.com:21773/`
- IP 备用地址：`http://10.122.239.20:21773/`
- 线上版本以部署后首页、实验页和 PDF 的实际内容核验为准。健康检查中的 5.0.0 是交易 API 的版本

> 主机名 DNS 在部分网络会漂移；若 `bupt.ibyteai.com` 超时，直接用 IP `10.122.239.20`。SSH 主机名偶尔卡 banner 时也用 IP，端口不变。

## 1. 登录服务器

在 PowerShell 中：

```powershell
ssh -p 20002 s<完整学号>@bupt.ibyteai.com
```

如果主机名暂时不可用，再用 IP 备用：

```powershell
ssh -p 20002 s<完整学号>@10.122.239.20
```

密码使用老师确认的规则。不要把密码写进仓库或 README。

## 2. 获取代码

首次部署：

```bash
cd ~
git clone https://github.com/lkking0423/StockInsight.git
cd StockInsight
```

以后更新：

```bash
cd ~/StockInsight
git pull origin main
```

## 3. 构建前端到后端静态目录

```bash
cd ~/StockInsight/frontend
npm ci
VITE_API_BASE_URL=/ npm run build:server
cp ../docs/StockInsight_Report.pdf ../docs/StockInsight_Report_4.pdf ../docs/StockInsight_Report_5.pdf ../docs/Review_5.pdf ../backend/static/
```

`build:server` 会把产物写入：

```text
backend/static/
```

前端请求会变成相对路径：

```text
/api/v1/market/600519
```

## 4. 安装后端依赖

系统自带的 `python3` 是 3.10，且没有安装 `python3-venv`，因此使用服务器已有的 Conda Python 3.14：

```bash
cd ~/StockInsight/backend
rm -rf .venv
/opt/miniconda3/bin/python -m venv .venv
.venv/bin/python -m pip install --no-cache-dir -r requirements.txt
```

不需要 `sudo`，也不需要修改系统 Python。

## 5. 启动服务

```bash
cd ~/StockInsight/backend
nohup .venv/bin/python -m uvicorn app.main:app \
  --host 0.0.0.0 --port 21773 \
  > ~/stockinsight.log 2>&1 &
```

服务器上已经放置了一个重启脚本 `~/start_stockinsight.sh`，以后只需要：

```bash
~/start_stockinsight.sh
```

查看日志：

```bash
tail -f ~/stockinsight.log
```

看到类似下面内容即启动成功：

```text
Uvicorn running on http://0.0.0.0:21773
```

## 6. 验证

在服务器本机：

```bash
curl http://127.0.0.1:21773/api/health
curl -fsS 'http://127.0.0.1:21773/api/v1/market/002594?period=day&limit=1'
curl -fsS 'http://127.0.0.1:21773/api/v1/market/002594?period=minute&limit=1'
curl -fsS -o /dev/null http://127.0.0.1:21773/
curl -fsS 'http://127.0.0.1:21773/api/v1/intel?q=002594'
curl -fsS -o /dev/null http://127.0.0.1:21773/StockInsight_Report.pdf
```

浏览器从校园网/VPN 访问：

```text
http://bupt.ibyteai.com:21773/
```

依次测试：

- 默认 `002594` 显示比亚迪日 K、成交量、MA 和 MACD，切至分时查看分钟量价。
- 输入 `300750` 显示宁德时代；
- 输入 `999999` 显示代码格式提示（422）。
- 浏览器 Network 中请求为 `http://bupt.ibyteai.com:21773/api/v1/market/...`，状态 200。
- 打开 [场外资讯验收页](http://10.122.239.20:21773/?q=002594#intel)，确认比亚迪的原始／清洗对照自动展开，并复查重复搜索的新增入库数。[学校域名](http://bupt.ibyteai.com:21773/?q=002594#intel)

### CP1 真实新闻抓取

新增的 CP1 适配器需要 `httpx`，拉取代码后重新安装依赖：

```bash
cd ~/StockInsight
git pull origin main
cd backend
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python adapter.py 600519
```

成功时最后一行是：

```text
CP1_PASS: 15 real records
```

原始快照写入：

```text
~/StockInsight/backend/data/sample_raw_600519.json
```

## 7. 更新代码后重启

```bash
cd ~/StockInsight
git pull origin main
cd frontend
npm ci
VITE_API_BASE_URL=/ npm run build:server
cp ../docs/StockInsight_Report.pdf ../docs/StockInsight_Report_4.pdf ../docs/StockInsight_Report_5.pdf ../docs/Review_5.pdf ../backend/static/
~/start_stockinsight.sh
```

## 8. 排错

### 端口被占用

```bash
ss -ltnp | grep 21773
```

### 页面 404，但 `/api/health` 正常

通常是还没有构建 `backend/static`，或者构建后在启动前没有重启服务：

```bash
ls backend/static
```

### 服务器本机能访问，外部访问不了

可能是防火墙/安全组没有放行 `21773`，需要联系老师或管理员。

### Python 3.14 安装依赖失败

先确认 pip 可用：

```bash
python3 -m pip --version
```

如果某个二进制依赖没有 Python 3.14 的 wheel，可以改用服务器上的 Conda 创建 Python 3.12 环境，或联系老师提供可用版本。


## 5.2.1 发布核验

单端口继续提供 5.0 交易 API。前端生产构建默认同源，构建时读取仓库内的三份独立实验和四份课程 PDF。仅需前端构建，不在学校服务器训练模型。不要只检查 API 版本。

- /?q=002594#backtest 应显示个股推演、27 股组合及选股实验入口。
- /research.html#51、#52、#521 应分别展示成交目标、横截面排名和行业与换手。直接访问 /study-521.html 也可独立使用。
- /StockInsight_Report_5.pdf 应为 7 页，/Review_5.pdf 应为 2 页，使用 sha256sum 与本地 docs 目录核对。
- GitHub 的 research/step51、step52、step521 目录内各自保留可下载的离线 index.html。
