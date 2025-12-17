import logging
import os


logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# IS_TEST = False
class MysqlConfig(object):
    host = "52.8.149.180"
    username = "landerinfo"
    password = "pPnMchGtazRnempf"
    port = 3306
    db = "landerinfo"


class GlobalsConfig(object):
    basedir = os.path.dirname(__file__)
    MYSQL_URL = f"mysql+aiomysql://{MysqlConfig.username}:{MysqlConfig.password}@{MysqlConfig.host}:" \
                f"{MysqlConfig.port}/{MysqlConfig.db}?charset=UTF8MB4"

    PASSWORD_KEY = 'Never give up999'
    IV = '7683425105789011'

    MSYQL_CONFIG = MysqlConfig()

    # machine_id = 233




    # receivable_dir_path = os.path.join(basedir, "statics/receivable_img/")


globals_config = GlobalsConfig()
