# -*- coding: utf-8 -*-
"""定时调度与采集编排 —— 核心：每天 500 条真实快照

数据量增长的正确逻辑：
  1. 对已有 UID 反复采集快照（产生时间序列数据，才有成长分析价值）
  2. 不断发现新 UID 补充池子（保持日增量 500+ 的容量）
"""

import os
import json
import time
import threading
from datetime import datetime

import storage
from fetcher import BilibiliFetcher
from discoverer import UPDiscoverer, UP_POOL_FILE
from config import DAILY_COLLECT_TIME

BATCH_SIZE = 30      # 单次采集 UID 数（风控安全值）


# ------------------------------------------------------------------
# UID 池查询
# ------------------------------------------------------------------
def load_pool_uids():
    if not os.path.exists(UP_POOL_FILE):
        return []
    try:
        with open(UP_POOL_FILE, "r", encoding="utf-8") as f:
            return list(json.load(f).keys())
    except (json.JSONDecodeError, IOError):
        return []


def get_pending_uids():
    """池里还没采过的 UID（首次发现的）"""
    pool = load_pool_uids()
    collected = set(str(r.get("mid")) for r in storage.load_metrics())
    return [m for m in pool if m not in collected]


def get_mids_not_today():
    """池里今天还没采过的 UID（用于每日快照）"""
    pool = load_pool_uids()
    today = datetime.now().strftime("%Y-%m-%d")
    # 查今天采过哪些
    collected_today = set()
    for r in storage.load_metrics():
        if r.get("date") == today:
            collected_today.add(str(r.get("mid")))
    return [m for m in pool if m not in collected_today]


# ------------------------------------------------------------------
# 单次采集
# ------------------------------------------------------------------
def run_once(mid_list):
    """采集一批 UID，返回 (成功数, 新增记录数)"""
    if not mid_list:
        return 0, 0
    print(f"  [采] {len(mid_list)} 个 UID ...", end="", flush=True)
    fetcher = BilibiliFetcher()
    batch = fetcher.fetch_batch(mid_list)
    if not batch:
        print(" 全失败")
        return 0, 0
    ok, rec = storage.persist_batch(batch)
    print(f" 成功 {ok}/{len(mid_list)}  +{rec}条")
    return ok, rec


# ------------------------------------------------------------------
# 每天 500 条快照（核心方法）
# ------------------------------------------------------------------
def collect_daily_500(target=500, batch_size=BATCH_SIZE):
    """
    每天稳定产出 target（默认 500）条真实采集记录。
    
    策略：
      Round 1: discover 扩充池子（10个热门分区 + 宝藏）
      Round 2+: 优先采"今天没采过"的老 UID（快照增量）
                同时采"从未采过"的新 UID（补充池子）
      循环直到当天累计记录 >= target
    """
    print(f"\n{'='*60}")
    print(f"  每日采集  目标 {target} 条  批次 {batch_size}  开始于 {datetime.now():%Y-%m-%d %H:%M:%S}")
    print(f"{'='*60}")

    # 0. discover 扩充池子（先让 UID 池尽可能大）
    print(f"\n--- Step 1: 发现新 UID ---")
    discoverer = UPDiscoverer()
    total_pool, new_added = discoverer.discover(pages_per_category=20)

    # 1. 算一下今天已经有多少条，目标是"今天至少新增 target 条"
    today = datetime.now().strftime("%Y-%m-%d")
    metrics = storage.load_metrics()
    collected_today = [r for r in metrics if r.get("date") == today]
    existing_today = len(collected_today)
    # 注意：daily 的含义是"今天产出 target 条新记录"，不是"累计到 target"
    need = target  # 每天固定要产出 target 条
    print(f"\n--- Step 2: 今天已有 {existing_today} 条，今天还要新产出 {need} 条 ---")

    total_new = 0
    round_no = 0
    fallback_reuse = False   # 池子空了就重复采老 UID 产生快照

    while total_new < need:
        round_no += 1

        # 优先级 1: 从未采过的新 UID（补充档案）
        pending = get_pending_uids()
        # 优先级 2: 今天没采过的老 UID（产生时间序列快照）
        not_today = get_mids_not_today()

        combined = list(dict.fromkeys(pending + not_today))

        # 如果池真空了（所有 UID 今天都采过），discover 扩充
        if not combined:
            discoverer.discover(pages_per_category=10, silent=True)
            combined = list(dict.fromkeys(get_pending_uids() + get_mids_not_today()))

        # 还是空？fallback：重复采老 UID（同样 UID 多次采集 = 不同时间戳快照）
        if not combined:
            fallback_reuse = True
            all_pool = load_pool_uids()
            # 从已有档案里取（池可能空了但档案里有）
            if not all_pool:
                all_pool = list(storage.load_profiles().keys())
            # 打乱一点避免总是先采同一批
            import random as _r
            _r.shuffle(all_pool)
            combined = all_pool

            if not combined:
                print("  [失败] 没有任何可采集的 UID")
                break

        this_batch = combined[:batch_size]
        tag = "(复用老UID)" if fallback_reuse else ""
        print(f"\n  Round {round_no}  {tag}池={len(combined)}  本批={len(this_batch)}  已新增={total_new}/{need}")
        ok, rec = run_once(this_batch)
        total_new += rec

    # 3. 完成
    print(f"\n{'='*60}")
    metrics = storage.load_metrics()
    collected_today_final = sum(1 for r in metrics if r.get("date") == datetime.now().strftime("%Y-%m-%d"))
    print(f"  完成！今日 {collected_today_final} 条  累计 {len(metrics)} 条  UID 池 {total_pool}")
    print(f"{'='*60}\n")
    return collected_today_final


