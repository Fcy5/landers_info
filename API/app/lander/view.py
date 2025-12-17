import json
import logging
import hashlib

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession
from API.app.lander.DataValidation import AddLanderInfo, LanderInfoQuery
from API.resp import format_resp
from SqlModels.LanderModels.landerlmodels import LanderinfoTable
from SqlModels.db_config import db_session
from redisconfig import get_redis

# 创建路由器
lander_router = APIRouter(
    prefix="/lander",
    tags=["Lander"]
)

# 定义队列 Key，必须和 worker.py 里的一致
# 定义常量
QUEUE_KEY = "lander_traffic_queue"
RATE_LIMIT_PREFIX = "traffic_limit:"  # 频率限制 Key 前缀
BLACKLIST_KEY = "traffic_blacklist"  # 黑名单 Set Key
DEDUP_PREFIX = "traffic_dedup:"  # 去重 Key 前缀


@lander_router.post('/', summary="添加信息")
async def create_order(
        order: AddLanderInfo,
        request: Request
):
    try:
        redis_conn = get_redis()

        # ==========================================
        # 1. 获取真实 IP (注意反向代理情况)
        # ==========================================
        # 如果前面有 Nginx/Cloudflare，client.host 可能是内网 IP
        # 建议优先取 X-Forwarded-For
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            client_ip = forwarded.split(",")[0].strip()
        else:
            client_ip = request.client.host

        # ==========================================
        # 2. 【第一道防线】黑名单检测
        # ==========================================
        # 检查 IP 是否在黑名单 Set 中
        is_blocked = await redis_conn.sismember(BLACKLIST_KEY, client_ip)
        if is_blocked:
            # 这里的 return 比较有讲究：
            # 1. 返回 403 告诉对方被封了
            # 2. 或者返回 "success" 假装成功（欺骗刷子脚本），实际上什么都没干
            return format_resp(-1, {}, "当前IP访问受限")

            # ==========================================
        # 3. 【第二道防线】IP 频率限制 (比如 1分钟 10次)
        # ==========================================
        limit_key = f"{RATE_LIMIT_PREFIX}{client_ip}"
        # 增加计数
        current_count = await redis_conn.incr(limit_key)

        if current_count == 1:
            # 第一次访问，设置过期时间 60 秒
            await redis_conn.expire(limit_key, 60)

        if current_count > 10:  # 👈 阈值：1分钟超过10次就算攻击
            logging.warning(f"IP频率过高拦截: {client_ip}")
            return format_resp(-1, {}, "操作过于频繁，请稍后再试")

        # ==========================================
        # 4. 数据预处理
        # ==========================================
        order_dict = order.model_dump()
        if order_dict.get('create_time'):
            order_dict['create_time'] = order_dict['create_time'].strftime("%Y-%m-%d %H:%M:%S")

        # 补充 IP 信息进去，方便后续分析谁是坏人
        order_dict['ip_address'] = client_ip
        order_dict['user_agent'] = request.headers.get('User-Agent', '')

        data_str = json.dumps(order_dict)

        # ==========================================
        # 5. 【第三道防线】内容去重 (防止连点/重放)
        # ==========================================
        # 计算内容的哈希值 (MD5)
        content_hash = hashlib.md5(data_str.encode('utf-8')).hexdigest()
        dedup_key = f"{DEDUP_PREFIX}{content_hash}"

        # setnx: 如果 key 不存在则设置成功返回 1，存在返回 0
        # 设置 5 秒过期，意味着 5 秒内一样的数据只收一次
        is_new = await redis_conn.set(dedup_key, 1, ex=5, nx=True)

        if not is_new:
            # 如果是重复提交，直接返回成功，但不入队列
            return format_resp(0, {"status": "deduplicated"}, "success")

        # ==========================================
        # 6. 推入队列
        # ==========================================
        await redis_conn.rpush(QUEUE_KEY, data_str)

        return format_resp(0, {"status": "queued"}, "success")

    except Exception as e:
        logging.error(f"接收数据失败: {str(e)}")
        return format_resp(-1, {}, "系统繁忙")

# @lander_router.post('/', summary="添加支付订单")
# async def create_order(
#         order: AddLanderInfo,
#         dbs: AsyncSession = Depends(db_session)
# ):
#     """
#     添加lp信息
#     """
#     order_dict = order.model_dump()
#     code, data_id, msg = await LanderinfoTable.add_data(dbs, order_dict)
#     return format_resp(code, {"id": data_id}, msg)


@lander_router.get('/', summary="信息查询")
async def get_orders_enhanced(
        info: LanderInfoQuery = Depends(),
        dbs: AsyncSession = Depends(db_session)
):
    """
    查询接口
    """
    filter_condition = []
    if info.lander_id:
        filter_condition.append(('id', f'== {info.lander_id}', info.lander_id))
    result, count, total_page, code, msg = await LanderinfoTable.get_all_page(dbs, info.page, info.page_size,
                                                                                     *filter_condition)

    return format_resp(code,
                       {"total": count,
                        "page": info.page,
                        "page_size": info.page_size,
                        "total_page": total_page,
                        "body": result},
                       msg)
