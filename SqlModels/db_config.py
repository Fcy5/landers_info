import math
from datetime import date
from decimal import Decimal
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker, registry
from sqlalchemy import Integer, Column, String, Boolean, Date, DateTime, Float, or_, desc, JSON, Text, DECIMAL, update, \
    text, insert, inspect
from sqlalchemy import select, func, delete
from sqlalchemy.dialects.mysql import MEDIUMTEXT
from starlette.responses import JSONResponse

async_session_local = None


def create_eng(config):
    async_eng = create_async_engine(config.MYSQL_URL)
    global async_session_local
    # 创建session元类
    async_session_local = sessionmaker(
        class_=AsyncSession,
        autocommit=False,
        autoflush=False,
        bind=async_eng
    )


async def db_session() -> AsyncSession:
    """session生成器 作为fastapi的Depends选项"""
    async with async_session_local() as session:
        yield session


async def db_session2() -> AsyncSession:
    async with async_session_local() as session:
        return session

from contextlib import asynccontextmanager

@asynccontextmanager
async def db_session_context():
    """
    将异步生成器转换为异步上下文管理器
    用于在定时任务中使用 db_session
    """
    gen = db_session()
    try:
        session = await gen.asend(None)
        yield session
    finally:
        try:
            await gen.asend(None)
        except StopAsyncIteration:
            pass

# mapper_registry.metadata即为MetaData单例
mapper_registry = registry()
Base = mapper_registry.generate_base()


class BaseType(object):
    BaseInteger = Integer
    BaseString = String
    BaseColumn = Column
    BaseBoolean = Boolean
    BaseDate = Date
    BaseDateTime = DateTime
    BaseFloat = Float
    BaseJson = JSON
    BaseText = Text
    BaseMEDIUMTEXT = MEDIUMTEXT
    BaseDECIMAL = DECIMAL