# ------------------------------------------------------------------
# bootstrap（一次性初始化，保留给课程演示）
# ------------------------------------------------------------------
def bootstrap(target_records=500, batch_size=BATCH_SIZE):
    """一次性打满 N 条记录（课程作业用）"""
    print(f"\n{'='*60}")
    print(f"  BOOTSTRAP  目标 {target_records} 条")
    print(f"{'='*60}")

    round_no = 0
    while True:
        round_no += 1
        metrics = storage.load_metrics()
        current = len(metrics)
        if current >= target_records:
            print(f"\n[BOOTSTRAP] 达成！{current} 条")
            break

        print(f"\n--- Round {round_no}  当前 {current}/{target_records} ---")
        discoverer = UPDiscoverer()
        discoverer.discover(pages_per_category=15, silent=(round_no > 1))

        pending = get_pending_uids()
        if not pending:
            print("  池耗尽，discover 后重试...")
            time.sleep(2)
            continue

        this_batch = pending[:batch_size]
        run_once(this_batch)

    print(f"\n{'='*60}")
    print(f"  BOOTSTRAP 完成！{len(storage.load_metrics())} 条")
    print(f"{'='*60}\n")


# ------------------------------------------------------------------
# 定时调度
# ------------------------------------------------------------------
def run_incremental(batch_size=BATCH_SIZE):
    """run 命令用：discover + 采一批新 UID"""
    discoverer = UPDiscoverer()
    discoverer.discover(silent=True)
    pending = get_pending_uids()[:batch_size]
    if not pending:
        pending = get_mids_not_today()[:batch_size]
    ok, rec = run_once(pending)
    print(f"[run] 成功 {ok} 新增 {rec}")
    return ok, rec


class CollectorScheduler:
    """每日定时调度器"""

    def __init__(self, collect_time=DAILY_COLLECT_TIME, daily_target=500):
        self.collect_time = collect_time
        self.daily_target = daily_target

    def run_forever(self):
        try:
            import schedule as _sched
        except ImportError:
            print("[提示] pip install schedule 才能用 daemon 命令")
            return

        print(f"[调度] 每日 {self.collect_time} 自动采集 {self.daily_target} 条")
        print("[调度] Ctrl+C 退出")
        _sched.every().day.at(self.collect_time).do(
            collect_daily_500, target=self.daily_target)

        try:
            while True:
                _sched.run_pending()
                time.sleep(30)
        except KeyboardInterrupt:
            print("\n[调度] 退出")
