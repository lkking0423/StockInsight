# 本节作业 CP1：真实 A 股场外信息源接入

## 目标

按本节课指导书的 CP1 要求：

> 终端执行 `python adapter.py 600519`，成功打印出至少 10 条包含真实标题、发布时间、原文链接和原始正文的记录。

本项目已完成 CP1，暂不包含 CP2 的清洗/SQLite 去重和 CP3 的前端信息流。

## 实现

- 数据源：东方财富新闻搜索 `search-api-web.eastmoney.com`
- 适配器：`backend/app/intel/eastmoney.py`
- 命令行入口：`backend/adapter.py`
- 查询：`600519`
- 搜索词：`贵州茅台`（用中文名搜索，结果比单独搜索六位代码更聚焦）
- 返回条数：`15`
- 每条保留：
  - `title`
  - `published_at`
  - `source`
  - `url`
  - `raw_content`

## 运行命令

```powershell
cd D:\AAA\StockInsight\backend
.\.venv\Scripts\python.exe adapter.py 600519 --limit 15
```

服务器上：

```bash
cd ~/StockInsight/backend
.venv/bin/python adapter.py 600519 --limit 15
```

## 证据文件

- 本地终端输出：[docs/cp1_output.txt](cp1_output.txt)
- 课程服务器终端输出：[docs/cp1_server_output.txt](cp1_server_output.txt)
- 原始快照：[backend/data/sample_raw_600519.json](../backend/data/sample_raw_600519.json)
- 适配器：[backend/app/intel/eastmoney.py](../backend/app/intel/eastmoney.py)
- CLI：[backend/adapter.py](../backend/adapter.py)

课程服务器上实际执行结果：

```text
RAW_SAVED: /home/s2026111773/StockInsight/backend/data/sample_raw_600519.json
CP1_PASS: 15 real records
```

## 抓取样例

第一条记录：

```text
[01] 贵州茅台12月1日大宗交易成交3914.00万元
     发布时间: 2026-12-02 09:00:00
     来源: eastmoney_news / media_id=202612023945033796
     原文链接: http://finance.eastmoney.com/a/202612023945033796.html
     原始正文: 贵州茅台12月1日大宗交易平台出现一笔成交，成交量2.64万股，
               成交金额3914.00万元，大宗交易成交价为1481.06元……
```

终端末尾会打印：

```text
RAW_SAVED: .../backend/data/sample_raw_600519.json
CP1_PASS: 15 real records
```

## 当前边界

- CP1 保留原始文本，尚未做 HTML 清洗、免责声明剔除和 `sha256` 幂等去重；
- 尚未建 SQLite 表和 `/api/intel` 接口；
- 尚未在本节前端信息流中展示，CP2/CP3 继续完成。
