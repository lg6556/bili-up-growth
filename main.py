# -*- coding: utf-8 -*-
"""B站UP主成长数据分析平台 —— 主入口 CLI

用法：
  python main.py discover           # 发现新UP主UID（写入 up_pool.json）
  python main.py collect            # 采集 up_list.txt 里所有UP主
  python main.py collect <mid>...   # 只采集指定UP主
  python main.py collect-next       # 从 UID 池采下一批（默认30个）
  python main.py run                # 完整链路：discover + collect-next 一批
  python main.py bootstrap [N]      # 初始化批处理，目标 N 条历史（默认500）
  python main.py pool               # 查看 UID 池统计
  python main.py list               # 查看已采集的UP主档案
  python main.py report <mid>       # 单个UP主成长报告
  python main.py compare            # 多UP主横向对比
  python main.py chart-all          # 成长曲线 + 对比柱状图（需matplotlib）
  python main.py export             # 导出 CSV + Excel
  python main.py state              # 查看采集状态
  python main.py daemon             # 每日定时采集（需schedule库）
  python main.py help               # 帮助
"""

import sys
import os
import time

# 确保项目根目录在 path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import storage
import analyzer
import dashboard
import scheduler
from discoverer import UPDiscoverer, get_pool_path


def print_banner():
    print("=" * 60)
    print("  B站 UP主成长数据分析平台")
    print("=" * 60)
    print()


def print_usage():
    print(__doc__)


def _ts_to_str(ts):
    if not ts:
        return "-"
    from datetime import datetime
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")


# ------------------------------------------------------------------
# 命令实现
# ------------------------------------------------------------------
def cmd_discover(_args):
    d = UPDiscoverer()
    total, new = d.discover()
    pool_path = get_pool_path()
    print(f"\n[完成] 池={total} 新增={new}  -> {pool_path}")


def cmd_collect(args):
    if args:
        mid_list = [a for a in args if a and not a.startswith("-")]
    else:
        mid_list = storage.load_up_list()
    scheduler.run_once(mid_list)


def cmd_collect_next(args):
    size = 30
    if args:
        try:
            size = int(args[0])
        except ValueError:
            pass
    scheduler.collect_batch(batch_size=size)


def cmd_run(_args):
    scheduler.run_incremental()


def cmd_daily(args):
    """每天稳定产出 N 条真实快照（默认500）"""
    target = 500
    if args:
        try:
            target = int(args[0])
        except ValueError:
            pass
    scheduler.collect_daily_500(target=target)


def cmd_bootstrap(args):
    target = 500
    if args:
        try:
            target = int(args[0])
        except ValueError:
            pass
    scheduler.bootstrap(target_records=target)


def cmd_pool(_args):
    pool = scheduler.load_pool_uids()
    collected = scheduler.load_collected_mids()
    pending = scheduler.get_pending_uids()
    print(f"UID 池统计 ({get_pool_path()}):")
    print(f"  池内总数     : {len(pool)} 个")
    print(f"  已采集       : {len(collected)} 个")
    print(f"  待采集       : {len(pending)} 个")
    print(f"\n  样例 UID (前10):")
    for mid in pool[:10]:
        mark = "*" if mid in collected else " "
        print(f"    {mark} {mid}")
    if len(pool) > 10:
        print(f"    ... 省略 {len(pool) - 10} 个")


def cmd_list(_args):
    up_list = storage.load_up_list()
    profiles = storage.load_profiles()
    print(f"UP主清单（共 {len(up_list)} 个）：")
    print("-" * 60)
    for mid in up_list:
        p = profiles.get(mid, {})
        name = p.get("name", "（尚未采集）")
        fans = p.get("fans", 0)
        views = p.get("view_total", 0)
        updated = p.get("last_updated", 0)
        last_str = _ts_to_str(updated) if updated else "-"
        print(f"  mid={mid:<18} {name:<20} 粉丝={fans:>10,}  播放={views:>14,}  更新={last_str}")
    print("-" * 60)


def cmd_report(args):
    if not args:
        print("用法: python main.py report <mid>")
        return
    analyzer.print_growth_report(args[0])


def cmd_compare(_args):
    rows = analyzer.compare_ups()
    analyzer.print_comparison(rows)


def cmd_chart_all(_args):
    mid_list = list(storage.load_profiles().keys())
    if not mid_list:
        print("[图表] 没有已采集的UP主，先跑 collect")
        return
    for mid in mid_list:
        dashboard.plot_growth_curve(mid)
    dashboard.plot_comparison_bar()


def cmd_export(_args):
    dashboard.export_csv()
    dashboard.export_excel()


def cmd_state(_args):
    state = storage.load_state()
    profiles = storage.load_profiles()
    metrics = storage.load_metrics()
    pending = scheduler.get_pending_uids()
    pool = scheduler.load_pool_uids()
    print("采集状态：")
    print(f"  上次采集时间 : {_ts_to_str(state.get('last_collect_time', 0))}")
    print(f"  累计采集次数 : {state.get('collect_count', 0)}")
    print(f"  UP主档案数   : {len(profiles)}")
    print(f"  历史指标记录 : {len(metrics)} 条")
    if metrics:
        print(f"  时间范围     : {metrics[0].get('date')} ~ {metrics[-1].get('date')}")
    print()
    print("UID 池状态：")
    print(f"  池内总数     : {len(pool)}")
    print(f"  已采集       : {len(pool) - len(pending)}")
    print(f"  待采集       : {len(pending)}")


def cmd_daemon(_args):
    s = scheduler.CollectorScheduler()
    s.run_forever()


# ------------------------------------------------------------------
# 命令分发
# ------------------------------------------------------------------
COMMANDS = {
    "discover":     cmd_discover,
    "collect":      cmd_collect,
    "collect-next": cmd_collect_next,
    "run":          cmd_run,
    "daily":         cmd_daily,
    "bootstrap":    cmd_bootstrap,
    "pool":         cmd_pool,
    "list":         cmd_list,
    "report":       cmd_report,
    "compare":      cmd_compare,
    "chart-all":    cmd_chart_all,
    "export":       cmd_export,
    "state":        cmd_state,
    "daemon":       cmd_daemon,
    "help":         lambda _a: print_usage(),
    "--help":       lambda _a: print_usage(),
    "-h":           lambda _a: print_usage(),
}


def main():
    print_banner()

    args = sys.argv[1:]
    if not args:
        print_usage()
        print("\n推荐流程：")
        print("  1) python main.py discover       # 发现UP主UID")
        print("  2) python main.py bootstrap 500   # 初始化批处理500条数据")
        print("  3) python main.py run             # 每日增量运行")
        print("  4) python main.py export          # 导出报表")
        return 0

    cmd = args[0].lower()
    handler = COMMANDS.get(cmd)
    if handler is None:
        print(f"未知命令: {cmd}\n")
        print_usage()
        return 1

    try:
        handler(args[1:])
    except KeyboardInterrupt:
        print("\n已中断")
    except Exception as e:
        import traceback
        print(f"[错误] {e}")
        traceback.print_exc()
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
