# -*- coding: utf-8 -*-
"""
燃油车与新能源车二手保值率衰减曲线对比数据分析项目
阶段四(A-2)：PyEcharts 交互可视化图表导出 (generate_pyecharts.py)
严格呼应《Python 数据分析》第 8 章 PyEcharts 数据可视化编程要求。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from pyecharts import options as opts
from pyecharts.charts import Bar, HeatMap, Line, Scatter

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
OUT_DIR = PROJECT_ROOT / "figures" / "pyecharts"
OUT_DIR.mkdir(parents=True, exist_ok=True)
RES_JSON = DATA_DIR / "analysis_results.json"

# 科研学术配色
COL_ICE = "#1E40AF"
COL_HEV = "#6D28D9"
COL_BEV = "#0D9488"
COL_GAP = "#C2410C"


def build_decay_line(res: dict) -> None:
    c = res["curves_by_tier"]["all"]
    ages = [f"第{a}年" for a in c["ages"]]

    chart = (
        Line(init_opts=opts.InitOpts(width="1080px", height="540px", page_title="PyEcharts - 燃油与新能源保值率衰减曲线"))
        .add_xaxis(ages)
        .add_yaxis(
            "燃油车 ICE (%)",
            c["ICE"]["means"],
            is_smooth=True,
            symbol="circle",
            symbol_size=8,
            linestyle_opts=opts.LineStyleOpts(width=3, color=COL_ICE),
            itemstyle_opts=opts.ItemStyleOpts(color=COL_ICE),
        )
        .add_yaxis(
            "混动/插混 HEV·PHEV (%)",
            c["HEV_PHEV"]["means"],
            is_smooth=True,
            symbol="diamond",
            symbol_size=8,
            linestyle_opts=opts.LineStyleOpts(width=2.5, type_="dotted", color=COL_HEV),
            itemstyle_opts=opts.ItemStyleOpts(color=COL_HEV),
        )
        .add_yaxis(
            "纯电车 BEV (%)",
            c["BEV"]["means"],
            is_smooth=True,
            symbol="rect",
            symbol_size=8,
            linestyle_opts=opts.LineStyleOpts(width=3, type_="dashed", color=COL_BEV),
            itemstyle_opts=opts.ItemStyleOpts(color=COL_BEV),
            markline_opts=opts.MarkLineOpts(data=[opts.MarkLineItem(y=50, name="50%半衰线")]),
        )
        .set_global_opts(
            title_opts=opts.TitleOpts(
                title="燃油车与新能源车 1–8 年二手保值率衰减曲线对比 (PyEcharts)",
                subtitle=f"基于 {res['meta']['clean_sample_count']:,} 条清洗实采二手车挂牌数据",
            ),
            tooltip_opts=opts.TooltipOpts(trigger="axis"),
            yaxis_opts=opts.AxisOpts(min_=15, max_=95, axislabel_opts=opts.LabelOpts(formatter="{value}%")),
            toolbox_opts=opts.ToolboxOpts(is_show=True),
        )
    )
    chart.render(str(OUT_DIR / "01_decay_curves_pyecharts.html"))


def build_gap_bar(res: dict) -> None:
    c = res["curves_by_tier"]["all"]
    ages = [f"第{a}年" for a in c["ages"]]

    chart = (
        Bar(init_opts=opts.InitOpts(width="1080px", height="500px", page_title="PyEcharts - 年度边际折损对比"))
        .add_xaxis(ages)
        .add_yaxis("燃油车 ICE 边际折损(pp)", c["ICE"]["marginal_drop"], itemstyle_opts=opts.ItemStyleOpts(color=COL_ICE))
        .add_yaxis("混动/插混 边际折损(pp)", c["HEV_PHEV"]["marginal_drop"], itemstyle_opts=opts.ItemStyleOpts(color=COL_HEV))
        .add_yaxis("纯电车 BEV 边际折损(pp)", c["BEV"]["marginal_drop"], itemstyle_opts=opts.ItemStyleOpts(color=COL_BEV))
        .set_global_opts(
            title_opts=opts.TitleOpts(title="各动力类型分年度边际残值折损对比 (PyEcharts)"),
            tooltip_opts=opts.TooltipOpts(trigger="axis", axis_pointer_type="shadow"),
            yaxis_opts=opts.AxisOpts(axislabel_opts=opts.LabelOpts(formatter="-{value}pp")),
            toolbox_opts=opts.ToolboxOpts(is_show=True),
        )
    )
    chart.render(str(OUT_DIR / "02_marginal_drop_pyecharts.html"))


def build_heatmap(res: dict) -> None:
    hm = res["mileage_age_heatmap"]
    ages = [f"{a}年" for a in hm["ages"]]
    mbins = hm["mileage_bins"]
    data_bev = [[x[0], x[1], x[2]] for x in hm["BEV"] if x[2] is not None]

    chart = (
        HeatMap(init_opts=opts.InitOpts(width="1040px", height="500px", page_title="PyEcharts - 纯电车龄里程热力图"))
        .add_xaxis(ages)
        .add_yaxis("纯电保值率(%)", mbins, data_bev, label_opts=opts.LabelOpts(is_show=True, position="inside"))
        .set_global_opts(
            title_opts=opts.TitleOpts(title="纯电车 (BEV) 车龄 × 里程二维联合保值率热力图 (PyEcharts)"),
            visualmap_opts=opts.VisualMapOpts(
                min_=20, max_=85, is_calculable=True, orient="horizontal", pos_left="center",
                range_color=["#CCFBF1", "#2DD4BF", "#0D9488", "#1E40AF"],
            ),
        )
    )
    chart.render(str(OUT_DIR / "03_bev_heatmap_pyecharts.html"))


def main() -> None:
    res = json.loads(RES_JSON.read_text(encoding="utf-8"))
    build_decay_line(res)
    build_gap_bar(res)
    build_heatmap(res)
    print(f"[PyEcharts] 3 个交互式 HTML 图表已导出至: {OUT_DIR}")


if __name__ == "__main__":
    main()
