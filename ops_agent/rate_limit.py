"""Redis 连接与限流。

计数放在 Redis 而不是内存：进程重启不会清零，多 worker 也能共享同一份计数。
"""

import os
import time

import redis

_client: redis.Redis | None = None


def get_redis() -> redis.Redis:
    """全局单例。连接池由 redis-py 内部管理，不用自己建。"""
    global _client
    if _client is None:
        _client = redis.Redis(
            host=os.getenv("REDIS_HOST", "127.0.0.1"),
            port=int(os.getenv("REDIS_PORT", "6379")),
            db=int(os.getenv("REDIS_DB", "0")),
            decode_responses=True,
            socket_connect_timeout=2,  # 连不上就快速失败，不要卡住请求
            socket_timeout=2,
        )
    return _client


def check_rate_limit(key: str, limit: int = 20, window: int = 60) -> tuple[bool, int]:
    """滑动窗口限流。

    返回 (是否允许, 剩余次数)。

    做法：用 INCR 计数，第一次请求时设过期时间。
    这是固定窗口，简单但有边界问题（比如 59 秒和第 61 秒各打满一次）。
    生产环境可以换 ZSET 做真正的滑动窗口。
    """
    r = get_redis()
    full_key = f"ratelimit:{key}"

    try:
        pipe = r.pipeline()
        pipe.incr(full_key)
        pipe.expire(full_key, window, nx=True)  # nx=True：只在没有过期时间时设置
        count, _ = pipe.execute()
    except redis.RedisError:
        # Redis 挂了不能让服务不可用，降级为放行
        return True, limit

    remaining = max(0, limit - int(count))
    return int(count) <= limit, remaining
