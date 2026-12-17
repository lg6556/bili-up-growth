# -*- coding: utf-8 -*-
"""UP主发现模块 —— 多分区热门接口自动发现海量新UP主UID

数据源（全部分区热门 + 宝藏）：
  - popular 全站、番剧、国创、音乐、舞蹈、游戏、知识、科技、运动、汽车
  - precious 宝藏视频

每个分区可翻页 30 页，每页 20 条，理论 UID 池容量 ~6000+。
每天跑一次 discover 就能补充新 UID，配合批量采集稳定日增 500 条。
"""

import os
import time
import random
import json
import requests

from config import USER_AGENT, DATA_DIR, REQUEST_TIMEOUT

UP_POOL_FILE = os.path.join(DATA_DIR, "up_pool.json")


class UPDiscoverer:
    """多分区热门视频发现器"""

    # 11 个数据源（热门分区 rid 来自 B 站公开分区表）
    SOURCES = [
        # (显示名, rid)
        ("全站",  0),
        ("番剧",  11),
        ("国创",  152),
        ("音乐",  3),
        ("舞蹈",  129),
        ("游戏",  4),
        ("知识",  36),
        ("科技",  95),
        ("运动",  234),
        ("汽车",  250),
    ]
    PRECIOUS = ("宝藏", None)  # 宝藏视频单独处理（不翻页）

    POPULAR_URL = "https://api.bilibili.com/x/web-interface/popular"
    PRECIOUS_URL = "https://api.bilibili.com/x/web-interface/popular/precious"

    # 每个分区翻多少页（每页20条）。翻越多越全但越慢。
    PAGES_PER_CATEGORY = 20
    PAGE_SIZE = 20

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": USER_AGENT,
            "Referer": "https://www.bilibili.com/",
            "Accept": "application/json, text/plain, */*",
        })

    # ------------------------------------------------------------------
    # 池持久化
    # ------------------------------------------------------------------
    def load_pool(self):
        if not os.path.exists(UP_POOL_FILE):
            return {}
        try:
            with open(UP_POOL_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return {}

    def save_pool(self, pool):
        os.makedirs(os.path.dirname(UP_POOL_FILE), exist_ok=True)
        with open(UP_POOL_FILE, "w", encoding="utf-8") as f:
            json.dump(pool, f, ensure_ascii=False, indent=2)

    # ------------------------------------------------------------------
    # 底层：一个 URL + params 的发现
    # ------------------------------------------------------------------
    def _fetch_page(self, url, params):
        """请求一页，返回 [(mid, name), ...]。失败返回 None。"""
        time.sleep(0.8 + random.uniform(0, 0.6))
        try:
            resp = self.session.get(url, params=params, timeout=REQUEST_TIMEOUT)
            if resp.status_code != 200:
                return None
            d = resp.json()
            if d.get("code") != 0:
                return None
            data = d.get("data") or {}
            items = data.get("list", []) if isinstance(data, dict) else data
            results = []
            for it in items:
                if not isinstance(it, dict):
                    continue
                owner = it.get("owner") or {}
                mid = owner.get("mid")
                if mid:
                    results.append((str(mid), owner.get("name", "?")))
            return results
        except Exception:
            return None

    # ------------------------------------------------------------------
    # 主入口：发现新 UID
    # ------------------------------------------------------------------
    def discover(self, pages_per_category=None, silent=False):
        """
        遍历所有分区 + 宝藏，发现新 UID 并合并入持久化池。
        返回 (total_pool, newly_added)。
        """
        if pages_per_category is None:
            pages_per_category = self.PAGES_PER_CATEGORY

        if not silent:
            print(f"\n[=== 发现新UP主 ===] 共 {len(self.SOURCES)} 个分区，每分区 {pages_per_category} 页")
        pool = self.load_pool()
        before = len(pool)

        # 遍历热门分区
        for display, rid in self.SOURCES:
            new_count = 0
            for pn in range(1, pages_per_category + 1):
                items = self._fetch_page(self.POPULAR_URL, {
                    "ps": self.PAGE_SIZE, "pn": pn, "rid": rid,
                })
                if not items:
                    break
                for mid, name in items:
                    if mid not in pool:
                        pool[mid] = name
                        new_count += 1
            if not silent:
                print(f"  [{display:<4}] 新增 {new_count} 个 UID")

        # 宝藏视频（不翻页）
        items = self._fetch_page(self.PRECIOUS_URL, {})
        if items:
            new_count = 0
            for mid, name in items:
                if mid not in pool:
                    pool[mid] = name
                    new_count += 1
            if not silent:
                print(f"  [宝藏] 新增 {new_count} 个 UID")

        self.save_pool(pool)
        after = len(pool)
        newly = after - before
        if not silent:
            print(f"[发现] 池 {before} -> {after}（新增 {newly}） -> {UP_POOL_FILE}")
        return after, newly


def get_pool_path():
    return UP_POOL_FILE
