# -*- coding: utf-8 -*-
"""B站UP主成长数据分析平台 - 配置"""

import os

# ============ 路径配置 ============
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
REPORT_DIR = os.path.join(BASE_DIR, "reports")

# 确保目录存在
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(REPORT_DIR, exist_ok=True)

# 数据文件路径
UP_LIST_FILE = os.path.join(DATA_DIR, "up_list.txt")          # UP主UID清单（用户维护）
UP_PROFILES_FILE = os.path.join(DATA_DIR, "up_profiles.json")  # UP主档案（自动维护）
METRICS_CSV_FILE = os.path.join(DATA_DIR, "metrics_history.csv")  # 历史指标
STATE_FILE = os.path.join(DATA_DIR, "state.json")              # 采集状态

# ============ B站API配置 ============
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/125.0.0.0 Safari/537.36"
)

# 公开API（无需鉴权）
API_SPACE_INFO = "https://api.bilibili.com/x/space/wbi/acc/info"    # 空间信息
API_SPACE_STAT = "https://api.bilibili.com/x/space/upstat"          # 统计数据
API_CARD = "https://api.bilibili.com/x/web-interface/card"          # 名片（粉丝数）

# 参考Cookie（可选，用于降低风控；留空也可）
COOKIES = ""

# ============ 采集参数 ============
REQUEST_TIMEOUT = 15          # 请求超时（秒）
REQUEST_INTERVAL = 2           # 两次请求的间隔（秒），防风控
MAX_RETRIES = 3                # 单次请求最大重试次数
RETRY_BACKOFF = 5              # 重试退避基数（秒）
RATE_LIMIT_COOLDOWN = 60       # 触发风控后的冷却时间（秒）

# ============ 定时采集 ============
DAILY_COLLECT_TIME = "08:00"   # 每日采集时间

# ============ 默认UP主清单 ============
# 若 up_list.txt 不存在或为空，首次运行会自动创建这个清单
DEFAULT_UP_LIST = [
    "3493085134088095",  # 示例UP主：影视飓风TimStudios
    "20103472",          # 示例UP主：老番茄
]
