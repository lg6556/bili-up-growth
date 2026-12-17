# -*- coding: utf-8 -*-
"""数据分析模块 —— 成长速度计算、UP主对比、报告生成"""

from datetime import datetime, timedelta

import storage


# 关注的核心指标
CORE_METRICS = ["fans", "view_total", "like_total", "archive_count"]


def _safe_delta(a, b):
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return 0
    d = a - b
    return d if d >= 0 else 0


def _safe_ratio(delta, base):
    if not base or base <= 0 or delta <= 0:
        return 0.0
    return delta / base * 100.0


# ------------------------------------------------------------------
# 单个UP主的成长分析
# ------------------------------------------------------------------
def analyze_growth(mid, metrics=None):
    """
    分析一个UP主的成长曲线。
    返回 dict，包含：
      - mid, name
      - latest / first（最新与最早记录的核心指标快照）
      - deltas：总增长、日均增长、周均增长
      - growth_rates：百分比增长率
      - record_count, time_span_days
    """
    if metrics is None:
        metrics = storage.load_metrics_by_mid(mid)

    if len(metrics) < 2:
        return {
            "mid": mid,
            "name": metrics[0]["name"] if metrics else "未知",
            "record_count": len(metrics),
            "time_span_days": 0,
            "deltas": {},
            "growth_rates": {},
            "note": "记录不足，无法计算成长速度（需要>=2条）",
        }

    metrics_sorted = sorted(metrics, key=lambda r: r["timestamp"])
    first, last = metrics_sorted[0], metrics_sorted[-1]

    # 跨时长
    span_sec = max(last["timestamp"] - first["timestamp"], 1)
    span_days = span_sec / 86400.0
    daily_factor = span_days if span_days > 0 else 1.0
    weekly_factor = max(span_days / 7.0, 1.0)

    deltas = {}
    rates = {}
    for key in CORE_METRICS:
        d = _safe_delta(last.get(key, 0), first.get(key, 0))
        deltas[key] = {
            "total": d,
            "daily_avg": d / daily_factor,
            "weekly_avg": d / weekly_factor,
        }
        rates[key] = {
            "total_pct": round(_safe_ratio(d, first.get(key, 0)), 2),
            "daily_pct": round(_safe_ratio(d, first.get(key, 0)) / daily_factor, 3),
        }

    return {
        "mid": mid,
        "name": last.get("name") or first.get("name") or "未知",
        "record_count": len(metrics_sorted),
        "time_span_days": round(span_days, 2),
        "first_date": first.get("date", ""),
        "latest_date": last.get("date", ""),
        "first": {k: first.get(k, 0) for k in ["date", *CORE_METRICS]},
        "latest": {k: last.get(k, 0) for k in ["date", *CORE_METRICS]},
        "deltas": deltas,
        "growth_rates": rates,
    }


