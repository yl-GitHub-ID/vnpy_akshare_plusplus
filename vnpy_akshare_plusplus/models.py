from peewee import (
    Model, AutoField, CharField, DateTimeField,
    SqliteDatabase as PeeweeSqliteDatabase,
    IntegerField, FloatField
)

from vnpy.trader.utility import get_file_path
from vnpy.trader.setting import SETTINGS

filename: str = SETTINGS["database.database"] or "database.db"
path: CharField = str(get_file_path(filename))
db: PeeweeSqliteDatabase = PeeweeSqliteDatabase(path)


class DbIndexMeta(Model):
    """
    指数基础元信息总表 db_index_meta
    存储各类指数档案：代码、名称、发布机构、分类、上市时间、样本数等
    """
    id = AutoField()
    symbol = CharField()               # 纯代码: 000300
    exchange_prefix = CharField()      # csi / sh / sz / sw / global
    vt_symbol = CharField()            # 000300.csi 业务唯一标识
    index_name = CharField()            # 指数全称
    short_name = CharField()            # 指数简称
    publisher = CharField(null=True)    # 发布机构
    list_date = DateTimeField(null=True)# 指数发布上市日期
    category = CharField(null=True)     # 分类：宽基 / 行业 / 主题 / 风格 / 全球 / 商品
    sample_count = IntegerField(null=True) # 样本数量
    pe_ttm = FloatField(null=True)
    pb = FloatField(null=True)
    remark = CharField(null=True)
    source = CharField(default="akshare")
    update_time = DateTimeField()

    class Meta:
        database = db
        table_name = "db_index_meta"
        indexes = [
            (("vt_symbol",), True),   # vt_symbol唯一索引，冲突更新
            (("symbol", "exchange_prefix"), False)
        ]


def init_custom_tables():
    """插件启动，创建全部自定义表：DbIndexMeta"""
    db.create_tables([DbIndexMeta], safe=True)
