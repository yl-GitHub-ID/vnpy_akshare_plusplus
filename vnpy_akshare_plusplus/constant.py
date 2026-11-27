"""插件自有常量层 —— akshare 数据源的「方言词典」。

边界声明（改动前必读）
------------------------------------------------------------
1. 本文件是**本插件的业务常量与方言映射**，不是 vnpy 的枚举定义。
2. vnpy 的枚举（``Exchange``/``Interval`` 等）一律从上游导入后**只消费**，
   本文件不复制成员、不重新定义同名类。
3. 任何情况下都不修改 ``vnpy_upstream/vnpy/trader/constant.py``（触碰 C-AI-03）。

为什么必须自持一张映射表
------------------------------------------------------------
上游 ``vnpy/trader/constant.py`` 实测只有 9 个 Enum、**0 个模块级常量**，
且 ``Interval`` 的取值是自描述口径（``"1m"/"1h"/"d"/"w"/"tick"``），
而 akshare 的 ``period`` 参数要的是 ``"1"/"60"/"daily"/"weekly"``。
两套词汇表之间没有换算函数，只有一张显式映射表，因此该表只能由插件持有。
"""
from vnpy.trader.constant import Exchange
from vnpy.trader.object import Interval

# 周期映射：vnpy Interval -> akshare period 参数
# 注意：本表**不得加入 tick 周期**。akshare 没有 tick 历史行情接口
# （query_tick_history 恒返回 []）。若为求"完整"补入 tick，会得到一个永远查不到
# 数据的周期，属于静默错误而非报错，排查成本高。
INTERVAL_VT2AK: dict[Interval, str] = {
    Interval.MINUTE: "1",
    Interval.HOUR: "60",
    Interval.DAILY: "daily",
    Interval.WEEKLY: "weekly",
}

# 支持的股票交易所：akshare 相关接口只覆盖沪深 A 股
STOCK_EXCHANGE_LIST: list[Exchange] = [Exchange.SSE, Exchange.SZSE]

# ETF 代码段前缀：51 开头为沪市 ETF，15 开头为深市 ETF
ETF_PREFIXES: tuple[str, ...] = ("51", "15")

# gateway_name 常量，写入每根 BarData 的 gateway_name 字段
GATEWAY_NAME: str = "AKSHARE_PLUS"

# 单次请求前的限流间隔（秒），用于规避 akshare 上游限频/封禁
REQUEST_SLEEP_SEC: float = 0.3

# 日线/周线默认复权方式。
# DR-02（qfq 还是不复权）尚未拍板，先沿用原代码的 qfq；决议后只改这一行。
DEFAULT_ADJUST: str = "qfq"

# akshare 起止日期参数的格式（start_date / end_date）
DATE_FMT: str = "%Y%m%d"