# ------------------------------------------------------------------
# 多UP主横向对比
# ------------------------------------------------------------------
def compare_ups(mid_list=None):
    """
    横向对比多个UP主最新指标与成长速度。
    返回 list[dict]，每行一个UP主，含最新快照 + 成长速度。
    """
    if mid_list is None:
        profiles = storage.load_profiles()
        mid_list = list(profiles.keys())
    else:
        profiles = storage.load_profiles()

    rows = []
    for mid in mid_list:
        metrics = storage.load_metrics_by_mid(mid)
        if not metrics:
            # 没历史记录但有档案
            profile = profiles.get(mid, {})
            rows.append({
                "mid": mid,
                "name": profile.get("name", "未知"),
                "fans": profile.get("fans", 0),
                "view_total": profile.get("view_total", 0),
                "record_count": 0,
                "growth_daily_fans": 0,
                "growth_total_fans": 0,
                "note": "无历史采集记录",
            })
            continue

        analysis = analyze_growth(mid, metrics)
        metrics_sorted = sorted(metrics, key=lambda r: r["timestamp"])
        snapshot = analysis.get("latest") or metrics_sorted[-1]

        if analysis.get("note"):
            # 记录不足，直接用快照，成长速度填0
            rows.append({
                "mid": mid,
                "name": analysis["name"],
                "fans": snapshot.get("fans", 0),
                "view_total": snapshot.get("view_total", 0),
                "like_total": snapshot.get("like_total", 0),
                "archive_count": snapshot.get("archive_count", 0),
                "record_count": analysis["record_count"],
                "time_span_days": analysis["time_span_days"],
                "growth_total_fans": 0,
                "growth_daily_fans": 0,
                "growth_rate_fans_pct": 0,
                "growth_daily_views": 0,
                "note": "记录不足2条，无法计算成长速度",
            })
        else:
            latest = snapshot
            rows.append({
                "mid": mid,
                "name": analysis["name"],
                "fans": latest.get("fans", 0),
                "view_total": latest.get("view_total", 0),
                "like_total": latest.get("like_total", 0),
                "archive_count": latest.get("archive_count", 0),
                "record_count": analysis["record_count"],
                "time_span_days": analysis["time_span_days"],
                "growth_total_fans": analysis["deltas"]["fans"]["total"],
                "growth_daily_fans": round(analysis["deltas"]["fans"]["daily_avg"], 1),
                "growth_rate_fans_pct": analysis["growth_rates"]["fans"]["total_pct"],
                "growth_daily_views": round(analysis["deltas"]["view_total"]["daily_avg"], 1),
            })

    # 按粉丝数降序
    rows.sort(key=lambda r: r.get("fans", 0), reverse=True)
    return rows


# ------------------------------------------------------------------
# 控制台表格渲染（终端友好）
# ------------------------------------------------------------------
def _fmt_num(n):
    """数字格式化：万/亿"""
    if not isinstance(n, (int, float)):
        return "?"
    n = float(n)
    if abs(n) >= 1e8:
        return f"{n / 1e8:.2f}亿"
    if abs(n) >= 1e4:
        return f"{n / 1e4:.2f}万"
    return f"{int(n)}"


def print_comparison(rows):
    """打印UP主对比表格（控制台）"""
    if not rows:
        print("暂无数据")
        return

    header = (
        f"{'名称':<18} {'粉丝':>12} {'播放':>14} {'日均涨粉':>10} "
        f"{'涨粉率':>8} {'记录数':>8}"
    )
    print("-" * len(header))
    print("UP主对比")
    print("-" * len(header))
    print(header)
    print("-" * len(header))
    for r in rows:
        print(
            f"{(r.get('name') or r.get('mid','?'))[:16]:<18} "
            f"{_fmt_num(r.get('fans', 0)):>12} "
            f"{_fmt_num(r.get('view_total', 0)):>14} "
            f"{_fmt_num(r.get('growth_daily_fans', 0)):>10} "
            f"{r.get('growth_rate_fans_pct', 0):>7}% "
            f"{r.get('record_count', 0):>8}"
        )
    print("-" * len(header))


def print_growth_report(mid):
    """打印单个UP主的详细成长报告"""
    analysis = analyze_growth(mid)
    print(f"\n{'='*60}")
    print(f"UP主成长报告  mid={analysis['mid']}  昵称={analysis['name']}")
    print(f"{'='*60}")
    if analysis.get("note"):
        print(f"  {analysis['note']}")
        return

    print(f"  采集记录数 : {analysis['record_count']}")
    print(f"  时间跨度   : {analysis['time_span_days']} 天  "
          f"({analysis['first_date']} ~ {analysis['latest_date']})")
    print()
    print(f"  {'指标':<12} {'起始':>14} {'最新':>14} {'总增长':>14} "
          f"{'日均':>12} {'增长率':>8}")
    print(f"  {'-'*74}")
    for key in CORE_METRICS:
        first_v = analysis["first"].get(key, 0)
        last_v = analysis["latest"].get(key, 0)
        d = analysis["deltas"][key]
        r = analysis["growth_rates"][key]
        print(
            f"  {key:<12} "
            f"{_fmt_num(first_v):>14} {_fmt_num(last_v):>14} "
            f"{_fmt_num(d['total']):>14} {_fmt_num(d['daily_avg']):>12} "
            f"{r['total_pct']:>7}%"
        )
    print(f"{'='*60}\n")
