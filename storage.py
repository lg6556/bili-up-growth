# -*- coding: utf-8 -*-
"""数据存储模块 —— JSON档案 + CSV历史指标 + 增量逻辑"""

import os
import json
import csv
import time
from datetime import datetime

from config import (
    UP_LIST_FILE, UP_PROFILES_FILE, METRICS_CSV_FILE, STATE_FILE,
    DEFAULT_UP_LIST,
)


# CSV 表头
METRICS_FIELDS = [
    "timestamp", "date", "mid", "name",
    "fans", "following", "archive_count", "article_count",
    "view_total", "like_total", "danmaku_total", "reply_total",
    "coin_total", "favorite_total", "share_total",
]


# ------------------------------------------------------------------
# UP主清单读写
# ------------------------------------------------------------------
def load_up_list():
    """加载UP主UID清单。首次运行若无文件则创建默认清单。"""
    if not os.path.exists(UP_LIST_FILE):
        with open(UP_LIST_FILE, "w", encoding="utf-8") as f:
            f.write("# B站UP主UID清单（自动生成，请按需编辑）\n")
            for uid in DEFAULT_UP_LIST:
                f.write(f"{uid}\n")
        return DEFAULT_UP_LIST[:]

    uids = []
    with open(UP_LIST_FILE, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            # 允许带 # 注释的行：取 # 前部分
            line = line.split("#", 1)[0].strip()
            if line:
                uids.append(line)
    return uids


# ------------------------------------------------------------------
# 档案 JSON
# ------------------------------------------------------------------
def load_profiles():
    """加载所有UP主档案（dict: mid -> profile）"""
    if not os.path.exists(UP_PROFILES_FILE):
        return {}
    try:
        with open(UP_PROFILES_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError):
        return {}


def save_profiles(profiles):
    """保存档案。profiles: dict mid -> profile dict"""
    with open(UP_PROFILES_FILE, "w", encoding="utf-8") as f:
        json.dump(profiles, f, ensure_ascii=False, indent=2)


def merge_profile(profiles, new_data):
    """
    将新采集到的 UP主数据合并进 profiles（dict）。
    保留首次发现时间，覆盖最新值。
    """
    mid = str(new_data["mid"])
    now_ts = new_data.get("fetched_at", int(time.time()))

    if mid in profiles:
        existing = profiles[mid]
        existing.update(new_data)
        existing["first_seen"] = existing.get("first_seen", now_ts)
        existing["last_updated"] = now_ts
        profiles[mid] = existing
    else:
        new_data["first_seen"] = now_ts
        new_data["last_updated"] = now_ts
        profiles[mid] = new_data

    return profiles


# ------------------------------------------------------------------
# 历史指标 CSV（append-only）
# ------------------------------------------------------------------
def _ensure_csv_header():
    """若CSV不存在则创建并写表头"""
    if not os.path.exists(METRICS_CSV_FILE):
        with open(METRICS_CSV_FILE, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(METRICS_FIELDS)


def append_metrics(records):
    """
    批量追加指标记录。records 为 list[dict]，
    每个 dict 至少含 METRICS_FIELDS 中的字段（缺失填0）。
    """
    _ensure_csv_header()
    with open(METRICS_CSV_FILE, "a", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=METRICS_FIELDS)
        for rec in records:
            row = {k: rec.get(k, 0) for k in METRICS_FIELDS}
            # 确保 timestamp/date 有值
            if not row["timestamp"]:
                row["timestamp"] = int(time.time())
            if not row["date"]:
                row["date"] = datetime.fromtimestamp(row["timestamp"]).strftime("%Y-%m-%d")
            writer.writerow(row)


def load_metrics():
    """读取全部历史指标，返回 list[dict]"""
    if not os.path.exists(METRICS_CSV_FILE):
        return []
    with open(METRICS_CSV_FILE, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    # 类型转换
    int_fields = [
        "timestamp", "fans", "following", "archive_count", "article_count",
        "view_total", "like_total", "danmaku_total", "reply_total",
        "coin_total", "favorite_total", "share_total",
    ]
    for r in rows:
        for k in int_fields:
            try:
                r[k] = int(float(r.get(k, 0) or 0))
            except (ValueError, TypeError):
                r[k] = 0
    return rows


def load_metrics_by_mid(mid):
    """按 mid 过滤并按 timestamp 升序返回"""
    mid = str(mid)
    rows = [r for r in load_metrics() if str(r.get("mid")) == mid]
    rows.sort(key=lambda r: r.get("timestamp", 0))
    return rows


# ------------------------------------------------------------------
# 采集状态（用于增量调度）
# ------------------------------------------------------------------
def load_state():
    if not os.path.exists(STATE_FILE):
        return {"last_collect_time": 0, "last_collect_date": "", "collect_count": 0}
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError):
        return {"last_collect_time": 0, "last_collect_date": "", "collect_count": 0}


def save_state(state):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


# ------------------------------------------------------------------
# 增量合并：把 fetcher 返回的 batch 统一落盘
# ------------------------------------------------------------------
def persist_batch(batch_dict):
    """
    batch_dict: {mid_str: fetcher_data_dict, ...}
    返回 profiles 更新、records 记录数。
    """
    profiles = load_profiles()
    records = []
    now_ts = int(time.time())
    now_date = datetime.fromtimestamp(now_ts).strftime("%Y-%m-%d")

    for mid, data in batch_dict.items():
        profiles = merge_profile(profiles, data)
        # 构造一条 CSV 增量记录
        row = {k: data.get(k, 0) for k in METRICS_FIELDS}
        row["timestamp"] = now_ts
        row["date"] = now_date
        row["mid"] = mid
        records.append(row)

    save_profiles(profiles)
    append_metrics(records)

    # 更新状态
    state = load_state()
    state["last_collect_time"] = now_ts
    state["last_collect_date"] = now_date
    state["collect_count"] = state.get("collect_count", 0) + len(batch_dict)
    save_state(state)

    return len(batch_dict), len(records)
