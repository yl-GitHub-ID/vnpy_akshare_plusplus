"""通用工具函数层。

从 datafeed 里抽出的**纯函数**：代码转换、资产判定、DataFrame -> BarData。
它们不依赖 `BaseDatafeed` 的实例状态（不读 `self.*`），只做输入到输出的变换，
因此独立成模块，好处有二：

1. `tests/` 里可以用假 DataFrame 直接验证转换逻辑，不必构造 `Datafeed` 实例，
   也就不必触发 `init()` 的建表与网络依赖；
2. `datafeed.py` 只留接口契约与编排，行数与职责同时下降。

注意：本模块只管"变换"，**不发请求、不 sleep、不写库**。
"""
from datetime import datetime
from typing import List, Optional

import numpy as np
import pandas as pd

from vnpy.trader.constant import Exchange
from vnpy.trader.database import DB_TZ
from vnpy.trader.object import BarData, Interval
from vnpy.trader.utility import round_to

from .constant import ETF_PREFIXES, STOCK_EXCHANGE_LIST


def safe_float(val) -> float:
    """把 akshare 返回值转成安全 float。

    akshare 的数值列常见三种脏数据：空字符串、`None`、`NaN`/`inf`（停牌或新股
    上市初期）。直接 `float()` 会抛异常，直接透传 `NaN` 会污染下游计算，
    所以统一收敛为 0.0，并做 1e-6 位四舍五入。
    """
    v = float(val) if pd.notna(val) else 0.0
    if np.isnan(v) or np.isinf(v):
        return 0.0
    return round_to(v, 0.000001)


def to_ak_symbol(symbol: str, exchange: Exchange) -> Optional[str]:
    """把 vnpy 的 (symbol, exchange) 转成 akshare 识别的代码。

    参考 tushare 的 `to_ts_symbol`。当前只支持沪深 A 股：不在白名单的交易所
    返回 `None`，由调用方决定"跳过"而不是"猜一个代码去请求"。
    """
    if exchange not in STOCK_EXCHANGE_LIST:
        return None
    return symbol


def detect_asset_type(symbol: str) -> str:
    """按代码段判定资产类型，返回 `"stock"` 或 `"etf"`。

    参考 tushare 的 `to_ts_asset`。前缀表见 `constant.ETF_PREFIXES`：
    51 开头为沪市 ETF，15 开头为深市 ETF，其余按个股处理。
    """
    if symbol.startswith(ETF_PREFIXES):
        return "etf"
    return "stock"


def df_to_bars(
    df: pd.DataFrame,
    symbol: str,
    exchange: Exchange,
    interval: Interval,
    req_start: datetime,
    req_end: datetime,
    gateway_name: str,
    output: callable
) -> List[BarData]:
    """akshare 的 DataFrame 转成 `BarData` 列表。

    四道处理，顺序不能乱：

    1. **时间解析**：分钟线取「时间」列（含时分秒），日/周线取「日期」列并补
       收盘时刻 15:00，统一绑定 `DB_TZ`（veighna 的库时区），否则与
       `vnpy_sqlite` 存下来的 bar 比较时会整体错位；
    2. **范围过滤**：按请求的 `[start, end]` 在内存里裁，因为 akshare 的分钟
       接口没有起止参数，只能拉全量后自行截断；
    3. **去重**：以 `datetime` 为键塞 dict，同一时间戳的重复行后者覆盖前者
       （akshare 偶发重复返回同一天）；
    4. **排序**：按时间升序输出，vnpy 回测与图表都假定 bar 有序。

    单行解析失败只跳过该行并回调 `output`，不中断整批——一行脏数据不该毁掉
    一次查询。
    """
    bar_dict: dict[datetime, BarData] = {}
    is_minute: bool = interval in [Interval.MINUTE, Interval.HOUR]

    for _, row in df.iterrows():
        try:
            # 解析时间
            if is_minute:
                dt_str = str(row.get("时间", ""))
                dt = datetime.strptime(dt_str, "%Y-%m-%d %H:%M:%S")
            else:
                dt_str = str(row.get("日期", ""))
                dt = datetime.strptime(dt_str, "%Y-%m-%d")
                # 日线只有日期，按 A 股收盘时刻 15:00 补齐
                dt = dt.replace(hour=15, minute=0, second=0)
            # 绑定 veighna 标准时区
            dt = dt.replace(tzinfo=DB_TZ)
            # 本地时间范围过滤
            if not (req_start <= dt <= req_end):
                continue

            bar = BarData(
                symbol=symbol,
                exchange=exchange,
                interval=interval,
                datetime=dt,
                open_price=safe_float(row.get("开盘", 0)),
                high_price=safe_float(row.get("最高", 0)),
                low_price=safe_float(row.get("最低", 0)),
                close_price=safe_float(row.get("收盘", 0)),
                volume=safe_float(row.get("成交量", 0)),
                turnover=safe_float(row.get("成交额", 0)),
                open_interest=0.0,
                gateway_name=gateway_name
            )
            bar_dict[dt] = bar
        except Exception as ex:
            output(f"解析单行数据跳过，异常:{str(ex)}")
            continue

    bar_keys = sorted(bar_dict.keys())
    return [bar_dict[k] for k in bar_keys]
