import datetime

from SqlModels import create_table
from SqlModels.db_config import BaseType, PBaseModel



# 账户表
class LanderinfoTable(PBaseModel):
    __tablename__ = "lander_info_table"
    lp_url = BaseType.BaseColumn(BaseType.BaseString(300))
    referrer = BaseType.BaseColumn(BaseType.BaseString(300))
    platform = BaseType.BaseColumn(BaseType.BaseString(188))
    create_time = BaseType.BaseColumn(BaseType.BaseDateTime,default=datetime.datetime.now)

    ip_address = BaseType.BaseColumn(BaseType.BaseString(50), nullable=True)
    user_agent = BaseType.BaseColumn(BaseType.BaseString(500), nullable=True)




if __name__ == '__main__':
    create_table()