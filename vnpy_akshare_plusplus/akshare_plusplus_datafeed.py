from datetime import datetime
from typing import List, Optional, Dict
import time
import akshare as ak
import numpy as np
import pandas as pd
from peewee import IntegrityError
from vnpy.trader.setting import SETTINGS
from vnpy.trader.datafeed import BaseDatafeed
from vnpy.trader.object import HistoryRequest, BarData, Interval
from vnpy.trader.constant import Exchange
from vnpy.trader.utility import round_to
from vnpy.trader.database import DB_TZ

# ===================== 模块顶层常量 =====================
# 周期映射 VT -> akshare
INTERVAL_VT2AK: dict[Interval, str] = {
    Interval.MINUTE: "1",
    Interval.HOUR: "60",
    Interval.DAILY: "daily",
    Interval.WEEKLY: "weekly"
}
# 股票交易所支持列表
STOCK_EXCHANGE_LIST: list[Exchange] = [Exchange.SSE, Exchange.SZSE]
# VT交易所 -> akshare市场标识
EXCHANGE_VT2AK: dict[Exchange, str] = {
    Exchange.SSE: "sh",
    Exchange.SZSE: "sz"
}

# gateway_name常量
GATEWAY_NAME: str = "AKSHARE_PLUS"
# 请求限流间隔，防止IP封禁
REQUEST_SLEEP_SEC: float = 0.3

# =======================================================================
def to_ak_symbol(symbol: str, exchange: Exchange) -> Optional[str]:
    """
    将vnpy (symbol,exchange)转换akshare识别代码
    参考tushare的to_ts_symbol工具函数
    """
    if exchange not in STOCK_EXCHANGE_LIST:
        return None
    return symbol


def detect_asset_type(symbol: str) -> str:
    """
    判断资产类型 stock / etf
    参考tushare to_ts_asset
    """
    # ETF:51开头沪市ETF，15开头深市ETF
    if symbol.startswith(("51", "15")):
        return "etf"
    return "stock"


class IndexMetaCollector:
    """指数元信息采集器，同步db_index_meta元信息总表，集成进Datafeed"""

    REQUEST_SLEEP = 0.3

    def __init__(self, output_cb):
        from .models import DbIndexMeta
        self.DbIndexMeta = DbIndexMeta
        self.output = output_cb

    def sync_all_index_meta(self):
        """全量同步所有指数元信息，建议每周执行一次，不要频繁调用"""
        self.output("开始同步指数元信息总表...")
        self._sync_csi_index()
        time.sleep(self.REQUEST_SLEEP)
        self._sync_shenwan_index()
        time.sleep(self.REQUEST_SLEEP)
        self._sync_global_index()
        self.output("指数元信息同步完成")

    def _sync_csi_index(self):
        """同步中证、上交所深交所A股指数 index_stock_info"""
        df = ak.index_stock_info()
        insert_count = 0
        for _, row in df.iterrows():
            symbol = row["index_code"]
            name = row["display_name"]
            data = {
                "symbol": symbol,
                "exchange_prefix": "csi",
                "vt_symbol": f"{symbol}.csi",
                "index_name": name,
                "short_name": name,
                "publisher": "中证指数公司",
                "category": "宽基",
                "update_time": datetime.datetime.now(tz=DB_TZ)
            }
            try:
                self.DbIndexMeta.insert(data).on_conflict(
                    conflict_target=[self.DbIndexMeta.vt_symbol],
                    preserve=[
                        self.DbIndexMeta.index_name,
                        self.DbIndexMeta.short_name,
                        self.DbIndexMeta.publisher,
                        self.DbIndexMeta.category,
                        self.DbIndexMeta.update_time
                    ]
                ).execute()
                insert_count += 1
            except IntegrityError as e:
                self.output(f"记录冲突跳过 {data['vt_symbol']}: {str(e)}")
        self.output(f"中证指数处理 {insert_count} 条")

    def _sync_shenwan_index(self):
        """同步申万行业指数 sw_index_first_info"""
        df = ak.sw_index_first_info()
        insert_count = 0
        for _, row in df.iterrows():
            code: str = row["行业代码"]
            data = {
                "symbol": code,
                "exchange_prefix": "sw",
                "vt_symbol": f"{code}.sw",
                "index_name": row["行业名称"],
                "short_name": row["行业名称"],
                "publisher": "申万宏源",
                "category": "行业",
                "update_time": datetime.datetime.now(tz=DB_TZ)
            }
            try:
                self.DbIndexMeta.insert(data).on_conflict(
                    conflict_target=[self.DbIndexMeta.vt_symbol],
                    preserve=[
                        self.DbIndexMeta.index_name,
                        self.DbIndexMeta.short_name,
                        self.DbIndexMeta.update_time
                    ]
                ).execute()
                insert_count += 1
            except IntegrityError as e:
                self.output(f"记录冲突跳过 {data['vt_symbol']}: {str(e)}")
        self.output(f"申万指数处理 {insert_count} 条")

    def _sync_global_index(self):
        """全球指数 index_global_spot_em"""
        df = ak.index_global_spot_em()
        insert_count = 0
        for _, row in df.iterrows():
            symbol = str(row["代码"])
            data = {
                "symbol": symbol,
                "exchange_prefix": "global",
                "vt_symbol": f"{symbol}.global",
                "index_name": row["名称"],
                "short_name": row["名称"],
                "publisher": "全球市场",
                "category": "全球",
                "update_time": datetime.datetime.now(tz=DB_TZ)
            }
            try:
                self.DbIndexMeta.insert(data).on_conflict(
                    conflict_target=[self.DbIndexMeta.vt_symbol],
                    preserve=[
                        self.DbIndexMeta.index_name,
                        self.DbIndexMeta.short_name,
                        self.DbIndexMeta.update_time
                    ]
                ).execute()
                insert_count += 1
            except IntegrityError as e:
                self.output(f"记录冲突跳过 {data['vt_symbol']}: {str(e)}")
        self.output(f"全球指数处理 {insert_count} 条")

    def query_index_meta(self, vt_symbol: Optional[str] = None, category: Optional[str] = None) -> List[Dict]:
        """
        查询指数元信息
        :param vt_symbol: 例如 "000300.csi"
        :param category: "宽基"/"行业"/"全球"
        :return: dict列表
        """
        q = self.DbIndexMeta.select()
        if vt_symbol:
            q = q.where(self.DbIndexMeta.vt_symbol == vt_symbol)
        if category:
            q = q.where(self.DbIndexMeta.category == category)
        result = []
        for row in q:
            result.append(row.__dict__["__data__"])
        return result


