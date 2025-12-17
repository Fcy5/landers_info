from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class AddLanderInfo(BaseModel):
    """创建LP信息的请求参数模型"""
    lp_url: str = Field(..., description="lp地址")
    referrer: str = Field(..., description="上一级链接或网址")
    platform: str = Field(..., description="平台")
    create_time: Optional[datetime] = Field(default_factory=datetime.now, description="创建时间")


class LanderInfoQuery(BaseModel):
    """基础订单查询参数"""
    lander_id: Optional[str] = Field(None, description="ID")
    page: int = Field(1, ge=1, description="页码")
    page_size: int = Field(20, ge=1, le=100, description="每页数量")