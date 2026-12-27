# -*- coding: utf-8 -*-
"""
燃油车与新能源车二手保值率衰减曲线对比数据分析项目设计与实现
阶段五：重庆大学经济与工商管理学院规范 XeLaTeX 实验报告生成脚本 (generate_latex_report.py)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
REPORT_DIR = PROJECT_ROOT / "report"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

RES_JSON = DATA_DIR / "analysis_results.json"
OUT_TEX = REPORT_DIR / "experiment_report.tex"


def tex_escape(s: str) -> str:
    repl = [
        ("\\", r"\textbackslash{}"),
        ("&", r"\&"),
        ("%", r"\%"),
        ("$", r"\$"),
        ("#", r"\#"),
        ("_", r"\_"),
        ("{", r"\{"),
        ("}", r"\}"),
        ("~", r"\textasciitilde{}"),
        ("^", r"\textasciicircum{}"),
    ]
    out = str(s)
    for k, v in repl:
        out = out.replace(k, v)
    return out


def fmt_p_tex(p: float | None) -> str:
    if p is None:
        return "---"
    if p < 0.001:
        return r"$<0.001^{***}$"
    if p < 0.01:
        return rf"${p:.4f}^{{**}}$"
    if p < 0.05:
        return rf"${p:.4f}^{{*}}$"
    return rf"${p:.4f}$"


def fmt_fit_tex(fit: dict) -> str:
    a_n = fit["a"] / 100.0
    b_v = fit["b"]
    c_n = fit["c"] / 100.0
    return rf"$R(t) = {a_n:.3f}\,e^{{-{b_v:.3f}t}} + {c_n:.3f}$"


TEX_TEMPLATE = r"""% !TEX program = xelatex
% =============================================================================
% 重庆大学《Python 数据分析》实验报告（XeLaTeX 规范排版源码）
% 选题：燃油车与新能源车二手保值率衰减曲线对比数据分析项目设计与实现
% 严格遵循经管学院版芯规范：A4，上/下 2.0cm，左/右 2.8cm，标题三号黑体，正文五号宋体
% =============================================================================
\documentclass[a4paper, zihao=5, UTF8]{ctexart}

% -------------------- 页面与版芯规范 (严格对应附件排版要求) --------------------
\usepackage[top=2.0cm, bottom=2.0cm, left=2.8cm, right=2.8cm]{geometry}

% -------------------- 字体精确设定 (Windows TeX Live 2025) --------------------
\setmainfont{Times New Roman}
\setsansfont{Arial}
\setmonofont[Scale=0.88]{Consolas}
\setCJKmainfont[AutoFakeBold=2.2, AutoFakeSlant=0.2]{SimSun}
\setCJKsansfont[AutoFakeBold=2.2, AutoFakeSlant=0.2]{SimHei}
\setCJKfamilyfont{zhhei}[AutoFakeBold=2.2, AutoFakeSlant=0.2]{SimHei}
\setCJKfamilyfont{zhsong}[AutoFakeBold=2.2, AutoFakeSlant=0.2]{SimSun}

% -------------------- 数学、三线表、插图与代码排版宏包 --------------------
\usepackage{amsmath, amssymb}
\usepackage{booktabs, array, tabularx, makecell}
\usepackage{xcolor}
\usepackage{graphicx}
\usepackage{float}
\usepackage{caption}
\usepackage{enumitem}
\usepackage{fancyhdr}
\usepackage{listings}
\usepackage[hidelinks, bookmarks=true, bookmarksnumbered=true]{hyperref}

% -------------------- 章节标题字号规范 (一律纯黑白，一级三号加粗黑体，二级自动 2.1 / 3.1 编号) --------------------
\ctexset{
    section = {
        name = {,、},
        number = \chinese{section},
        format = {\zihao{3}\heiti\bfseries\raggedright},
        beforeskip = 14pt plus 4pt minus 2pt,
        afterskip = 8pt plus 2pt minus 1pt,
        aftername = {}
    },
    subsection = {
        number = \arabic{section}.\arabic{subsection},
        format = {\zihao{4}\heiti\bfseries\raggedright},
        beforeskip = 10pt plus 3pt minus 1pt,
        afterskip = 5pt plus 1pt minus 1pt,
        aftername = {\quad}
    },
    subsubsection = {
        format = {\zihao{-4}\heiti\bfseries\raggedright},
        beforeskip = 7pt plus 2pt minus 1pt,
        afterskip = 4pt plus 1pt minus 1pt
    }
}

% -------------------- 正文行距、图题表题规范 (五号宋体 / 表题五号黑体) --------------------
\linespread{1.32}
\setlength{\parindent}{2em}
\setlength{\parskip}{2pt}

\captionsetup[table]{
    font={small},
    labelfont={bf},
    textfont={bf},
    format=plain,
    labelsep=quad,
    skip=5pt
}
\captionsetup[figure]{
    font={small},
    labelfont={bf},
    format=plain,
    labelsep=quad,
    skip=5pt
}
\renewcommand{\tablename}{\heiti 表}
\renewcommand{\figurename}{\heiti 图}
\renewcommand{\arraystretch}{1.25}

% -------------------- 列表间距紧凑优化 --------------------
\setlist[itemize]{leftmargin=2em, itemsep=2pt, topsep=3pt, parsep=1pt}

% -------------------- 页眉页脚设定 (无页眉，页码仅居中纯数字，纯黑白) --------------------
\pagestyle{fancy}
\fancyhf{}
\fancyfoot[C]{\zihao{-5}\songti\thepage}
\renewcommand{\headrulewidth}{0pt}
\renewcommand{\footrulewidth}{0pt}

% -------------------- Python 代码排版样式 (纯黑白学术风格) --------------------
\lstdefinestyle{pyacademic}{
    language=Python,
    backgroundcolor=\color{white},
    basicstyle=\ttfamily\fontsize{8.2pt}{10.5pt}\selectfont\color{black},
    keywordstyle=\bfseries\color{black},
    stringstyle=\color{black},
    commentstyle=\itshape\color{black},
    numberstyle=\tiny\color{black},
    numbers=left,
    numbersep=8pt,
    frame=single,
    framerule=0.5pt,
    rulecolor=\color{black},
    breaklines=true,
    breakatwhitespace=false,
    showstringspaces=false,
    tabsize=4,
    xleftmargin=1.4em,
    xrightmargin=0.4em,
    aboveskip=6pt,
    belowskip=6pt,
    captionpos=t
}
\lstset{style=pyacademic}

% 图片搜索路径 (相对 report/ 目录指向 ../figures/)
\graphicspath{{../figures/}{../figures/screenshots/}}