class Datafeed(BaseDatafeed):
    """AKShare数据服务，扩展指数元信息采集"""

    def __init__(self):
        super().__init__()
        self.name: str = "akshare_plus"
        self.gateway_name: str = GATEWAY_NAME
        # 从SETTINGS读取（预留配置，后续可在json配置添加akshare相关）
        self.username: str = SETTINGS.get("datafeed.username", "")
        self.password: str = SETTINGS.get("datafeed.password", "")
        self.inited: bool = False
        # 指数元采集器，懒初始化
        self._index_meta_collector: Optional[IndexMetaCollector] = None

    def init(self, output: callable = print) -> bool:
        """初始化，懒加载，同时初始化自定义数据表"""
        if self.inited:
            return True
        try:
            # 初始化自定义数据库表（models）
            from .models import init_custom_tables
            init_custom_tables()
            # 实例化指数元采集器
            self._index_meta_collector = IndexMetaCollector(output_cb=output)

            self.inited = True
            output("AKShare数据服务初始化成功（已加载指数元信息模块）")
            return True
        except Exception as e:
            output(f"AKShare数据服务初始化失败: {str(e)}")
            return False

    # ==================== 对外暴露指数元信息API ====================
    def sync_index_meta(self, output: callable = print):
        """
        全量同步指数元信息总表
        ⚠️建议每周调用一次，不要频繁调用，防止akshare限流
        """
        if not self.inited or self._index_meta_collector is None:
            output("Datafeed未初始化，请先调用init()")
            return
        self._index_meta_collector.sync_all_index_meta()

    def query_index_meta(self, vt_symbol: Optional[str] = None, category: Optional[str] = None) -> List[Dict]:
        """
        查询指数元信息
        :param vt_symbol: "000300.csi"
        :param category: "宽基"/"行业"/"全球"
        :return: List[dict]
        """
        if not self.inited or self._index_meta_collector is None:
            return []
        return self._index_meta_collector.query_index_meta(vt_symbol, category)
    # ==============================================================

    def _convert_df_to_bars(
        self,
        df: pd.DataFrame,
        symbol: str,
        exchange: Exchange,
        interval: Interval,
        req_start: datetime,
        req_end: datetime,
        output: callable
    ) -> List[BarData]:
        """
        DataFrame转为BarData列表：
        1.时间解析；2.安全数值转换；3.使用dict做时间去重；4.排序输出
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
                    dt = dt.replace(hour=15, minute=0, second=0)
                # 绑定veighna标准时区
                dt = dt.replace(tzinfo=DB_TZ)
                # 本地时间范围过滤
                if not (req_start <= dt <= req_end):
                    continue

                def safe_float(val):
                    v = float(val) if pd.notna(val) else 0.0
                    if np.isnan(v) or np.isinf(v):
                        return 0.0
                    return round_to(v, 0.000001)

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
                    gateway_name=self.gateway_name
                )
                bar_dict[dt] = bar
            except Exception as ex:
                output(f"解析单行数据跳过，异常:{str(ex)}")
                continue
        # 按时间升序排序输出
        bar_keys = sorted(bar_dict.keys())
        bars = [bar_dict[k] for k in bar_keys]
        return bars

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
        start_str = start.strftime("%Y%m%d")
        end_str = end.strftime("%Y%m%d")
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
                            adjust="qfq"
                        )
                    else:
                        df = ak.stock_zh_a_hist(
                            symbol=ak_symbol,
                            period=ak_interval,
                            start_date=start_str,
                            end_date=end_str,
                            adjust="qfq"
                        )
                if df.empty:
                    output(f"查询 {symbol} {interval} 返回空数据")
                    return []
                bars = self._convert_df_to_bars(
                    df=df,
                    symbol=symbol,
                    exchange=exchange,
                    interval=interval,
                    req_start=start,
                    req_end=end,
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