class PBaseModel(Base):
    __abstract__ = True
    id = BaseType.BaseColumn(BaseType.BaseInteger, primary_key=True)
    is_delete = BaseType.BaseColumn(BaseType.BaseBoolean, nullable=False, default=False)  # 逻辑删除

    @classmethod
    async def get_one_detail(cls, dbs, data_id):
        """
        以数据id为条件获取一条数据
        :param dbs:
        :param data_id:
        :return:
        """
        try:
            data = await dbs.get(cls, data_id)
        except Exception as e:
            return -1, {}, str(e)
        return 0, data, 'success'

    @classmethod
    async def get_one(cls, dbs, *args):
        """以一些特定属性来获取一条数据"""
        try:
            filter_condition = list()
            for x in args:
                if isinstance(x, str):
                    filter_condition.append(eval(x))
                else:
                    if x[2] is not None:
                        filter_condition.append(eval(f'cls.{x[0]}{x[1]}'))
            _orm = select(cls).where(*filter_condition)
            result = (await dbs.execute(_orm)).scalars().first()
        except Exception as e:
            return -1, {}, str(e)
        return 0, result, 'success'

    @classmethod
    async def get_all_detail_page(cls, dbs, page, page_size, *args):
        """获取所有数据-分页"""
        try:
            # 构建查询条件
            filter_condition = list()
            for x in args:
                if x[2] is not None:
                    filter_condition.append(eval(f'cls.{x[0]}{x[1]}'))
            # 处理分页
            count = await cls.get_data_count(dbs, *filter_condition)
            remainder = count % page_size
            if remainder == 0:
                total_page = int(count // page_size)
            else:
                total_page = int(count // page_size) + 1

            # 查询数据
            # scalars主要作用是把数据映射到orm类上去，不然得到的就是一行一行的查询结果
            _orm = select(cls).where(*filter_condition).order_by().limit(page_size).offset((page - 1) * page_size)
            result = (await dbs.execute(_orm)).scalars().all()
        except Exception as e:
            return [], 0, 0, -1, str(e)
        return result, count, total_page, 0, 'success'

    @classmethod
    async def get_all_detail_page_desc(cls, dbs, page, page_size, *args):
        """倒序获取所有数据-分页"""
        try:
            # 构建查询条件
            filter_condition = list()
            for x in args:
                if x[2] is not None:
                    filter_condition.append(eval(f'cls.{x[0]}{x[1]}'))
            # 处理分页
            count = await cls.get_data_count(dbs, *filter_condition)
            remainder = count % page_size
            if remainder == 0:
                total_page = int(count // page_size)
            else:
                total_page = int(count // page_size) + 1

            # 查询数据
            # scalars主要作用是把数据映射到orm类上去，不然得到的就是一行一行的查询结果
            _orm = select(cls).where(*filter_condition).order_by(desc('id')).limit(page_size).offset(
                (page - 1) * page_size)
            result = (await dbs.execute(_orm)).scalars().all()
        except Exception as e:
            return [], 0, 0, -1, str(e)
        return result, count, total_page, 0, 'success'

    @classmethod
    async def get_all(cls, dbs, *args):
        """获取有此关键词的所有数据"""
        try:
            # 构建查询条件
            filter_condition = list()
            for x in args:
                if x[2] is not None:
                    filter_condition.append(eval(f'cls.{x[0]}{x[1]}'))

            # 查询数据
            _orm = select(cls).where(*filter_condition)
            result = (await dbs.execute(_orm)).scalars().all()
        except Exception as e:
            return -1, [], str(e)
        return 0, result, 'success'

    @classmethod
    async def get_data_count(cls, dbs, *args):
        """获取数据量"""
        try:
            count_orm = select([func.count()]).select_from(select(cls).where(*args))
            total = (await dbs.execute(count_orm)).scalar()
        except Exception as e:
            return JSONResponse(status_code=400, content={"detail": str(e)})
        return total

    @classmethod
    async def delete_data_logic(cls, dbs, ids, auto_commit=True):
        """逻辑删除"""
        try:
            _orm = select(cls).where(cls.id.in_(ids))
            result = (await dbs.execute(_orm)).scalars().all()

            if result:
                for r in result:
                    r.is_delete = 1

                await dbs.flush()
                if auto_commit:
                    await dbs.commit()
        except Exception as e:
            return JSONResponse(status_code=400, content={"detail": str(e)})
        return result

    @classmethod
    async def delete_data(cls, dbs, ids, auto_commit=True):
        """真实删除"""
        try:
            _orm = delete(cls).where(cls.id.in_(ids))
            (await dbs.execute(_orm))

            await dbs.flush()
            if auto_commit:
                await dbs.commit()
        except Exception as e:
            return -1, [], str(e)
        return 0, ids, 'success'

    @classmethod
    async def filter_delete_data(cls, dbs, *args, auto_commit=True):
        """通过条件真实删除"""
        try:
            filter_condition = list()
            for x in args:
                if x[2] is not None:
                    filter_condition.append(eval(f'cls.{x[0]}{x[1]}'))
            _orm = delete(cls).where(*filter_condition)
            await dbs.execute(_orm)

            await dbs.flush()
            if auto_commit:
                await dbs.commit()
        except Exception as e:
            return -1, str(e)
        return 0, 'success'

    @classmethod
    async def add_data(cls, dbs, info, auto_commit=True):
        """添加单条数据"""
        try:
            if not isinstance(info, dict):
                info = info.dict()
            data = cls(**info)
            dbs.add(data)
            await dbs.flush()
            data_id = data.id
            if auto_commit:
                await dbs.commit()
        except Exception as e:
            return -1, 0, str(e)
        return 0, data_id, 'success'

    @classmethod
    async def add_data_many(cls, dbs, info_list, auto_commit=True):
        """添加多条数据"""
        try:
            uid_list = []
            for info in info_list:
                uid = await cls.add_data(dbs, info, auto_commit=False)
                uid_list.append(uid)
            if auto_commit:
                await dbs.commit()
        except Exception as e:
            return -1, [], str(e)
        return 0, uid_list, 'success'

    @classmethod
    async def update_date_filter(cls, dbs, info, *args, auto_commit=True):
        try:
            filter_condition = list()
            for x in args:
                if x[2] is not None:
                    filter_condition.append(eval(f'cls.{x[0]}{x[1]}'))
            _orm = select(cls).where(*filter_condition)
            result = (await dbs.execute(_orm)).scalars().first()
            if result:
                for k, v in info.items():
                    exec(f'result.{k}=v')
                await dbs.flush()
                if auto_commit:
                    await dbs.commit()
                msg = 'success'
            else:
                raise Exception('数据不存在')
        except Exception as e:
            return -1, 0, str(e)
        return 0, info, msg

    @classmethod
    async def filter_add_data_many(cls, dbs, id1, id1_value, id2, ids, auto_commit=True):
        """
        添加关联信息
        id1 一对多 id2
        :param dbs:
        :param id1: 主关联id
        :param id1_value: 主关联id得value
        :param id2: 副关联id
        :param ids: 副关联id得value
        :param auto_commit:
        :return:
        """
        try:
            # 先查询出有没有相关数据
            add_list = [{f"{id1}": id1_value, f"{id2}": x} for x in ids]
            add_menu_id_list = []
            exist_list = []

            # 组建查询条件
            filter_condition = [eval(f"cls.{id1} == {id1_value}"), eval(f"cls.{id2}.in_({ids})"), cls.is_delete == 0]
            _orm = select(cls).where(*filter_condition)

            # 把所有查询出来得数据id做为一个list
            exist_data = (await dbs.execute(_orm)).scalars().all()
            exist_data_id = [eval(f"o.{id2}") for o in exist_data]

            # 判断id2是否在已存在得id-list里
            # 只会插入不存在的数据
            for info in add_list:
                if info.get(id2) not in exist_data_id:
                    await cls.add_data(dbs, info, auto_commit=False)
                    add_menu_id_list.append(info.get(id2))
                else:
                    exist_list.append(info.get(id2))
            if auto_commit:
                await dbs.commit()
        except Exception as e:
            return JSONResponse(status_code=400, content={"detail": str(e)})
        return add_menu_id_list, exist_data_id

    @classmethod
    async def batch_update_data(cls, dbs, update_info, *args, auto_commit=True):
        """
        根据条件批量更新数据
        :param dbs: 数据库会话
        :param update_info: 需要更新的数据，字典类型
        :param args: 过滤条件，格式为 (字段名, 操作符, 值)，例如 ('id', '==', 1)
        :param auto_commit: 是否自动提交
        :return: 更新成功的数量和错误信息
        """
        try:
            # 构建查询条件
            filter_condition = []
            for x in args:
                if x[2] is not None:
                    filter_condition.append(eval(f'cls.{x[0]}{x[1]}'))

            # 查询符合条件的数据
            _orm = select(cls).where(*filter_condition)
            result = (await dbs.execute(_orm)).scalars().all()

            updated_ids = []

            # 执行批量更新
            for item in result:
                for k, v in update_info.items():
                    setattr(item, k, v)
                updated_ids.append(item.id)

            await dbs.flush()
            if auto_commit:
                await dbs.commit()

            return 0, updated_ids, "Batch update successful"
        except Exception as e:
            return -1, [], str(e)

    @classmethod
    async def upsert_data(cls, dbs, match_fields: list, data: dict):
        """UPSERT操作"""
        try:
            # 1. 构建匹配条件
            match_conditions = []
            for field in match_fields:
                if field in data:
                    match_conditions.append(getattr(cls, field) == data[field])

            # 2. 直接查询记录是否存在
            query = select(cls).where(*match_conditions)
            result = await dbs.execute(query)
            existing_record = result.scalars().first()

            if existing_record:
                # 3. 记录存在，执行更新
                for key, value in data.items():
                    setattr(existing_record, key, value)
                await dbs.flush()
                return 0, existing_record.id, "更新成功"
            else:
                # 4. 记录不存在，执行插入
                try:
                    new_record = cls(**data)
                    dbs.add(new_record)
                    await dbs.flush()
                    return 0, new_record.id, "添加成功"
                except IntegrityError as ie:
                    # 5. 插入失败（可能是并发插入），再次查询
                    result = await dbs.execute(query)
                    existing_record = result.scalars().first()

                    if existing_record:
                        # 6. 记录已被其他线程插入，执行更新
                        for key, value in data.items():
                            setattr(existing_record, key, value)
                        await dbs.flush()
                        return 0, existing_record.id, "更新成功（并发后）"
                    else:
                        # 7. 仍然不存在，返回错误
                        return -1, 0, f"插入失败: {str(ie)}"

        except Exception as e:
            return -1, 0, f"UPSERT失败: {str(e)}"

    @classmethod
    async def safe_simple_update(
            cls,
            dbs: AsyncSession,
            update_data: dict,
            record_id: int
    ):
        """使用原生SQL的更新方法，完全避免ORM问题"""
        try:
            # 1. 构建SET子句
            set_clauses = []
            params = {"id": record_id}

            for key, value in update_data.items():
                # 处理日期类型
                if isinstance(value, date):
                    value = value.isoformat()
                # 处理Decimal类型
                elif isinstance(value, Decimal):
                    value = float(value)

                set_clauses.append(f"{key} = :{key}")
                params[key] = value

            set_clause = ", ".join(set_clauses)

            # 2. 构建完整SQL语句
            table_name = cls.__tablename__
            sql = f"""
                UPDATE {table_name}
                SET {set_clause}
                WHERE id = :id
            """

            # 3. 执行原生SQL
            stmt = text(sql)
            result = await dbs.execute(stmt, params)

            # 4. 提交事务（使用原生方式）
            await dbs.commit()

            return 0, result.rowcount, "更新成功"

        except Exception as e:
            # 回滚事务
            if dbs.in_transaction():
                await dbs.rollback()
            return -1, 0, f"更新失败: {str(e)}"

    @classmethod
    async def get_all_page(cls, dbs: AsyncSession, page: int, page_size: int, *args):
        """获取所有数据-分页 (修复 count 类型报错)"""
        try:
            # 1. 构建查询条件 (保持你原有的 eval 逻辑)
            filter_condition = list()
            for x in args:
                # 加上容错判断，防止 args 格式不对报错
                if x and len(x) > 2 and x[2] is not None:
                    filter_condition.append(eval(f'cls.{x[0]}{x[1]}'))

            # ================== 核心修复开始 ==================
            # 问题所在：原来的 cls.get_data_count 返回的是 JSONResponse 对象，无法进行数学计算
            # 修复方案：直接在这里使用 select(func.count()) 获取纯数字

            count_stmt = select(func.count()).select_from(cls).where(*filter_condition)
            # execute 返回的是 Result 对象，scalar() 取出第一行第一列的值（即数量），如果没有则为 0
            count = (await dbs.execute(count_stmt)).scalar() or 0
            # ================== 核心修复结束 ==================

            # 2. 处理分页计算
            # 确保 page_size 不为 0
            if page_size <= 0: page_size = 10

            # 使用 math.ceil 计算总页数，比取余判断逻辑更简洁且不易出错
            # 如果你不想引入 math 库，用你原来的 if remainder 逻辑也可以，只要 count 是 int 就不会报错了
            total_page = math.ceil(count / page_size)

            # 3. 查询数据
            # 动态获取主键进行排序，防止分页乱序或报错
            primary_keys = [key.name for key in inspect(cls).primary_key]
            if primary_keys:
                order_column = getattr(cls, primary_keys[0])
                stmt = select(cls).where(*filter_condition).order_by(desc(order_column))
            else:
                stmt = select(cls).where(*filter_condition)

            # 加上 limit 和 offset
            stmt = stmt.limit(page_size).offset((page - 1) * page_size)
            result = (await dbs.execute(stmt)).scalars().all()

        except Exception as e:
            # 打印错误到控制台，方便排查
            print(f"Detail Page Error: {e}")
            return [], 0, 0, -1, str(e)

        return result, count, total_page, 0, 'success'