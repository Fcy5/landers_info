# main.py
from contextlib import asynccontextmanager
import asyncio
import uvicorn
import logging
from fastapi import FastAPI

from initialize import init_app, init_middleware
from redisconfig import init_redis, redis
# 引入刚才写的 worker
from worker import traffic_consumer_task


@asynccontextmanager
async def lifespan(app: FastAPI):
    # --- 启动阶段 ---
    await init_redis()

    # 创建后台任务
    # asyncio.create_task 会让它在后台独立运行，不会阻塞主线程
    consumer_task = asyncio.create_task(traffic_consumer_task())

    yield

    # --- 关闭阶段 ---
    # 1. 取消消费者任务
    consumer_task.cancel()
    try:
        await consumer_task
    except asyncio.CancelledError:
        logging.info("后台消费者任务已停止")

    # 2. 关闭 Redis
    if redis is not None:
        try:
            await redis.close()
            logging.info("Redis连接已正常关闭")
        except Exception as e:
            logging.warning(f"Redis关闭时发生异常: {str(e)}")


app = FastAPI(title="LanderInfo",
              version="1.0",
              redirect_slashes=False,
              lifespan=lifespan
              )

init_middleware(app)
init_app(app)

if __name__ == '__main__':
    uvicorn.run('main:app', host="0.0.0.0", port=8098, reload=True, proxy_headers=True, forwarded_allow_ips="*")