# 作业五 · 从收盘决策到成交账本

[校园服务器](http://10.122.239.20:21773/?q=002594#backtest) · [论文](../../docs/StockInsight_Report_5.pdf) · [两页复盘](../../docs/Review_5.pdf) · [逐笔账本](trades.csv) · [逐股比较](comparison.csv) · [日净值](curve.csv) · [统计检验](audit.json)

## 如何复现

在仓库根目录执行。实测 Python 3.12、FastAPI 0.165.0、Pydantic 2.14.4、Uvicorn 0.55.0、pytest 8.4.2 和 httpx 0.29.0。开发依赖沿用后端，前端依赖由 package-lock.json 锁定。无需模型密钥、网络行情、CUDA 或原始新闻库。环境变量配置示例在 backend/.env.example。

~~~powershell
python -m venv backend/.venv
backend/.venv/Scripts/python.exe -m pip install -r backend/requirements-dev.txt
backend/.venv/Scripts/python.exe research/step5/reproduce.py
~~~

Linux 下将 Scripts 改为 bin。第三条命令先核对输入哈希，测试时间与交易约束，再计算所有策略、另做滑点实验和分块抽样，最后核对净值、回撤、账本及前端数据。它会原地重建本目录下的汇总 CSV、JSON 和 frontend/src/lib/study.json。只运行回放时不必执行训练。组合页读取预先生成的数据，个股页实时调用同一套 Python 逻辑。

在 backend 目录启动服务。另一个终端在 frontend 目录依次运行 npm ci 和 npm run dev，打开 http://localhost:5173/?q=002594#backtest 。生产构建见 [单端口部署](../../docs/CLASS_SERVER.md)。

~~~powershell
.venv/Scripts/python.exe -m uvicorn app.main:app --port 8000
~~~

编译 PDF 时，在 docs 目录用 XeLaTeX 对 StockInsight_Report_5.tex 和 Review_5.tex 各编译两次。二者共用 step5-layout.tex，论文直接读取 curve.csv 绘图。

## 复核路线

1. 访问 [股票池与日期](http://10.122.239.20:21773/api/v1/backtest)，默认选择比亚迪。9 月 24 日收盘共识 0.476，9 月 28 日才买入 4,800 股。点击账本日期回到信号日。10 月 22 日收盘止损，23 日成交。10 月 29 日命中三例皆跌，30 日命中负向公告。
2. GET /api/v1/backtest/002594 返回逐日 order、tx、evidence 和账户。order 为当日收盘指令，tx 为前一交易日指令在本日开盘的执行结果。末日不再模拟下一次成交。order.action 是 BUY、SELL、HOLD。asOf、target、stopLoss、takeProfit、evidenceIds、caseIds、ruleId 和 reason 可定位依据。持仓中的 HOLD 维持股数，未要求每日再平衡。
3. 可选 start、end 为池内日期，首日必须早于末日。缩短区间时从空仓重开，历史模型、月初权重和记忆保留。threshold、cap、profit、loss 分别采用小数，默认 0.25、0.60、0.08、0.04。slip 为每边基点数，默认 10。修改参数只属于探索。组合页的 27 个等本金账户始终使用默认参数。
4. 模式 kit 只取两倍路径上涨占比减一，按固定仓位上限。swarm 取固定信誉投票及动态预算。review 加入静态风险复核。full 再启用月初更新的信誉与历史情景。free 只在离线检验时使用，去掉全部费用及滑点并重新撮合。各对照之间有多项机制同时变化，不可将差异归因给单个模型。
5. [统计汇总](summary.json) 保留每组的成本、收盘持仓比例均值、胜场、收益、回撤、行动计数和最大回撤段贡献。trades.csv 仅含完整策略实际进入开盘处理的委托。价格为教学用前复权近似价，成交价已计滑点，现金只另扣显性费用。胜率只计平仓净损益大于零的交易。

## 数据与模型版本

- [作业四](../fusion/README.md) 贡献金融 BERT 标题情感、以 91000 加序号为种子的历史 KiT 输入快照和量价特征。未使用 12 月 18 日重新拟合的最终评分回填历史。KiT 的四条路径不是独立实盘观测。
- [4.1](../cpu41/README.md) 的 timed / LGB / plus_ann / up5 来自 116 股池、随机种子 41 的季度样本外评分。七至九月和十至十二月使用的训练标签最晚分别为 6 月 30 日、9 月 30 日。与 4.0 按代码和日期一对一合并，交易池 27 股，共 99 个交易日。4.1 同一只股票的开盘和收盘取同一来源。4.0 技术指标使用其自身的历史复权快照，两版复权口径可能有差别。
- backend/data/step5.json.gz 是重放起点。它含每日开收盘、沪深 300、允许的特征和 2,469 条标题关联，不含目标值和未来收益。完整原始网页、训练权重和密钥均未打包。可选的 freeze.py 需已有 4.1 本地 raw 与 data 缓存并安装对应依赖，在仓库根目录执行 python research/step5/freeze.py 路径到cpu41。历史检索会变化，日后联网重抓不能保证一致。不要用重抓数据覆盖交付版后仍沿用原结论。
- time 是精确至分钟或秒的发布时间代理，collectedUtc 为实际采集时间。只按当日 15:00 前七天可见的标题检索，分钟取最后一秒，日期不明细者排除。凌晨、休市及盘后由交易日历决定首次可见收盘。历史数据系事后整理，存在下架、漏报和修订。4.0 情绪与 4.1 检索来自两个独立语料，前三条是终审依据，不能用于倒推全部情绪。
- 回放不访问网络。规则 CN-SIM-01 仅是本次教学模拟的固定版本，非交易所真实订单系统。10% / 20% 价格限制近似到分，异常开盘拒单后当日收盘重新决策。交易窗口均为有效交易日，未覆盖特殊处理、实际排队成交、停复牌、分红送转及现金利息。第一个交易日仅估值和决策，同股基准从第二日开始尝试满仓，指数为归一价格指数。
- 同股查询先过滤时间，再按时效、是否公告、情绪同向和明确事件方向排序。历史情景按本股波动、五日收益、情绪和评分的尺度化距离排序。完整策略仅在每月首日之前更新信誉和已满五日的情景。相似结果可重叠。这里使用本地结构化检索和规则生成理由，无在线生成式模型或独立训练的 24 个模型。
- 配对抽样种子 500，长度 5 日及 10 日，循环取连续日收益，重复 5,000 次。事后按全期平均仓位缩放的持有组合只用于归因。结果属于已观察时期内的历史研究，并非未来盲测。

## 核心代码

[角色、统计及检索](../../backend/app/strategy.py) · [撮合与路由](../../backend/app/backtest.py) · [回放界面](../../frontend/src/components/Lab.jsx) · [测试](../../backend/tests/test_step5.py) · [组合比较](evaluate.py) · [配对抽样](audit.py)
