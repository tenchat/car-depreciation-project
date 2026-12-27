# 燃油车与新能源车二手保值率衰减曲线对比数据分析项目设计与实现

[![Python 3.12+](https://img.shields.io/badge/Python-3.12+-1E40AF.svg)](https://www.python.org/)
[![Live Site](https://img.shields.io/badge/Live_Demo-carlab.zhong2.fun-0D9488.svg)](https://carlab.zhong2.fun/)
[![SQLite](https://img.shields.io/badge/Dataset-15%2C697_Raw_%2F_13%2C775_Clean-6D28D9.svg)](./data/)

> **在线访问**：https://carlab.zhong2.fun/ （含 5 标签页科研分析看板与浏览器内真运行 Python 代码实验室）

重庆大学经济与工商管理学院《Python 数据分析》课程综合项目（指导教师：李勇 教授）。

## 项目亮点

- **真实大规模分层爬虫**：合规分层采集 **15,697 条**在售二手车挂牌记录（覆盖 1–8 年车龄 × 燃油 / 混动插混 / 纯电）与 **1,711 条**官方新车指导价目录，全部入库 SQLite（`data/used_cars.db`）并同步导出 CSV。
- **高纯度五步清洗与建模**：剔除事故修复车、官方指导价对齐（目录直匹配率 `92.8%`）与分组 IQR 去离群，形成 **13,775 条**分析终样；完成 SciPy 非线性指数衰减拟合（纯电 $R^2 = 0.987$，半衰期 `2.64` 年）、Welch $t$ 检验（$t = 35.22,\ p < 0.001$）、双因素 ANOVA、HC3-OLS 稳健回归（$R^2 = 0.6056$）与随机森林 5 折交叉验证（$R^2 = 0.7807$，`MAE = 7.35 pp`）。
- **科研风 5 标签页全栈分析平台（`web/static/index.html`）**：内置本地 KaTeX 公式排版与 ECharts 5 交互图表，支持衰减曲线实验室、统计与二维热力曲面、双品牌 SQLite 实证曲线 PK、TCO 成本拐点模拟器与全库在线检索；同时兼容 **Flask 后端实查** 与 **GitHub Pages 静态零后端托管**。
- **浏览器内真运行 Python 全流程代码实验室（`web/static/lab.html`）**：基于 Pyodide WebAssembly + CodeMirror 5 + 虚拟文件系统浏览器，自动挂载真实样本数据集，免安装环境即可在网页中一键运行「01 爬虫与入库 → 02 清洗与特征 → 03 衰减拟合 → 04 检验与归因 → 05 热力与 TCO 决策 → 06 结果导出」全流程 11 段 Python 代码并实时输出 Matplotlib 图表与可下载虚拟文件。
- **出版级图件与 XeLaTeX 实验报告**：包含 8 张 300 DPI Matplotlib 科研图件、3 个 PyEcharts 交互网页以及严格符合重庆大学经管学院版芯与纯黑白三线表规范的 15 页 XeLaTeX 实验报告（`report/experiment_report.tex` 与编译版 PDF）。

## 项目结构

```text
car-depreciation-project/
├── index.html                  # GitHub Pages 静态入口（跳转至分析看板 / 代码实验室）
├── crawler/
│   ├── schema.sql              # SQLite 三表结构与复合索引定义
│   └── crawl_all.py            # 两阶段分层并发网络爬虫（15,697 条实采）
├── data/
│   ├── used_cars.db            # SQLite 主数据库
│   ├── raw_used_cars.csv       # 原始挂牌数据归档
│   ├── clean_used_cars.csv     # 13,775 条清洗特征终样
│   ├── catalog_msrp.csv        # 1,711 条官方新车指导价目录
│   └── analysis_results.json   # 统计建模与拟合结果真相源
├── analysis/
│   ├── clean_and_feature.py    # 五步清洗漏斗、官方指导价对齐与分组 IQR 过滤
│   ├── modeling_and_stats.py   # 指数衰减拟合、假设检验、ANOVA、HC3-OLS 与随机森林
│   ├── generate_charts.py      # 8 张 300 DPI Matplotlib 科研图表生成
│   └── generate_pyecharts.py   # 3 个独立 PyEcharts 交互图表导出
├── figures/                    # 300 DPI 静态图表、PyEcharts 网页与 Web 实测截图
├── web/
│   ├── app.py                  # Flask REST API 后端（SQLite 实时分页与双品牌对比）
│   ├── prepare_lab_assets.py   # 实验室数据快照与静态回退生成脚本
│   └── static/
│       ├── index.html          # 5 标签页科研风分析看板
│       ├── lab.html            # Pyodide 在线全流程 Python 代码实验室
│       ├── lab-data.js         # 6 阶段 11 段可交互执行代码分册
│       ├── assets/             # 本地 ECharts 5 / KaTeX / CodeMirror 5 资源
│       └── data/               # 实验室自动挂载真实数据快照与静态回退 JSON
└── report/
    ├── generate_latex_report.py
    ├── experiment_report.tex   # 重庆大学经管学院规范 XeLaTeX 源码
    └── 燃油车与新能源车二手保值率衰减曲线对比数据分析项目设计与实现_实验报告.pdf
```

## 快速启动

```powershell
# 1. 启动本地 Flask 全栈分析网站与代码实验室
python web/app.py
# 分析看板:   http://127.0.0.1:5050/
# 代码实验室: http://127.0.0.1:5050/lab.html

# 2. 复现清洗、计量建模与全套科研图表
python analysis/clean_and_feature.py
python analysis/modeling_and_stats.py
python analysis/generate_charts.py
python analysis/generate_pyecharts.py

# 3. 编译 XeLaTeX 实验报告（TeX Live xelatex）
python report/generate_latex_report.py
cd report
xelatex -jobname="燃油车与新能源车二手保值率衰减曲线对比数据分析项目设计与实现_实验报告" experiment_report.tex
xelatex -jobname="燃油车与新能源车二手保值率衰减曲线对比数据分析项目设计与实现_实验报告" experiment_report.tex
```

> 启用 GitHub Pages（Settings → Pages → Deploy from branch `main` / root）后，即可在线直接访问交互分析看板（`/web/static/index.html`）与浏览器内真运行 Python 代码实验室（`/web/static/lab.html`）。