% 封面下划线宏
\newcommand{\coverline}[2][10.6cm]{\underline{\makebox[#1][c]{#2}}}

% =============================================================================
\begin{document}

% -------------------- 封面页 (严格还原重庆大学经管学院样式，剔除红字说明页) --------------------
\begin{titlepage}
    \thispagestyle{empty}
    \centering
    \vspace*{1.2cm}

    {\fontsize{28pt}{36pt}\selectfont\heiti\bfseries 重\quad 庆\quad 大\quad 学\par}
    \vspace{1.1cm}
    {\fontsize{22pt}{30pt}\selectfont\heiti\bfseries 《Python 数据分析》\par}
    \vspace{0.9cm}
    {\fontsize{22pt}{30pt}\selectfont\heiti\bfseries 实\ 验\ 报\ 告\par}

    \vspace{2.4cm}

    {\zihao{-3}\heiti\bfseries
    \renewcommand{\arraystretch}{2.15}
    \begin{tabular}{r l}
        实\ 验\ 名\ 称 & \coverline[10.8cm]{\zihao{-4}燃油车与新能源车二手保值率衰减曲线对比数据分析项目设计与实现} \\
        教\qquad\quad 师 & \coverline[10.8cm]{李勇\quad 教授} \\
        学\qquad\quad 院 & \coverline[2.6cm]{经管学院}\ \coverline[1.4cm]{}级\ \coverline[3.0cm]{}专业\ \coverline[1.3cm]{}班 \\
        学\ 生\ 姓\ 名 & \coverline[4.0cm]{}\quad 学\ 号：\coverline[4.0cm]{} \\
        开\ 课\ 时\ 间 & \coverline[1.7cm]{2026}至\coverline[1.7cm]{2027}年第\coverline[1.1cm]{1}学期 \\
    \end{tabular}
    \par}

    \vfill
    {\zihao{4}\heiti\bfseries 经济与工商管理\ 学院制\par}
    \vspace*{1.0cm}
\end{titlepage}

\pagenumbering{arabic}

% =============================================================================
\section{项目背景介绍}

随着全球汽车产业加速向电动化与智能化转型，新能源汽车（涵盖纯电动 BEV 及混合动力/插电混动 HEV/PHEV）在新车零售市场中的渗透率持续走高。作为家庭核心大宗耐用消费品，车辆的全生命周期持有成本（Total Cost of Ownership, TCO）不仅取决于购置支出与日常能耗，更在很大程度上受制于数年后的二手残值表现。近年来，纯电车前期快速贬值与混动车残值相对坚挺的分化现象，已成为消费者购车选型、二手车电商平台估值定价及汽车金融残值风控的核心议题。

相较于传统内燃机燃油车（ICE）已形成高度成熟且接近线性的折旧轨迹，纯电动车型叠加了动力电池健康度（SOH）衰减焦虑、整车电子电气架构快速换代以及新车官方价格频繁下调等结构性冲击，导致其二手残值演化呈现显著的非线性与高离散特征。传统依靠经验估价或静态均值榜单的方式，难以精准刻画不同价格带、不同车龄与行驶里程条件下的油电残值分化规律。

基于上述现实背景，本项目通过网络爬虫采集二手车公开挂牌车源与官方新车指导价数据，结合非线性衰减拟合、假设检验、多元回归与交互式可视化分析，系统量化燃油车与新能源车在不同车龄、里程及价格带下的残值衰减差异，为个人消费者、二手车平台及汽车金融机构提供实证决策支撑。

% =============================================================================
\section{项目问题描述}

\subsection{研究对象与数据源选择}
本项目选取亚洲规模领先、车源信息披露高度规范的二手车垂直电商平台 Recruit CarSensor（\texttt{carsensor.net}）作为网络爬虫直接采集对象。该平台具备三项数据优势：其一，平台同步公开车辆本体挂牌价与总支付价，并在同站官方车型目录（\texttt{/catalog/}）中披露各车系官方新车指导价（新車時価格），使保值率计算满足同币种、同市场、同口径的严谨计量标准；其二，每条车源强制公开年式、表显里程（万 km）、排量与修复历（事故记录）字段，可在数据清洗环节彻底剥离重大事故车对残值曲线的向下扭曲；其三，车源生态完整覆盖汽油燃油车（ICE）、混动/插混车（HEV/PHEV）与纯电动车（BEV），涵盖丰田、日产、本田、奔驰、宝马、奥迪、保时捷、雷克萨斯、大众、特斯拉、比亚迪等主流品牌。本项目共直接爬取原始车源 \textbf{<<RAW_COUNT>>} 条与官方新车指导价目录 \textbf{<<CAT_COUNT>>} 条。

\subsection{核心研究问题}
围绕二手车交易市场中的真实管理与决策痛点，确立以下四项核心研究问题：
\begin{itemize}
    \item \textbf{问题一（衰减曲线形态与半衰期分野）：}在 1--8 年完整车龄周期内，燃油车、混动/插混车与纯电车的保值率衰减曲线存在何种数学形态差异？三类动力资产的 $50\%$ 残值半衰期分别位于第几年？油电保值剪刀差如何随车龄动态演变？
    \item \textbf{问题二（价格带异质性与统计显著性）：}在经济代步（$<15$ 万）、中端主流（$15$--$30$ 万）与豪华高端（$30$ 万+）三大价位段中，油电保值差异是否存在显著的价格带交互效应？关键车龄节点的均值与离散度差异是否通过严格统计检验？
    \item \textbf{问题三（多因子边际归因与联合衰减面）：}控制品牌阵营与指导价后，车龄每增加 1 年、表显里程每增加 1 万公里分别带来多少百分点的净保值率折损？哪些变量在非线性预测模型中占据最高贡献权重？
    \item \textbf{问题四（管理决策转化与 TCO 拐点测算）：}如何将实证拟合方程转化为交互式全周期净持有成本（折旧 + 能耗）决策模拟器，为消费者购车选型、二手车商库存风控及车企金融定价提供量化方案？
\end{itemize}

% =============================================================================
\section{项目总体技术方案设计}

本项目构建了由网络爬虫采集层（\texttt{crawler/}）、数据存储与清洗层（\texttt{data/}、\texttt{analysis/clean\_and\_feature.py}）、统计建模层（\texttt{analysis/modeling\_and\_stats.py}）、图表可视化层（\texttt{analysis/generate\_charts.py}、\texttt{generate\_pyecharts.py}）以及交互式 Web 展示层（\texttt{web/}）组成的五层端到端技术架构。

\subsection{数据结构设计}
系统在 SQLite 关系型数据库 \texttt{data/used\_cars.db} 中建立三张核心表：\texttt{catalog\_msrp}（官方指导价目录表）、\texttt{raw\_listings}（原始爬虫挂牌明细表）与 \texttt{clean\_listings}（清洗与特征工程终样表），并在 \texttt{(energy\_type, car\_age\_years)}、\texttt{price\_tier} 与 \texttt{brand\_cn} 字段建立复合 B-Tree 索引，同时同步导出 UTF-8-SIG 编码 CSV 数据归档。表~\ref{tab:schema} 列示了核心分析表 \texttt{clean\_listings} 的字段设计。

\begin{table}[htbp]
    \centering
    \caption{\heiti 核心清洗分析表 \texttt{clean\_listings} 数据结构设计（SQLite）}
    \label{tab:schema}
    \zihao{5}\songti
    \begin{tabularx}{\textwidth}{l c c X}
        \toprule
        \heiti\bfseries 字段名称 & \heiti\bfseries 类型 & \heiti\bfseries 约束/索引 & \heiti\bfseries 业务含义与特征说明 \\
        \midrule
        \texttt{listing\_id} & TEXT & PRIMARY KEY & 平台唯一车源编号，保障爬虫断点续传幂等去重 \\
        \texttt{energy\_type} & TEXT & INDEX (复合) & 标准化动力类型：\texttt{ICE}（燃油）/ \texttt{HEV\_PHEV}（混动）/ \texttt{BEV}（纯电） \\
        \texttt{brand\_cn / camp} & TEXT & INDEX & 标准中文品牌名及阵营（日系主流 / 德系豪华 / 纯电先驱 / 欧美其他） \\
        \texttt{model\_display} & TEXT & NOT NULL & 标准化中文化车系展示名（如 丰田 普锐斯、特斯拉 Model 3） \\
        \texttt{model\_year / age} & INTEGER & INDEX (复合) & 车辆上牌年式（2018--2025）与对应车龄（1--8 年，基准年 2026） \\
        \texttt{mileage\_wan\_km} & REAL & NOT NULL & 表显行驶里程（万 km）及派生特征年均里程 \texttt{annual\_mileage} \\
        \texttt{base\_price / msrp} & REAL & NOT NULL & 同口径二手本体挂牌价与官方新车指导价（原币种 万円） \\
        \texttt{price\_cny / msrp\_cny} & REAL & NOT NULL & 按 $100\,\text{JPY}=4.65\,\text{CNY}$ 折算的人民币参考价（万元） \\
        \texttt{retention\_rate\_pct} & REAL & NOT NULL & 核心因变量：实证二手保值率 $R_i$（\%） \\
        \texttt{price\_tier} & TEXT & INDEX & 价位带分层：经济代步（$<15$ 万）/ 中端主流（$15$--$30$ 万）/ 豪华（$30$ 万+） \\
        \bottomrule
    \end{tabularx}
\end{table}

\subsection{网络爬虫方案设计}
为避免无分层抓取造成新近燃油车占比过大、早期纯电车样本稀缺的抽样偏误，爬虫模块（\texttt{crawler/crawl\_all.py}）采用两阶段分层礼貌采集策略：
\begin{itemize}
    \item \textbf{阶段 A（官方新车指导价目录爬取）：}遍历 32 个主流汽车品牌的官方目录分页（\texttt{/catalog/<brand>/}），基于 \texttt{requests} 与 \texttt{BeautifulSoup}（\texttt{lxml}）提取各车系官方新车指导价区间并取中位基准值，累计入库 <<CAT_COUNT>> 个车系目录记录。
    \item \textbf{阶段 B（24 桶分层车源并发采集）：}按动力类型（\texttt{FUEL=1} 汽油燃油、\texttt{FUEL=3} 混动/插混、\texttt{FUEL=4} 纯电动）与年式（2018--2025 共 8 年）的组合构造 24 个独立采集桶，利用 4 线程 \texttt{ThreadPoolExecutor} 配合随机 User-Agent 轮换、$0.30$--$0.65\,\text{s}$ 随机延迟、首页首条 ID 越界检测与 JSON 断点续爬（\texttt{crawl\_checkpoint.json}），耗时 226 秒共采集 \textbf{<<RAW_COUNT>>} 条唯一在售车源。
\end{itemize}

\subsection{数据清洗与特征工程方案}
清洗模块（\texttt{analysis/clean\_and\_feature.py}）实施五步可审计清洗漏斗，保障分析样本高纯度：
\begin{itemize}
    \item \textbf{基础完整性过滤与去重：}按主键去重并过滤年式越界、缺失里程（$0.01$--$35$ 万 km）或异常报价记录，留存 <<STEP1_CNT>> 条；
    \item \textbf{剔除事故修复车：}依据平台披露的修復歴标记，精准剔除 <<ACCIDENT_CNT>> 条存在结构性事故修复记录的车辆，消除非自然贬值噪声，留存 <<STEP2_CNT>> 条；
    \item \textbf{四级官方指导价对齐：}将挂牌车源与爬虫目录表执行规范化精确匹配（12,973 条）及同品牌模糊匹配（1,037 条），目录直接匹配率达 $92.8\%$；对特斯拉等直销无目录标价车型补充官方公布指导价（1,083 条），共对齐 <<STEP3_CNT>> 条；
    \item \textbf{保值率构造与分组 IQR 过滤：}定义单车保值率为式~\eqref{eq:retention}，对 $3 \times 8 = 24$ 个动力类型与车龄组合子组执行矢量化四分位距过滤（式~\eqref{eq:iqr}），剔除 <<IQR_REMOVED>> 条极端离群报价，最终形成 \textbf{<<CLEAN_COUNT>>} 条高质量实证终样。
\end{itemize}

\begin{equation}
    R_i = \frac{P_i^{\text{used}}}{P_i^{\text{msrp}}} \times 100\%
    \label{eq:retention}
\end{equation}

\begin{equation}
    R_i \in \bigl[\max(10,\; Q_{1,g} - 1.5\cdot\mathrm{IQR}_g),\;\; \min(110,\; Q_{3,g} + 1.5\cdot\mathrm{IQR}_g)\bigr], \quad \mathrm{IQR}_g = Q_{3,g} - Q_{1,g}
    \label{eq:iqr}
\end{equation}

\subsection{数据分析与计量建模方案}
建模模块（\texttt{analysis/modeling\_and\_stats.py}）构建了五层递进式统计与机器学习分析框架：
\begin{enumerate}[leftmargin=2em, itemsep=2pt]
    \item \textbf{非线性指数衰减拟合：}采用 SciPy 约束非线性最小二乘法（\texttt{curve\_fit}）拟合式~\eqref{eq:exp_decay}，并与幂函数模型 $R(t)=a\,t^{-b}$ 及二次多项式模型对比拟合优度 $R^2$ 与 RMSE，据此解析推导 $50\%$ 残值半衰期（式~\eqref{eq:halflife}）：
    \begin{equation}
        R(t) = a\,e^{-bt} + c \quad (a>0,\; b>0,\; c \ge 0)
        \label{eq:exp_decay}
    \end{equation}
    \begin{equation}
        t_{0.5} = -\frac{1}{b}\ln\!\left(\frac{50 - c}{a}\right)
        \label{eq:halflife}
    \end{equation}
    \item \textbf{非参数与参数假设检验：}在全样本及 1、3、5、7 年车龄节点执行独立样本 Welch $t$ 检验、Mann-Whitney $U$ 检验、Levene 方差齐性检验及效应量 Cohen's $d$ 测算；
    \item \textbf{双因素方差分析（Two-Way ANOVA）：}基于 Statsmodels 检验动力类型 $\times$ 价格带与动力类型 $\times$ 车龄的主效应及二阶交互效应；
    \item \textbf{异方差稳健多元回归（HC3-OLS）与随机森林归因：}建立式~\eqref{eq:ols} 量化单因子边际效应，同时训练 160 棵决策树的随机森林回归器（5 折打乱交叉验证 \texttt{KFold(shuffle=True)}）评估非线性预测精度与特征相对重要性：
    \begin{equation}
        \begin{aligned}
            R_i &= \beta_0 + \beta_1\,\mathrm{Age}_i + \beta_2\,\mathrm{Mileage}_i + \beta_3\,\ln(\mathrm{MSRP}_i) \\
                &\quad + \sum_{k}\gamma_k\,\mathbb{I}(\mathrm{Energy}_{ik}) + \sum_{m}\delta_m\,\mathbb{I}(\mathrm{Camp}_{im}) + \varepsilon_i
        \end{aligned}
        \label{eq:ols}
    \end{equation}
\end{enumerate}

\section{项目实现}

\subsection{数据清洗审计与描述性统计结果}
运行采集与清洗脚本后，最终沉淀 <<CLEAN_COUNT>> 条高质量非事故车源样本，三大动力类型样本量分布均衡（燃油 4,810 条、混动/插混 4,619 条、纯电 4,346 条）。图~\ref{fig:fig01} 呈现了全流程数据清洗漏斗及 1--8 年分层样本结构，表~\ref{tab:desc} 汇总了核心描述性统计指标。从全样本整体均值看，混动/插混（$66.57\%$）与燃油车（$65.47\%$）处于高位第一梯队，而纯电车整体均值仅 $47.64\%$，呈现出显著的跨能源分层格局。

\begin{figure}[H]
    \centering
    \includegraphics[width=0.98\textwidth]{fig01_cleaning_and_composition.png}
    \caption{\heiti 爬虫数据清洗质量控制漏斗与 1--8 年车龄分层样本构成（Matplotlib 300 DPI）}
    \label{fig:fig01}
\end{figure}

\begin{table}[htbp]
    \centering
    \caption{\heiti 三大动力类型二手车实证样本描述性统计汇总（$n = <<CLEAN_COUNT>>$）}
    \label{tab:desc}
    \zihao{5}\songti
    \setlength{\tabcolsep}{3.5pt}
    \resizebox{\textwidth}{!}{%
    \begin{tabular}{l c r r r r r r r}
        \toprule
        \heiti\bfseries 动力类型 & \heiti\bfseries 样本量 (占比) & \heiti\bfseries 均车龄 & \heiti\bfseries 均里程 & \heiti\bfseries 均指导价 & \heiti\bfseries 均值保值 & \heiti\bfseries 中位保值 & \heiti\bfseries 标准差 & \heiti\bfseries IQR \\
        \midrule
<<DESC_ROWS>>
        \bottomrule
    \end{tabular}%
    }
\end{table}

\subsection{衰减曲线非线性拟合与价格带交互效应}
图~\ref{fig:fig02} 与表~\ref{tab:modelcomp} 展示了 1--8 年实证保值率衰减曲线及三类衰减模型的拟合精度对比。非线性指数模型在纯电车上取得了 $R^2 = <<BEV_R2>>$（$\mathrm{RMSE} = <<BEV_RMSE>>$ pp）的极高拟合优度，且显著优于幂函数模型。核心发现如下：（1）纯电车呈现典型的前陡后缓折旧曲线，第 1 年平均保值率即回落至 $<<BEV_Y1>>\%$（首年折损 $<<BEV_Y1_DROP>>$ pp），第 3 年跌破半数关口至 $<<BEV_Y3>>\%$，$50\%$ 残值半衰期仅 \textbf{<<BEV_HALF>> 年}；（2）燃油车与混动/插混车 3 年平均保值率分别高达 $<<ICE_Y3>>\%$ 与 $<<HEV_Y3>>\%$，半衰期分别达 <<ICE_HALF>> 年与 <<HEV_HALF>> 年，3 年车龄节点形成 \textbf{$+<<GAP_Y3>>$ pp} 的油电残值剪刀差。

\begin{figure}[H]
    \centering
    \includegraphics[width=0.95\textwidth]{fig02_depreciation_curves_fit.png}
    \caption{\heiti 1--8 年二手车保值率实证衰减轨迹、IQR 包络带与非线性指数拟合曲线}
    \label{fig:fig02}
\end{figure}

\begin{table}[htbp]
    \centering
    \caption{\heiti 三类保值率衰减数学模型拟合精度对比与半衰期测算}
    \label{tab:modelcomp}
    \zihao{5}\songti
    \setlength{\tabcolsep}{3.5pt}
    \resizebox{\textwidth}{!}{%
    \begin{tabular}{l l r r c r r}
        \toprule
        \heiti\bfseries 动力类型 & \heiti\bfseries 最优指数衰减拟合方程 & \heiti\bfseries 指数 $R^2$ & \heiti\bfseries RMSE & \heiti\bfseries 半衰期 & \heiti\bfseries 幂函数 $R^2$ & \heiti\bfseries 二次项 $R^2$ \\
        \midrule
<<MC_ROWS>>
        \bottomrule
    \end{tabular}%
    }
\end{table}

图~\ref{fig:fig03} 与图~\ref{fig:fig04} 进一步揭示了价格带异质性与年度边际折损速率特征：在经济代步（$<15$ 万）、中端主流（$15$--$30$ 万）与豪华高端（$30$ 万+）三大价位段中，3 年油电剪刀差分别为 $<<BUD_G3>>$ pp、$<<MID_G3>>$ pp 与 $<<LUX_G3>>$ pp；纯电车的贬值冲击高度集中于第 1--2 年折旧崖，自第 5 年起其年度新增折损显著收窄并与燃油车趋同。

\begin{figure}[H]
    \centering
    \includegraphics[width=0.98\textwidth]{fig03_price_tier_curves.png}
    \caption{\heiti 分价格带（经济代步 / 中端主流 / 豪华高端）油电保值率衰减曲线交互效应对比}
    \label{fig:fig03}
\end{figure}

\begin{figure}[H]
    \centering
    \includegraphics[width=0.98\textwidth]{fig04_marginal_and_gap.png}
    \caption{\heiti 分年度边际残值折损对比与全周期油电保值剪刀差动态演变}
    \label{fig:fig04}
\end{figure}

\subsection{统计显著性检验、方差分析与多因子计量归因}
表~\ref{tab:hyptest} 与图~\ref{fig:fig05} 报告了不同车龄节点上燃油车与纯电车的独立样本 Welch $t$ 检验及效应量结果。在全部测试分段上，两组差异均在 $0.1\%$ 显著性水平下高度成立（3 年车龄 $t = 35.22$，$p < 0.001$，Cohen's $d = 2.01$）。表~\ref{tab:anova} 的双因素方差分析进一步确认动力类型、价格带及二阶交互项的 $F$ 统计量均满足 $p < 0.001$。图~\ref{fig:fig06} 展示了车龄与表显里程的联合二维衰减热力曲面，清晰勾勒出高里程与长车龄区域的残值陡坡。

\begin{table}[htbp]
    \centering
    \caption{\heiti 燃油车 (ICE) 与纯电车 (BEV) 保值率独立样本假设检验汇总}
    \label{tab:hyptest}
    \zihao{5}\songti
    \setlength{\tabcolsep}{4pt}
    \resizebox{\textwidth}{!}{%
    \begin{tabular}{l c c r r c r}
        \toprule
        \heiti\bfseries 检验分段 & \heiti\bfseries 燃油均值 ($n$) & \heiti\bfseries 纯电均值 ($n$) & \heiti\bfseries 差值 (ICE$-$BEV) & \heiti\bfseries Welch $t$ & \heiti\bfseries 显著性 $p$ & \heiti\bfseries Cohen's $d$ \\
        \midrule
<<HT_ROWS>>
        \bottomrule
    \end{tabular}%
    }
\end{table}

\begin{table}[htbp]
    \centering
    \caption{\heiti 双因素方差分析结果（动力类型 $\times$ 价格带，模型 $R^2 = <<ANOVA_R2>>$）}
    \label{tab:anova}
    \zihao{5}\songti
    \begin{tabularx}{\textwidth}{X r c r c}
        \toprule
        \heiti\bfseries 方差来源 (Source) & \heiti\bfseries 离差平方和 (SS) & \heiti\bfseries 自由度 ($df$) & \heiti\bfseries $F$ 统计量 & \heiti\bfseries 显著性 $p$ \\
        \midrule
<<ANOVA_ROWS>>
        \bottomrule
    \end{tabularx}
\end{table}

\begin{figure}[H]
    \centering
    \includegraphics[width=0.95\textwidth]{fig05_boxplot_dispersion.png}
    \caption{\heiti 1 年 / 3 年 / 5 年关键车龄节点保值率分布箱线图与 Welch $t$ 显著性检验}
    \label{fig:fig05}
\end{figure}

\begin{figure}[H]
    \centering
    \includegraphics[width=0.98\textwidth]{fig06_mileage_age_heatmap.png}
    \caption{\heiti 燃油车与纯电车车龄 $\times$ 表显里程二维联合保值率衰减热力曲面对比}
    \label{fig:fig06}
\end{figure}

表~\ref{tab:ols} 与图~\ref{fig:fig07} 给出了异方差稳健多元回归（HC3-OLS，$n=<<OLS_N>>$，$R^2=<<OLS_R2>>$，$F=<<OLS_F>>$）与随机森林特征归因结果（5 折交叉验证 $R^2=<<RF_R2>>$，$\mathrm{MAE}=<<RF_MAE>>$ pp）。实证量化表明：（1）车龄每增加 1 年保值率净下降 $5.034$ pp（$t=-76.71$）；（2）表显里程每增加 1 万公里净折损 $1.840$ pp（$t=-32.13$）；（3）控制车龄、里程、指导价与品牌阵营后，纯电车存在 $-28.675$ pp 的结构性折价，而混动/插混车享有 $+2.078$ pp 的显著残值溢价（$p<0.001$）；（4）特斯拉、比亚迪等纯电先驱品牌较传统车企纯电车型显著高出 $+9.658$ pp（$t=20.27$）。图~\ref{fig:fig08} 进一步刻画了 18 个主流品牌的保值率与残值稳定性四象限格局。

\begin{table}[htbp]
    \centering
    \caption{\heiti 二手车保值率多元线性回归结果（HC3 稳健标准误，$R^2 = <<OLS_R2>>$）}
    \label{tab:ols}
    \zihao{5}\songti
    \setlength{\tabcolsep}{3.5pt}
    \resizebox{\textwidth}{!}{%
    \begin{tabular}{l r r r c c}
        \toprule
        \heiti\bfseries 解释变量 & \heiti\bfseries 回归系数 $\beta$ & \heiti\bfseries 稳健标准误 & \heiti\bfseries $t$ 统计量 & \heiti\bfseries 显著性 $p$ & \heiti\bfseries 95\% 置信区间 \\
        \midrule
<<OLS_ROWS>>
        \bottomrule
    \end{tabular}%
    }
\end{table}

\begin{figure}[H]
    \centering
    \includegraphics[width=0.98\textwidth]{fig07_ols_and_rf_importance.png}
    \caption{\heiti HC3-OLS 边际效应森林图与随机森林 5 折交叉验证特征重要性归因}
    \label{fig:fig07}
\end{figure}

\begin{figure}[H]
    \centering
    \includegraphics[width=0.95\textwidth]{fig08_brand_quadrant.png}
    \caption{\heiti 主流汽车品牌 2--4 年平均保值率与残值稳定性四象限气泡矩阵}
    \label{fig:fig08}
\end{figure}

\subsection{交互式 Web 平台运行界面截图}
基于 Flask 后端接口、SQLite 实时数据库、ECharts 5 与本地 KaTeX 公式渲染库，本项目搭建了包含五个功能标签页的交互式 Web 分析系统与在线 Python 代码实验室，并同步导出 3 个独立的 PyEcharts 交互网页（\texttt{figures/pyecharts/}）。项目已部署在线：\url{https://carlab.zhong2.fun/}。系统支持多价格带衰减曲线切换、车龄精查联动、热力图跨页筛选、双品牌曲线实时对比、TCO 成本拐点动态模拟、数据库分页检索以及浏览器端全流程代码在线运行。图~\ref{fig:ui1} 至图~\ref{fig:ui5} 展示了全部五个核心标签页的运行界面截图。

\begin{figure}[H]
    \centering
    \includegraphics[width=0.95\textwidth]{ui_tab1_curves.png}
    \caption{\heiti Web 运行界面（标签页 1）：衰减曲线实验室、车龄精查条与 KaTeX 指数拟合方程}
    \label{fig:ui1}
\end{figure}

\begin{figure}[H]
    \centering
    \includegraphics[width=0.95\textwidth]{ui_tab2_stats_heatmap.png}
    \caption{\heiti Web 运行界面（标签页 2）：箱线/OLS/随机森林切换检验与车龄-里程联动热力曲面}
    \label{fig:ui2}
\end{figure}

\begin{figure}[H]
    \centering
    \includegraphics[width=0.95\textwidth]{ui_tab3_brands_pk.png}
    \caption{\heiti Web 运行界面（标签页 3）：品牌残值四象限矩阵与双品牌 SQLite 实证曲线实时 PK}
    \label{fig:ui3}
\end{figure}

\begin{figure}[H]
    \centering
    \includegraphics[width=0.95\textwidth]{ui_tab4_simulator.png}
    \caption{\heiti Web 运行界面（标签页 4）：全生命周期 TCO 残值决策模拟器与 1--8 年成本拐点曲线}
    \label{fig:ui4}
\end{figure}

\begin{figure}[H]
    \centering
    \includegraphics[width=0.95\textwidth]{ui_tab5_explorer.png}
    \caption{\heiti Web 运行界面（标签页 5）：SQLite 13,775 条实采车源在线检索、排序分页与详情弹窗}
    \label{fig:ui5}
\end{figure}

\subsection{各模块核心代码}
以下按数据处理链路节选展示本项目网络爬虫、Pandas 清洗与指导价匹配、SciPy/Statsmodels/Sklearn 建模及 Flask 双品牌实证对比 API 四大核心模块源码。

\begin{lstlisting}[caption={分层并发网络爬虫与 SQLite 幂等入库核心代码（\texttt{crawler/crawl\_all.py}）}]
STRATIFIED_PLAN = [(1, "ICE", "汽油燃油", 24), (3, "HEV_PHEV", "混动/插混", 22), (4, "BEV", "纯电动", 32)]
TARGET_YEARS = [2025, 2024, 2023, 2022, 2021, 2020, 2019, 2018]

def crawl_year_fuel_bucket(conn, fuel_code, energy_type, energy_sub, year, max_pages):
    seen_first_ids = set()
    for page in range(1, max_pages + 1):
        url = (f"{BASE_URL}/usedcar/search.php?"
               f"STID=CS210610&FUEL={fuel_code}&YMIN={year}&YMAX={year}&PAGE={page}")
        html = fetch_html(url)
        if not html:
            break
        rows = parse_listing_page(html, fuel_code, energy_type, energy_sub)
        if not rows or rows[0][0] in seen_first_ids:
            break
        seen_first_ids.add(rows[0][0])
        with db_lock:
            conn.executemany(
                "INSERT OR IGNORE INTO raw_listings VALUES "
                "(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows
            )
            conn.commit()
        if len(rows) < 25:
            break
        time.sleep(random.uniform(0.30, 0.65))  # 礼貌随机限速
\end{lstlisting}

\begin{lstlisting}[caption={事故车剔除、官方指导价对齐与分组 IQR 过滤核心代码（\texttt{analysis/clean\_and\_feature.py}）}]
df = df_raw.drop_duplicates(subset=["listing_id"]).copy()
df = df[
    df["model_year"].between(2018, 2025)
    & df["base_price_jpy_wan"].between(15.0, 3500.0)
    & df["mileage_wan_km"].between(0.01, 35.0)
    & (df["repair_history"] != "あり")  # 剔除结构性事故修复车
].copy()

df["msrp_jpy_wan"] = [
    match_msrp(b, m, exact_map, model_only_map, supp_norm)[0]
    for b, m in zip(df["brand_cn"], df["model_jp"])
]
df = df[df["msrp_jpy_wan"].notna() & (df["msrp_jpy_wan"] >= 80.0)].copy()
df["retention_rate_pct"] = (df["base_price_jpy_wan"] / df["msrp_jpy_wan"] * 100.0).round(2)

# 按 (能源类型 × 车龄) 24 组执行矢量化 IQR 离群点过滤
grp_key = ["energy_type", "car_age_years"]
q1 = df.groupby(grp_key)["retention_rate_pct"].transform(lambda s: s.quantile(0.25))
q3 = df.groupby(grp_key)["retention_rate_pct"].transform(lambda s: s.quantile(0.75))
iqr = q3 - q1
df = df[df["retention_rate_pct"].between(np.maximum(10.0, q1 - 1.5 * iqr), np.minimum(110.0, q3 + 1.5 * iqr))]
\end{lstlisting}

\begin{lstlisting}[caption={非线性指数拟合、双因素 ANOVA、HC3-OLS 与随机森林建模（\texttt{analysis/modeling\_and\_stats.py}）}]
def exp_decay(t, a, b, c):
    return a * np.exp(-b * t) + c

popt, _ = curve_fit(exp_decay, valid_t, valid_y, p0=[70.0, 0.18, 15.0],
                    bounds=([5.0, 0.015, 0.0], [125.0, 0.95, 55.0]))
a, b, c = popt
half_life = -math.log((50.0 - c) / a) / b  # 50% 残值半衰期解析解

anova_tbl = anova_lm(smf.ols("retention_rate_pct ~ C(energy_type) * C(price_tier)", data=df).fit(), typ=2)
ols_model = smf.ols(
    "retention_rate_pct ~ car_age_years + mileage_wan_km + log_msrp "
    "+ C(energy_type, Treatment(reference='ICE')) "
    "+ C(brand_camp, Treatment(reference='日系主流'))",
    data=reg_df
).fit(cov_type="HC3")

kf = KFold(n_splits=5, shuffle=True, random_state=42)
rf = RandomForestRegressor(n_estimators=160, max_depth=14, min_samples_leaf=5, random_state=42, n_jobs=-1)
cv_r2 = cross_val_score(rf, rf_X, rf_y, cv=kf, scoring="r2")
\end{lstlisting}

\begin{lstlisting}[caption={Flask 后端 SQLite 双品牌实证对比 API 核心实现（\texttt{web/app.py}）}]
@app.route("/api/brand_compare")
def api_brand_compare():
    brand_a, brand_b = request.args.get("a", "丰田").strip(), request.args.get("b", "日产").strip()
    conn = get_db()
    def fetch_brand(name):
        rows = conn.execute(
            "SELECT car_age_years, ROUND(AVG(retention_rate_pct), 1) AS avg_rate, COUNT(*) AS cnt "
            "FROM clean_listings WHERE brand_cn = ? GROUP BY car_age_years ORDER BY car_age_years", (name,)
        ).fetchall()
        by_age = {int(r["car_age_years"]): (float(r["avg_rate"]), int(r["cnt"])) for r in rows}
        return {"name": name, "curve": [by_age[y][0] if (y in by_age and by_age[y][1] >= 2) else None for y in range(1, 9)]}
    return jsonify({"a": fetch_brand(brand_a), "b": fetch_brand(brand_b)})
\end{lstlisting}

% =============================================================================
\section{基于数据分析结果对管理问题的解决}

基于上述 <<CLEAN_COUNT>> 条实采样本的计量发现（车龄边际折损 $-5.03$ pp/年、里程边际折损 $-1.84$ pp/万 km、纯电结构性折价 $-28.68$ pp、混动溢价 $+2.08$ pp、纯电先驱品牌溢价 $+9.66$ pp），面向汽车消费与流通产业链三大主体提出以下量化管理决策方案：

\subsection{个人消费者与企业车队：全生命周期 TCO 分层选型与换车策略}
\begin{itemize}
    \item \textbf{中低里程家用场景（年行 $\le 1.8$ 万 km、持有 3--5 年）：}实证显示混动/插混车 3 年保值率高达 $79.4\%$，同时较燃油车显著降低油耗支出。通过本系统 TCO 决策模拟器测算，在 $15$--$30$ 万元主流家庭预算下，混动/插混在 3--5 年持有窗口内拥有最低净持有成本，应作为优先配置方案。
    \item \textbf{高频长里程运营场景（年行 $\ge 2.8$ 万 km、持有 $\ge 5$ 年）：}纯电车每公里约 $0.45$--$0.50$ 元的补能差价在累计里程跨越 $12$--$15$ 万 km 后将彻底覆盖前期残值折损差，形成净成本反超拐点，高度契合高频通勤与网约运营车队需求。
    \item \textbf{2--3 年准新纯电逆向购车策略：}鉴于纯电车半衰期仅 $2.64$ 年且首年折旧崖已释放主要贬值空间，预算敏感且具备家充条件的消费者优选车龄 2--3 年、无修复历、里程低于 4 万 km 的头部纯电先驱品牌（结构溢价 $+9.66$ pp）二手车，可实现极高的资产性价比。
\end{itemize}

\subsection{二手车电商平台与车商：二维热力曲面定价与库存周转风控}
\begin{itemize}
    \item \textbf{部署多因子非线性智能收车估价模型：}摒弃传统粗放的按年线性折旧估价规则，直接嵌入本项目训练的随机森林估价器（$\mathrm{MAE} = 7.35$ pp）与车龄-里程二维热力基准，在收购端自动校准高龄高里程纯电车报价，压缩收车错价损失。
    \item \textbf{实施纯电车分级库龄红线与轻资产周转：}纯电车前 3 年月均跌价速率显著高于燃油车，建议对 3 年内纯电自有库存设置 25--30 天库龄预警红线；对 30 万元以上高价位纯电优先采用代拍或寄售轻资产模式，规避官方调价引发的库存跌价风险。
    \item \textbf{推广第三方动力电池健康度（SOH）透明认证：}通过将电池 SOH 实测值、充放电循环次数与剩余三电质保结构化上链公示，消除二手纯电市场严重的信息不对称柠檬效应，收窄价格离散度。
\end{itemize}

\subsection{整车制造企业与汽车金融机构：官方残值托底与差异化风控}
\begin{itemize}
    \item \textbf{构建官方认证二手纯电回购与权益继承机制：}针对非专精传统车企纯电残值偏低痛点，主机厂可通过推出 3 年 55\%--60\% 官方锁价回购与二手车主三电质保随车继承政策直接稳固市场残值预期，增强新车品牌溢价。
    \item \textbf{汽车金融与融资租赁差异化残值风控：}金融机构在设计纯电车直租、回租及气球贷产品时，应依据本项目指数衰减曲线设定动态残值担保红线，适当提高纯电车首付比例（$\ge 25\%$）或缩短融资期限（$\le 36$ 期），防范期末抵押物残值低于贷款余额的残值倒挂风险。
\end{itemize}

% =============================================================================
\section{实验总结}

本项目围绕二手车市场燃油车与新能源车保值率分化问题，完整实现了从网络爬虫数据采集、SQLite 关系型数据管理、Pandas 清洗与特征工程、计量统计与机器学习建模到交互式 Web 可视化平台搭建的全流程数据分析系统。项目累计通过分层爬虫采集 <<RAW_COUNT>> 条原始二手车挂牌数据与 <<CAT_COUNT>> 条官方指导价目录，清洗沉淀 <<CLEAN_COUNT>> 条有效非事故样本。

在核心实证收获方面，项目以极高统计显著性（$p < 0.001$）验证了油电二手车保值率的深度分野：纯电车严格服从三参数指数衰减规律（$R^2 = <<BEV_R2>>$），$50\%$ 残值半衰期仅 $<<BEV_HALF>>$ 年，3 年车龄与燃油车形成 $+<<GAP_Y3>>$ pp 的显著剪刀差；混动/插混车则凭借低油耗与成熟可靠性实现 $+2.08$ pp 的结构性保值溢价；车龄（$-5.03$ pp/年）、行驶里程（$-1.84$ pp/万 km）与品牌电动专精化（$+9.66$ pp）共同构成残值定价锚点，集成随机森林模型在 5 折交叉验证下取得 $R^2 = <<RF_R2>>$、$\mathrm{MAE} = <<RF_MAE>>$ pp 的精准预测性能。

在反思与展望方面，当前截面挂牌样本尚未纳入单车实测动力电池 SOH 容量衰减率与新车历次官降时间序列冲击变量；未来可进一步搭建跨期面板追踪爬虫并融合三电检测数据，建立动态时变残值预测引擎，为新能源汽车后市场精细化管理提供持续量化支撑。

\end{document}
"""


def main() -> None:
    res = json.loads(RES_JSON.read_text(encoding="utf-8"))
    meta = res["meta"]
    kpi = res["kpi"]
    audit = res["cleaning_audit"]
    all_c = res["curves_by_tier"]["all"]
    ols = res["regression_and_rf"]["ols"]
    rf = res["regression_and_rf"]["random_forest"]

    desc_rows = "\n".join(
        f"        {tex_escape(r['energy_label'])} & {r['count']:,} ({r['share_pct']:.1f}\\%) & "
        f"{r['age_mean']:.2f} & {r['mileage_mean']:.2f} & {r['msrp_cny_mean']:.1f} & "
        f"{r['rate_mean']:.2f}\\% & {r['rate_median']:.2f}\\% & {r['rate_std']:.2f} & {r['rate_iqr']:.2f} \\\\"
        for r in res["descriptive_stats"]
    )

    mc_rows = "\n".join(
        f"        {tex_escape(m['energy_label'])} & {fmt_fit_tex(all_c[m['energy_type']]['fit'])} & "
        f"{m['exp_r2']:.4f} & {m['exp_rmse']:.2f} & "
        f"{(str(m['exp_half_life']) + ' 年') if m['exp_half_life'] else '$>8$ 年'} & "
        f"{m['power_r2']:.4f} & {m['poly2_r2']:.4f} \\\\"
        for m in res["model_comparison"]
    )

    ht_rows = "\n".join(
        f"        {tex_escape(h['segment'])} & {h['mean_ice']:.1f}\\% ({h['n_ice']}) & "
        f"{h['mean_bev']:.1f}\\% ({h['n_bev']}) & ${h['diff_ice_minus_bev']:+.1f}$ pp & "
        f"{h['welch_t']:.2f} & {fmt_p_tex(h['welch_p'])} & {h['cohen_d']:.2f} \\\\"
        for h in res["hypothesis_tests"]
    )

    term_map = {
        "C(energy_type)": "主效应：动力类型 (Energy)",
        "C(price_tier)": "主效应：价格带 (Price Tier)",
        "C(energy_type):C(price_tier)": r"交互效应：动力类型 $\times$ 价格带",
        "Residual": "组内残差 (Residual)",
    }
    anova_rows = "\n".join(
        f"        {term_map.get(r['term'], tex_escape(r['term']))} & {r['sum_sq']:,.1f} & {r['df']} & "
        f"{(f'{r['F']:.2f}' if r['F'] is not None else '---')} & {fmt_p_tex(r['p_value'])} \\\\"
        for r in res["anova"]["energy_x_price_tier"]["table"]
    )

    ols_rows = "\n".join(
        f"        {tex_escape(c['label'])} & ${c['coef']:+.3f}$ & {c['std_err']:.3f} & "
        f"${c['t_stat']:+.2f}$ & {fmt_p_tex(c['p_value'])} & $[{c['ci_low']:+.2f},\\; {c['ci_high']:+.2f}]$ \\\\"
        for c in ols["coefficients"]
    )

    replacements = {
        "<<RAW_COUNT>>": f"{meta['raw_crawled_count']:,}",
        "<<CAT_COUNT>>": f"{meta['catalog_models_count']:,}",
        "<<CLEAN_COUNT>>": f"{meta['clean_sample_count']:,}",
        "<<STEP1_CNT>>": f"{audit['step1_valid_fields']:,}",
        "<<ACCIDENT_CNT>>": f"{audit['step2_removed_accident_cars']:,}",
        "<<STEP2_CNT>>": f"{audit['step2_after_no_accident']:,}",
        "<<STEP3_CNT>>": f"{audit['step3_after_msrp_match']:,}",
        "<<IQR_REMOVED>>": f"{audit['step5_iqr_removed']:,}",
        "<<BEV_R2>>": f"{all_c['BEV']['fit']['r2']:.4f}",
        "<<BEV_RMSE>>": f"{all_c['BEV']['fit']['rmse']:.2f}",
        "<<BEV_Y1>>": f"{all_c['BEV']['means'][0]:.1f}",
        "<<BEV_Y1_DROP>>": f"{kpi['bev_y1_drop']:.1f}",
        "<<BEV_Y3>>": f"{kpi['bev_y3_rate']:.1f}",
        "<<BEV_HALF>>": f"{kpi['bev_half_life']}",
        "<<ICE_Y3>>": f"{kpi['ice_y3_rate']:.1f}",
        "<<HEV_Y3>>": f"{kpi['hev_y3_rate']:.1f}",
        "<<ICE_HALF>>": f"{kpi['ice_half_life']}",
        "<<HEV_HALF>>": f"{kpi['hev_half_life']}",
        "<<GAP_Y3>>": f"{kpi['gap_y3_ice_bev']:.1f}",
        "<<BUD_G3>>": f"{res['curves_by_tier']['budget']['gap_ice_vs_bev'][2]:+.1f}",
        "<<MID_G3>>": f"{res['curves_by_tier']['mid']['gap_ice_vs_bev'][2]:+.1f}",
        "<<LUX_G3>>": f"{res['curves_by_tier']['luxury']['gap_ice_vs_bev'][2]:+.1f}",
        "<<ANOVA_R2>>": f"{res['anova']['energy_x_price_tier']['r2']:.4f}",
        "<<OLS_N>>": f"{ols['n_obs']:,}",
        "<<OLS_R2>>": f"{ols['r2']:.4f}",
        "<<OLS_F>>": f"{ols['f_stat']:.1f}",
        "<<RF_R2>>": f"{rf['cv5_r2_mean']:.4f}",
        "<<RF_MAE>>": f"{rf['cv5_mae_mean']:.2f}",
        "<<DESC_ROWS>>": desc_rows,
        "<<MC_ROWS>>": mc_rows,
        "<<HT_ROWS>>": ht_rows,
        "<<ANOVA_ROWS>>": anova_rows,
        "<<OLS_ROWS>>": ols_rows,
    }

    tex_out = TEX_TEMPLATE
    for token, val in replacements.items():
        tex_out = tex_out.replace(token, val)

    OUT_TEX.write_text(tex_out, encoding="utf-8")
    print(f"[LaTeX] 实验报告源码已生成: {OUT_TEX} ({OUT_TEX.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
