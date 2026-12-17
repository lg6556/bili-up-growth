# -*- coding: utf-8 -*-
"""B站UP主数据采集模块 —— 面向公开API，带风控保护与重试"""

import time
import random
import json
import requests

from config import (
    USER_AGENT, COOKIES, REQUEST_TIMEOUT, REQUEST_INTERVAL,
    MAX_RETRIES, RETRY_BACKOFF, RATE_LIMIT_COOLDOWN,
    API_CARD, API_SPACE_STAT, API_SPACE_INFO,
)


class BilibiliFetcher:
    """B站公开API采集器"""

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": USER_AGENT,
            "Referer": "https://www.bilibili.com/",
            "Accept": "application/json, text/plain, */*",
        })
        if COOKIES:
            self.session.headers["Cookie"] = COOKIES

        self._rate_limited_until = 0  # 风控冷却截止时间

    # ------------------------------------------------------------------
    # 底层请求（带重试 + 风控状态机）
    # ------------------------------------------------------------------
    def _get(self, url, params=None):
        """带重试与风控保护的 GET"""
        # 风控冷却
        if time.time() < self._rate_limited_until:
            wait = self._rate_limited_until - time.time()
            print(f"[风控] 冷却中，等待 {wait:.0f}s ...")
            time.sleep(wait)

        last_err = None
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                # 随机延迟 + 基础间隔
                time.sleep(REQUEST_INTERVAL + random.uniform(0, 0.8))
                resp = self.session.get(url, params=params, timeout=REQUEST_TIMEOUT)

                # HTTP 状态检查
                if resp.status_code in (412, 429, 403):
                    print(f"[风控] HTTP {resp.status_code}，进入冷却 {RATE_LIMIT_COOLDOWN}s")
                    self._rate_limited_until = time.time() + RATE_LIMIT_COOLDOWN
                    time.sleep(RATE_LIMIT_COOLDOWN)
                    continue

                if resp.status_code != 200:
                    last_err = f"HTTP {resp.status_code}"
                    time.sleep(RETRY_BACKOFF * attempt)
                    continue

                data = resp.json()

                # B站业务码检查
                code = data.get("code", 0)
                if code == -352:
                    print("[风控] -352 风控码，进入冷却")
                    self._rate_limited_until = time.time() + RATE_LIMIT_COOLDOWN
                    time.sleep(RATE_LIMIT_COOLDOWN)
                    continue
                if code != 0:
                    last_err = f"code={code} msg={data.get('message','')}"
                    time.sleep(RETRY_BACKOFF * attempt)
                    continue

                return data.get("data")

            except requests.exceptions.Timeout:
                last_err = "timeout"
                time.sleep(RETRY_BACKOFF * attempt)
            except requests.exceptions.ConnectionError:
                last_err = "connection error"
                time.sleep(RETRY_BACKOFF * attempt)
            except (json.JSONDecodeError, ValueError) as e:
                last_err = f"bad json: {e}"
                time.sleep(RETRY_BACKOFF * attempt)

        print(f"[失败] 请求 {url} 重试 {MAX_RETRIES} 次后仍失败: {last_err}")
        return None

    # ------------------------------------------------------------------
    # 高层采集接口
    # ------------------------------------------------------------------
    def fetch_up_master(self, mid):
        """
        拉取一个UP主的最新档案 + 统计数据。
        仅依赖公开的 card 接口（space/upstat 多数时候返回空）。
        返回 dict（失败返回 None），字段包含：
            mid, name, sex, face, sign, level,
            fans, following, archive_count, article_count, like_total,
            fetched_at
        """
        mid = str(mid).strip()
        if not mid:
            return None

        print(f"[采集] UP主 mid={mid} ...")
        merged = {"mid": mid, "fetched_at": int(time.time())}

        # card 接口返回结构：
        # data = {
        #   'card': {...},                 # 基本档案
        #   'following': int,             # 关注数
        #   'archive_count': int,          # 视频数
        #   'article_count': int,          # 专栏数
        #   'follower': int,               # 粉丝数（顶层！）
        #   'like_num': int                # 总点赞数（顶层！）
        # }
        card_data = self._get(API_CARD, params={"mid": mid})
        if card_data:
            card = card_data.get("card", {})

            # 基本档案
            merged.update({
                "name": card.get("name", ""),
                "sex": card.get("sex", "未知"),
                "face": card.get("face", ""),
                "sign": (card.get("sign") or "")[:200],
                "level": card.get("level_info", {}).get("current_level", 0),
            })

            # 统计数据（优先取顶层，fallback 到 card 内部）
            # 注意：B站 card.following 有时候是 bool（登录关注状态），需要强转
            def _to_int(v, default=0):
                if isinstance(v, bool):
                    return default
                try:
                    return int(v)
                except (TypeError, ValueError):
                    return default

            merged["fans"] = _to_int(card_data.get("follower", card.get("fans", 0)))
            merged["following"] = _to_int(card_data.get("following"))
            # following 可能是布尔，fallback 到 card.friend / attention
            if merged["following"] == 0:
                merged["following"] = _to_int(card.get("friend", card.get("attention", 0)))
            merged["archive_count"] = _to_int(card_data.get("archive_count", card.get("article", 0)))
            merged["article_count"] = _to_int(card_data.get("article_count", 0))
            merged["like_total"] = _to_int(card_data.get("like_num", 0))

        # 兜底：基本校验
        if not merged.get("name") and not merged.get("fans"):
            print(f"[失败] mid={mid} 未获取到有效数据（可能UID无效或被风控）")
            return None

        # 补全缺失字段默认值
        defaults = {
            "fans": 0, "following": 0,
            "archive_count": 0, "article_count": 0,
            "view_total": 0, "like_total": 0,
            "danmaku_total": 0, "reply_total": 0,
            "coin_total": 0, "favorite_total": 0, "share_total": 0,
        }
        for k, v in defaults.items():
            merged.setdefault(k, v)

        print(f"[成功] mid={merged['mid']} 昵称={merged.get('name','?')} "
              f"粉丝={merged.get('fans',0):,} 点赞={merged.get('like_total',0):,} "
              f"视频={merged.get('archive_count',0)}")
        return merged

    def fetch_batch(self, mid_list):
        """并行（串行带间隔）采集多个UP主"""
        results = {}
        for mid in mid_list:
            data = self.fetch_up_master(mid)
            if data:
                results[mid] = data
        return results
