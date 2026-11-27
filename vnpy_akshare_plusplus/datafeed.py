from datetime import datetime
from typing import List, Optional, Dict
import time
import akshare as ak
import pandas as pd
from vnpy.trader.setting import SETTINGS
from vnpy.trader.datafeed import BaseDatafeed
from vnpy.trader.object import HistoryRequest, BarData, Interval
from vnpy.trader.database import DB_TZ

from .constant import (
    DATE_FMT,
    DEFAULT_ADJUST,
    GATEWAY_NAME,
    INTERVAL_VT2AK,
    REQUEST_SLEEP_SEC,
)
from .utils import detect_asset_type, df_to_bars, to_ak_symbol


class Datafeed(BaseDatafeed):
    """AKShare 数据服务。

    契约面就是 ``BaseDatafeed`` 的三个方法：``init`` / ``query_bar_history`` /
    ``query_tick_history``——vnpy 的加载器只认这三个，其余方法都是本插件自己的
    扩展。指数档案按 ADR-07 移出本期，只保留 ``fetch_index_meta()`` 桩。
    """

    def __init__(self):
        super().__init__()
        self.name: str = "akshare_plus"
        self.gateway_name: str = GATEWAY_NAME
        # 从SETTINGS读取（预留配置，后续可在json配置添加akshare相关）
        self.username: str = SETTINGS.get("datafeed.username", "")
        self.password: str = SETTINGS.get("datafeed.password", "")
        self.inited: bool = False

    def init(self, output: callable = print) -> bool:
        """初始化，懒加载。

        本期不建任何自定义表、不连数据库——`BaseDatafeed` 的 `init` 只负责
        让数据源可用。指数档案已按 ADR-07 移出本期，故此处不再实例化采集器。
        """
        if self.inited:
            return True
        try:
            self.inited = True
            output("AKShare数据服务初始化成功")
            return True
        except Exception as e:
            output(f"AKShare数据服务初始化失败: {str(e)}")
            return False

    def fetch_index_meta(self, sources: tuple = ("csi", "sw", "global"), output: callable = print) -> List[Dict]:
        """指数档案查询的**接口桩**，本期恒返回空列表。

        DR-01 / ADR-07 已定：指数能力移出本期，签名保留是为了让未来实现
        （或独立的指数插件）有一个稳定契约可对接，调用方不必猜 vnpy 有没有
        这个能力。``sources`` 当前被忽略，仅用于固定未来实现的入参形状。
        """
        output("本期未实现指数档案（见 ADR-07：指数能力移出本期）")
        return []

    def query_bar_history(self, req: HistoryRequest, output: callable = print) -> Optional[List[BarData]]:
        """查询历史K线，对齐BaseDatafeed接口"""
        if not self.inited:
            ok = self.init(output)
            if not ok:
                output("数据服务初始化失败，无法查询K线")
                return None
        symbol = req.symbol
        exchange = req.exchange
        interval = req.interval
        start = req.start
        end = req.end
        # 参数校验
        if start is None:
            output("错误：HistoryRequest start不能为空")
            return []
        if end is None:
            end = datetime.now(tz=DB_TZ)
        # 工具函数转换代码
        ak_symbol = to_ak_symbol(symbol, exchange)
        if not ak_symbol:
            output(f"不支持该标的: {symbol},{exchange}")
            return []
        asset_type = detect_asset_type(symbol)
        ak_interval = INTERVAL_VT2AK.get(interval)
        if not ak_interval:
            output(f"不支持周期 {interval}")
            return []
        start_str = start.strftime(DATE_FMT)
        end_str = end.strftime(DATE_FMT)
        max_retries = 3
        retry_interval = 2
        for retry in range(max_retries):
            try:
                time.sleep(REQUEST_SLEEP_SEC)
                df: pd.DataFrame
                if interval in [Interval.MINUTE, Interval.HOUR]:
                    # 分钟接口akshare无起止参数，拉全量后内存过滤
                    if asset_type == "etf":
                        df = ak.fund_etf_hist_min_em(
                            symbol=ak_symbol,
                            period=ak_interval,
                            adjust=""
                        )
                    else:
                        df = ak.stock_zh_a_hist_min_em(
                            symbol=ak_symbol,
                            period=ak_interval,
                            adjust=""
                        )
                else:
                    # 日线周线，使用接口时间参数
                    if asset_type == "etf":
                        df = ak.fund_etf_hist_em(
                            symbol=ak_symbol,
                            period=ak_interval,
                            start_date=start_str,
                            end_date=end_str,
                            adjust=DEFAULT_ADJUST
                        )
                    else:
                        df = ak.stock_zh_a_hist(
                            symbol=ak_symbol,
                            period=ak_interval,
                            start_date=start_str,
                            end_date=end_str,
                            adjust=DEFAULT_ADJUST
                        )
                if df.empty:
                    output(f"查询 {symbol} {interval} 返回空数据")
                    return []
                bars = df_to_bars(
                    df=df,
                    symbol=symbol,
                    exchange=exchange,
                    interval=interval,
                    req_start=start,
                    req_end=end,
                    gateway_name=self.gateway_name,
                    output=output
                )
                output(f"查询 {symbol} {interval} 成功，返回 {len(bars)} 条bar")
                return bars
            except OSError as ex:
                output(f"网络IO异常 {ex}")
                if retry < max_retries - 1:
                    time.sleep(retry_interval)
                else:
                    output("达到最大重试次数，查询失败")
            except Exception as e:
                output(f"查询失败(尝试 {retry+1}/{max_retries}) : {str(e)}")
                if retry < max_retries - 1:
                    time.sleep(retry_interval)
                else:
                    output("达到最大重试次数，查询失败")
        return []

    def query_tick_history(self, req: HistoryRequest, output: callable = print) -> List:
        """历史tick，akshare不支持"""
        output("AKShare不支持历史Tick数据查询")
        return []
