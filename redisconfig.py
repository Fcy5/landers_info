# redisconfig.py
import logging
from redis.asyncio import Redis as AsyncRedis
from redis.asyncio import from_url as async_from_url
from fastapi_cache import FastAPICache
from fastapi_cache.backends.redis import RedisBackend

redis: AsyncRedis = None  # 全局实例


async def init_redis():
    global redis
    if redis is not None:
        return
    try:
        # 注意：from_url 通常不需要 await，除非你用的库版本非常特殊
        # 这里去掉了 await，如果报错请加回，但标准用法是不加的
        redis = async_from_url(
            "redis://:qinglan888*@52.8.149.180:6379/5",
            encoding="utf-8",
            decode_responses=True
        )

        # 测试连接是否通畅
        await redis.ping()

        # 初始化 FastAPICache
        FastAPICache.init(RedisBackend(redis), prefix="landerinfo")
        logging.info("Redis连接成功（全局实例初始化完成）")
    except Exception as e:
        logging.error(f"Redis初始化失败: {str(e)}", exc_info=True)
        raise


def get_redis() -> AsyncRedis:
    if redis is None:
        raise RuntimeError("Redis尚未初始化！请检查init_redis()是否被调用")
    return redis