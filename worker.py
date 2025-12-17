import asyncio
import json
import logging
from sqlalchemy import insert
from redisconfig import get_redis
from SqlModels import db_config
from SqlModels.LanderModels.landerlmodels import LanderinfoTable

BATCH_SIZE = 100
QUEUE_KEY = "lander_traffic_queue"

# 【优化 1】 获取模型所有合法的列名
# 这样无论 Redis 里传什么乱七八糟的字段，我们只取数据库认识的
VALID_COLUMNS = set(c.name for c in LanderinfoTable.__table__.columns)


async def traffic_consumer_task():
    logging.info(">>> 流量消费者 Worker 已启动")

    while True:
        try:
            redis = get_redis()
            buffer = []

            async with redis.pipeline() as pipe:
                for _ in range(BATCH_SIZE):
                    pipe.lpop(QUEUE_KEY)
                results = await pipe.execute()

            for item in results:
                if item:
                    try:
                        data = json.loads(item)

                        # 【优化 2】 数据清洗
                        # 遍历数据字典，只保留 VALID_COLUMNS 里存在的 key
                        # 这样即使 Router 发了 'test_field'，这里也会自动过滤掉，不会报错
                        clean_data = {k: v for k, v in data.items() if k in VALID_COLUMNS}

                        if clean_data:
                            buffer.append(clean_data)

                    except json.JSONDecodeError:
                        logging.warning(f"丢弃脏数据: {item}")

            if buffer:
                async with db_config.async_session_local() as session:
                    try:
                        # 现在的 buffer 里的数据绝对是干净的，不会报 Unconsumed column
                        stmt = insert(LanderinfoTable).values(buffer)
                        await session.execute(stmt)
                        await session.commit()
                        logging.info(f"成功批量归档 {len(buffer)} 条访问记录")
                    except Exception as db_e:
                        logging.error(f"数据库写入失败: {str(db_e)}")
                        await session.rollback()

                        # 如果是数据库连接断开等硬错误，才需要重试
                        # 如果是数据格式错误，其实上面的清洗步骤已经规避了大部分问题
                        failed_data_strs = [json.dumps(item) for item in
                                            buffer]  # 注意：这里如果为了保险，可以dump原始item，但dump清洗后的更安全
                        if failed_data_strs:
                            async with redis.pipeline() as pipe:
                                await pipe.rpush(QUEUE_KEY, *failed_data_strs)
                                await pipe.execute()
                        await asyncio.sleep(5)
            else:
                await asyncio.sleep(1)

        except Exception as e:
            logging.error(f"Worker 发生未知异常: {str(e)}", exc_info=True)
            await asyncio.sleep(3)