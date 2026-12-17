# -*- coding: utf-8 -*-
"""可视化与数据导出 —— matplotlib 成长曲线 + CSV/Excel 导出

第三方库（matplotlib / pandas / openpyxl）采用延迟导入，
核心采集功能仅依赖标准库 + requests，不影响主流程。
"""

import os
import csv
from datetime import datetime

import storage
from config import REPORT_DIR


# ------------------------------------------------------------------
# matplotlib 延迟导入 + 字体初始化
# ------------------------------------------------------------------
def _ensure_matplotlib():
    """首次调用时初始化 matplotlib 全局配置。失败返回 None。"""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        for _font in ["Microsoft YaHei", "SimHei", "SimSun", "KaiTi"]:
            try:
                plt.rcParams["font.sans-serif"] = [_font]
                break
            except Exception:
                pass
        plt.rcParams["axes.unicode_minus"] = False
        return plt
    except ImportError:
        print("[提示] 需要 matplotlib 才能画图：pip install matplotlib")
        return None


# ------------------------------------------------------------------
# 成长曲线图（单个UP主）
# ------------------------------------------------------------------
def plot_growth_curve(mid, save_path=None):
    """绘制单个UP主粉丝 + 总播放量成长双曲线。"""
    plt = _ensure_matplotlib()
    if plt is None:
        return None

    metrics = storage.load_metrics_by_mid(mid)
    if len(metrics) < 2:
        print(f"[图表] mid={mid} 历史记录不足（>=2条才能画曲线），当前 {len(metrics)} 条")
        return None

    metrics = sorted(metrics, key=lambda r: r["timestamp"])
    dates = [datetime.fromtimestamp(r["timestamp"]).strftime("%m-%d") for r in metrics]
    fans = [r.get("fans", 0) for r in metrics]
    views = [r.get("view_total", 0) for r in metrics]

    name = metrics[-1].get("name") or f"UP-{mid}"

    fig, ax1 = plt.subplots(figsize=(10, 5))
    fig.suptitle(f"UP主成长曲线 - {name} (mid={mid})", fontsize=14)

    ax1.set_xlabel("日期")
    ax1.set_ylabel("粉丝数", color="#1f77b4")
    ax1.plot(dates, fans, marker="o", color="#1f77b4", label="粉丝数")
    ax1.tick_params(axis="y", labelcolor="#1f77b4")
    ax1.grid(True, alpha=0.3)

    ax2 = ax1.twinx()
    ax2.set_ylabel("总播放量", color="#ff7f0e")
    ax2.plot(dates, views, marker="s", color="#ff7f0e", label="总播放量")
    ax2.tick_params(axis="y", labelcolor="#ff7f0e")

    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper left")

    plt.xticks(rotation=45)
    fig.tight_layout()

    if save_path is None:
        save_path = os.path.join(REPORT_DIR, f"growth_{mid}.png")
    fig.savefig(save_path, dpi=120)
    plt.close(fig)
    print(f"[图表] 已保存 -> {save_path}")
    return save_path


# ------------------------------------------------------------------
# 多UP主横向对比柱状图
# ------------------------------------------------------------------
def plot_comparison_bar(mid_list=None, save_path=None):
    plt = _ensure_matplotlib()
    if plt is None:
        return None

    from analyzer import compare_ups
    rows = compare_ups(mid_list)
    if not rows or not any(r.get("fans") for r in rows):
        print("[图表] 无有效对比数据")
        return None

    names = [(r.get("name") or r.get("mid", "?"))[:10] for r in rows]
    fans = [r.get("fans", 0) for r in rows]
    daily_growth = [r.get("growth_daily_fans", 0) for r in rows]

    x = range(len(rows))
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))
    fig.suptitle("UP主横向对比", fontsize=14)

    ax1.bar(list(x), fans, color="#1f77b4")
    ax1.set_title("最新粉丝数")
    ax1.set_xticks(list(x))
    ax1.set_xticklabels(names, rotation=30, ha="right")
    ax1.grid(axis="y", alpha=0.3)

    ax2.bar(list(x), daily_growth, color="#2ca02c")
    ax2.set_title("日均涨粉（最近周期）")
    ax2.set_xticks(list(x))
    ax2.set_xticklabels(names, rotation=30, ha="right")
    ax2.grid(axis="y", alpha=0.3)

    fig.tight_layout()
    if save_path is None:
        save_path = os.path.join(REPORT_DIR, "comparison.png")
    fig.savefig(save_path, dpi=120)
    plt.close(fig)
    print(f"[图表] 已保存 -> {save_path}")
    return save_path


# ------------------------------------------------------------------
# 数据导出（不依赖 pandas，用原生 csv 即可）
# ------------------------------------------------------------------
def export_csv(out_path=None):
    """导出完整历史指标 CSV（UTF-8 BOM，Excel可直接打开）"""
    rows = storage.load_metrics()
    if not rows:
        print("[导出] 暂无数据")
        return None
    if out_path is None:
        out_path = os.path.join(REPORT_DIR, "metrics_export.csv")
    # 取存储模块的表头
    from storage import METRICS_FIELDS
    with open(out_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=METRICS_FIELDS)
        writer.writeheader()
        for r in rows:
            writer.writerow({k: r.get(k, "") for k in METRICS_FIELDS})
    print(f"[导出] CSV -> {out_path}  ({len(rows)} 行)")
    return out_path


def export_excel(out_path=None):
    """导出 Excel，多 sheet：档案 + 历史 + 对比。依赖 pandas + openpyxl。"""
    try:
        import pandas as pd
    except ImportError:
        print("[提示] 需要 pandas + openpyxl 才能导出 Excel：pip install pandas openpyxl")
        return export_csv()

    from analyzer import compare_ups

    profiles = storage.load_profiles()
    metrics = storage.load_metrics()
    comparison = compare_ups()

    if not metrics and not profiles:
        print("[导出] 暂无数据")
        return None

    if out_path is None:
        out_path = os.path.join(REPORT_DIR, f"up_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx")

    sheets = {}
    if profiles:
        sheets["UP档案"] = pd.DataFrame(list(profiles.values()))
    if metrics:
        sheets["历史指标"] = pd.DataFrame(metrics)
    if comparison:
        sheets["对比分析"] = pd.DataFrame(comparison)

    try:
        with pd.ExcelWriter(out_path, engine="openpyxl") as writer:
            for name, df in sheets.items():
                df.to_excel(writer, sheet_name=name, index=False)
        print(f"[导出] Excel -> {out_path}")
        return out_path
    except ImportError:
        print("[提示] 缺少 openpyxl，回退到 CSV 导出")
        return export_csv()
