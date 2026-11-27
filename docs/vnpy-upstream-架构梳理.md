# vnpy 4.5.0 架构梳理（vnpy_upstream）

> 分析对象：`C:\Users\yanglei\PycharmProjects\vnpy_upstream`
> 版本：`vnpy 4.5.0`（`vnpy/__init__.py` `__version__`）
> 分支 / HEAD：`master` / `c6e231ca`（2026-10-06，`[Fix] mypy related warning`）
> 工作区状态：仅 `examples/veighna_trader/run.py` 有一处未提交改动（重复导入 `EventEngine`，功能性无变化）
> 方法：只读调查（SCOPE → ROUTE → EFFECT → BREAK → SHIP），全部结论标注证据等级
> 证据等级：`confirmed`（源码/配置直接可见）｜`inferred`（由已读代码推导，未运行验证）｜`unknown`（未读或不可验证）

---

## 一、一句话结论

vnpy 4.5.0 是一个**单进程、事件总线驱动、显式装配**的量化交易框架：`EventEngine` 用「队列 + 两个线程（事件消费线程 / 定时线程）」把所有状态变更收敛到一个汇聚点；`MainEngine` 用 `add_engine` / `add_gateway` / `add_app` 三个方法把内核引擎、柜台网关、业务 App 即时实例化并注册，**「注册」就等于「装配完成」**，没有任何插件自动发现机制；`OmsEngine` 在内存里维护 tick/order/trade/position/account/contract/quote 七类缓存，并借 `OffsetConverter` 完成平今/平昨、锁仓/净仓的委托换算；UI（`trader/ui` + `chart`）与研究工作台（`alpha`）、跨进程服务（`rpc`）是三个**可选边界**，彼此之间只通过 `MainEngine` 接口和事件总线耦合。

架构的关键约束不是「能力够不够」，而是**边界在哪里断**：事件消费线程一旦被处理器异常打断就会静默死亡；数据服务缺失时只会降级为空实现而不是报错；通知链路的「投递」不等于「送达」。这三处在下面都有专门的责任闭合卡。

---

## 二、范围与证据矩阵

调查范围：`vnpy/` 全量（5 个子包、约 50 个文件），重点为 `vnpy/trader/`（内核，约 180KB 源码）。未展开的点在第十五节列出。

| # | 结论 | 定位 | 等级 |
|---|---|---|---|
| E1 | 包版本 4.5.0，`pyproject.toml` 中 `packages = ["vnpy"]`，Python ≥3.10 | `vnpy/__init__.py`；`pyproject.toml` | confirmed |
| E2 | `vnpy/` 下只有 5 个子包：`event` `trader` `chart` `alpha` `rpc`，没有顶层业务逻辑 | 目录清单 | confirmed |
| E3 | `EventEngine` 用 `Queue` + 2 个 `Thread`（`_run` 消费、`_run_timer` 心跳），`interval` 默认 1 秒 | `vnpy/event/engine.py:35` | confirmed |
| E4 | 消费循环只 `except Empty`，处理器抛出的其它异常不受捕获 | `vnpy/event/engine.py` `_run` | confirmed |
| E5 | 事件类型带点号后缀可做「按合约」细粒度订阅：`on_tick` 同时投递 `eTick.` 与 `eTick.{vt_symbol}` | `vnpy/trader/gateway.py` `on_tick` | confirmed |
| E6 | `EVENT_LOG = "eLog"` 无点号后缀，与其它 7 个事件命名不一致 | `vnpy/trader/event.py` | confirmed |
| E7 | `MainEngine.__init__` 先 `event_engine.start()`，再 `os.chdir(TRADER_DIR)`，最后 `init_engines()` | `vnpy/trader/engine.py:94-110` | confirmed |
| E8 | 内置引擎 4 个：`LogEngine`(338) `OmsEngine`(375) `EmailEngine`(623) `WechatEngine`(701) | `vnpy/trader/engine.py:149-177` | confirmed |
| E9 | `init_engines` 把 OMS 的 18 个访问/换算方法平铺挂到 `MainEngine` 实例上 | `vnpy/trader/engine.py:156-174` | confirmed |
| E10 | `add_app` = `app_class()` 取元数据 + `add_engine(app.engine_class)`；App 注册即引擎实例化 | `vnpy/trader/engine.py:139-147` | confirmed |
| E11 | 功能菜单在 `init_menu` 里 `import_module(app.app_module + ".ui")` 再 `getattr(ui_module, app.widget_name)`，UI 是运行时动态导入 | `vnpy/trader/ui/mainwindow.py:159-160` | confirmed |
| E12 | `BaseMonitor.register_event` 注册的是 `self.signal.emit`（Qt Signal），不是直接注册处理函数 | `vnpy/trader/ui/widget.py:327-333` | confirmed |
| E13 | `OmsEngine` 订阅 7 类业务事件，order/trade/position 变更会同步喂给 `OffsetConverter` | `vnpy/trader/engine.py:401-411`、`420-460` | confirmed |
| E14 | `OffsetConverter` 按网关懒建（收到该网关首个 contract 事件时创建） | `vnpy/trader/engine.py:470`、`vnpy/trader/converter.py:340` | confirmed |
| E15 | `get_datafeed()` 在 `datafeed.name` 为空时返回 `BaseDatafeed` 并打印提示；仅捕获 `ModuleNotFoundError` | `vnpy/trader/datafeed.py:43-74` | confirmed |
| E16 | `get_database()` 在驱动缺失（`ModuleNotFoundError`）时**自动**回退 `vnpy_sqlite` | `vnpy/trader/database.py:143-165` | confirmed |
| E17 | 默认配置：`datafeed.name=""`、`database.name="sqlite"`、`log.active=True`、字体微软雅黑 12 | `vnpy/trader/setting.py:11-42` | confirmed |
| E18 | `TRADER_DIR` 在导入 `utility` 时确定（优先 `./.vntrader`，否则 `~/.vntrader`），并 `sys.path.append` | `vnpy/trader/utility.py:40-66` | confirmed |
| E19 | `vnpy.alpha` 依赖 `polars/scipy/scikit-learn/lightgbm/torch/pyarrow`，属 `optional-dependencies = alpha`，不在核心依赖 | `pyproject.toml` | confirmed（依赖声明）／运行未验证 |
| E20 | `RpcClient` 用 `__getattr__` 动态生成远程方法，`timeout` 默认 30000ms；心跳 10s 一次、容忍 30s | `vnpy/rpc/client.py`、`vnpy/rpc/common.py` | confirmed |
| E21 | `vnpy/trader/__init__.py` 只有一行 docstring，`import vnpy.trader` 无副作用 | `vnpy/trader/__init__.py` | confirmed |
| E22 | `vnpy.trader.logger` 在**导入时**即重配 loguru 并创建日志文件 sink | `vnpy/trader/logger.py:36-59` | confirmed |

---

## 三、分层职责

```mermaid
graph TD
    subgraph L5["L5 可选边界：跨进程 / 跨机"]
        RPC["vnpy/rpc<br/>ZMQ REQ-REP + PUB-SUB<br/>心跳 10s / 容忍 30s"]
    end

    subgraph L4["L4 研究层"]
        ALPHA["vnpy/alpha<br/>AlphaLab 文件库 / AlphaDataset(polars)<br/>AlphaModel / AlphaStrategy / BacktestingEngine"]
    end

    subgraph L3["L3 表现层（Qt 主线程）"]
        UI["vnpy/trader/ui<br/>MainWindow / 25 个 Widget"]
        CHART["vnpy/chart<br/>ChartWidget / CandleItem / VolumeItem"]
    end

    subgraph L2["L2 适配层（外部世界）"]
        GW["BaseGateway<br/>柜台 / 仿真 / 外部 API"]
        DF["BaseDatafeed<br/>历史行情服务"]
        DB["BaseDatabase<br/>SQLite / MySQL / MongoDB"]
        NOTIFY["EmailEngine / WechatEngine"]
    end

    subgraph L1["L1 交易内核"]
        ME["MainEngine<br/>门面 + 装配器"]
        OMS["OmsEngine + OffsetConverter<br/>内存对象缓存"]
        LG["LogEngine<br/>事件日志 → loguru"]
        UTIL["utility<br/>TRADER_DIR / BarGenerator / ArrayManager / optimize"]
    end

    subgraph L0["L0 基础设施"]
        EE["EventEngine<br/>Queue + 2 Thread"]
    end

    ME --> OMS
    ME --> LG
    ME --> GW
    ME --> NOTIFY
    ME --> UTIL
    OMS --> EE
    LG --> EE
    GW --> EE
    UI --> ME
    UI --> EE
    UI --> CHART
    CHART --> ME
    ALPHA --> DB
    ALPHA -->|pickle / parquet| FS[(本地文件系统)]
    RPC --> ME
```

### 各层一句话职责

| 层 | 职责 | 允许做的事 | 明确不做的事 |
|---|---|---|---|
| L0 `event` | 线程安全的「投递-分发」通道，含定时心跳事件 | 收事件、按 type 找 handler 列表、同步调用 | 不做业务判断，不做异常兜底（关键） |
| L1 `trader/engine` | 装配、门面转发、内存 OMS 缓存、日志与通知引擎 | 实例化引擎/网关/App、维护缓存、转发下单 | 不实现柜台协议，不写数据库 |
| L2 `gateway` / `datafeed` / `database` | 统一抽象：行情回调、历史数据、K线/Tick 持久化 | 各自实现 connect/subscribe/send_order、save/load | 不碰 UI，不做跨合约风控 |
| L3 `ui` / `chart` | Qt 界面、K线绘制、用户操作入口 | 事件 → Signal → 表格/K线 | 不在事件线程里直接改控件（靠 Signal 桥） |
| L4 `alpha` | 因子数据集、模型训练、组合回测、因子评价 | polars 向量化计算、pickle 资产、plotly 报告 | 不接实盘网关（回测自带撮合） |
| L5 `rpc` | 把方法暴露成远程调用，把事件推送出去 | pickle 序列化、topic 订阅 | 不做鉴权（仅传输层约定） |

---

## 四、启动装配

### 4.1 参考启动入口（`examples/veighna_trader/run.py`）

```python
qapp          = create_qapp()                 # 1. Qt 应用 + 样式/字体/图标/异常钩子
event_engine  = EventEngine()                 # 2. 事件总线（尚未 start）
main_engine   = MainEngine(event_engine)      # 3. 内部 start + chdir + 4 个内置引擎
main_engine.add_gateway(CtpGateway)           # 4. 柜台网关实例化
main_engine.add_app(CtaStrategyApp)           # 5. 业务 App → 引擎
main_engine.add_app(CtaBacktesterApp)
main_engine.add_app(DataManagerApp)
main_window   = MainWindow(main_engine, event_engine)  # 6. 建 8 个 dock + 菜单
main_window.showMaximized()
qapp.exec()                                   # 7. 进入 Qt 事件循环
```

注意顺序不是风格问题，而是**硬约束**：`MainWindow.init_menu` 会遍历 `main_engine.get_all_apps()` 并为每个 App `import_module(app.app_module + ".ui")`（`mainwindow.py:159`）。App 必须在 `MainWindow` 构造之前注册完毕，否则菜单里不会有对应入口。

### 4.2 MainEngine 构造顺序（`engine.py:94-110`）

| 步骤 | 动作 | 副作用 |
|---|---|---|
| 1 | 无 `event_engine` 则自建 `EventEngine()` | 创建两个线程对象（未启动） |
| 2 | `self.event_engine.start()` | 两个后台线程开始运行 |
| 3 | 初始化 4 个字典/列表：`gateways` `engines` `apps` `exchanges` | — |
| 4 | `os.chdir(TRADER_DIR)` | **改变进程级工作目录**（全局副作用） |
| 5 | `init_engines()` | 依次装配 Log → OMS(+18 方法挂载) → Email → Wechat |

`init_engines` 的第 2 步值得单独记住：`get_tick` / `get_order` / `get_all_*` / `convert_order_request` 等 **18 个方法**不是 `MainEngine` 自己定义的，而是把 `OmsEngine` 的 bound method 平铺赋值到实例上（`engine.py:156-174`）。所以 `MainEngine` 的门面能力有一半是「借来的」，OMS 是真正的数据持有者。

### 4.3 三种装配的语义差异

| 方法 | 入参 | 是否立即实例化 | 注册表 | 额外动作 |
|---|---|---|---|---|
| `add_engine(engine_class)` | 引擎类 | 是 | `engines[engine.engine_name]` | 无 |
| `add_gateway(gateway_class, name="")` | 网关类 | 是 | `gateways[gateway_name]` | 名字取 `default_name`；把 `gateway.exchanges` 并入 `self.exchanges` |
| `add_app(app_class)` | App 类 | 是（两段） | `apps[app.app_name]` + 引擎进 `engines` | 先 `app_class()` 取元数据，再 `add_engine(app.engine_class)` |

`BaseApp` 本身**没有任何方法**，只有 7 个类属性注解（`app_name` `app_module` `app_path` `display_name` `engine_class` `widget_name` `icon_name`，`vnpy/trader/app.py:14`）。它就是一张「装配清单」：告诉 MainEngine 该实例化哪个引擎、告诉 MainWindow 该从哪个模块取哪个 Widget。

### 4.4 导入期副作用（容易被低估）

| 模块 | 导入时发生什么 | 影响 |
|---|---|---|
| `vnpy/trader/utility.py:63-66` | 计算 `TRADER_DIR`/`TEMP_DIR`，必要时 `mkdir`，并 `sys.path.append(TRADER_DIR)` | 决定所有配置文件、日志、数据库的落盘根目录 |
| `vnpy/trader/setting.py:42-43` | 读 `vt_setting.json` 并 `SETTINGS.update(...)` | 配置在**首次 import 时**固化，运行期改文件不生效 |
| `vnpy/trader/logger.py:36-59` | `logger.remove()` + 按配置加 console/file sink | 生成 `log/vt_YYYYMMDD.log`；重复导入不会重复添加 |
| `vnpy/trader/database.py:18` | `ZoneInfo(SETTINGS["database.timezone"])` | 时区错误会在导入期直接抛异常 |

`vnpy/trader/__init__.py` 只有 docstring（E21），所以 `import vnpy.trader` 本身是干净的；真正带副作用的是上面这四个子模块。

---

## 五、事件总线（L0）

### 5.1 结构

```mermaid
graph LR
    P1["Gateway.on_tick<br/>on_order / on_trade ..."] -->|put| Q[(Queue)]
    P2["MainEngine.write_log<br/>App / UI"] -->|put| Q
    T["_run_timer 线程<br/>每 interval 秒"] -->|put EVENT_TIMER| Q
    Q -->|get timeout=1| R["_run 线程<br/>_process()"]
    R --> H1["_handlers[event.type]<br/>专用处理器列表"]
    R --> H2["_general_handlers<br/>通用处理器"]
```

- `Event` 只有 `type` + `data` 两个字段（`engine.py:16`）。
- `_handlers` 是 `defaultdict(list)`，按 `event.type` 精确匹配；`_general_handlers` 收全部事件。
- `_process` 先跑专用列表、再跑通用列表，**同步、顺序、无 try/except**。
- `EVENT_TIMER = "eTimer"`（`engine.py:13`），由 `_run_timer` 按 `interval` 秒投递，是策略层做定时任务的标准抓手。

### 5.2 事件粒度设计

两层设计是刻意的：

| 订阅方式 | 事件类型 | 用途 |
|---|---|---|
| 全市场 | `eTick.` / `eOrder.` / `eTrade.` / `ePosition.` / `eAccount.` / `eQuote.` / `eContract.` | OMS、监控表等「要所有合约」的消费者 |
| 单合约 | `eTick.{vt_symbol}` / `eOrder.{vt_orderid}` | 单个合约的图表、单个策略实例 |

`BaseGateway.on_tick` 一次回调会投递**两个**事件（`gateway.py` `on_tick`），所以订阅单合约不会漏，订阅全市场也不会重复处理——前提是消费者只选其中一种粒度。

`EVENT_LOG = "eLog"`（`event.py`）是唯一的例外：没有点号后缀，也没有单条日志级别的细分事件，日志只按全量分发。这是历史包袱，写订阅代码时不要照抄格式推断。

---

## 六、交易内核（L1）

### 6.1 对象模型（`vnpy/trader/object.py`）

统一基类 `BaseData`（:18）：`gateway_name: str` + `extra: dict | None`（`init=False`，不参与构造）。所有业务对象在 `__post_init__` 里生成 `vt_symbol`（= `symbol.EXCHANGE`），这是全框架主键。

| 类别 | 类（行号） | 关键派生能力 |
|---|---|---|
| 行情 | `TickData`(30) `BarData`(88) | `TickData.localtime`；`BarData.interval: Interval` |
| 交易 | `OrderData`(112) `TradeData`(154) `PositionData`(179) `AccountData`(201) | `OrderData.is_active()`、`create_cancel_request()` |
| 静态/报价 | `ContractData`(233) `QuoteData`(265) `LogData`(219) | `QuoteData.is_active()`、`create_cancel_request()` |
| 请求 | `SubscribeRequest`(307) `OrderRequest`(321) `CancelRequest`(359) `HistoryRequest`(374) `QuoteRequest`(391) | `OrderRequest.create_order_data()`、`QuoteRequest.create_quote_data()` |

`OrderRequest → OrderData` 的转换放在请求对象上而不是引擎上，意味着**「发单前的本地委托镜像」是产生在调用方的**——网关必须自己决定何时把 `OrderData` 推回事件总线（典型做法是本地先推一条 `SUBMITTING`，柜台确认后再推 `NOTTRADED`）。

### 6.2 枚举（`vnpy/trader/constant.py`）

| 枚举 | 成员规模 | 说明 |
|---|---|---|
| `Direction`(10) | LONG / SHORT / NET | `NET` 不是方向，是「净仓换算」的标记 |
| `Offset`(19) | NONE / OPEN / CLOSE / CLOSETODAY / CLOSEYESTERDAY | 平今平昨分离是国内期货特色 |
| `Status`(30) | SUBMITTING / NOTTRADED / PARTTRADED / ALLTRADED / CANCELLED / REJECTED | `is_active()` 判定依据 |
| `Product`(42) | 12 种（含 ETF / CFD，无中文翻译） | 供上层做业务分类 |
| `OrderType`(61) | LIMIT / MARKET / STOP / FAK / FOK / RFQ / ETF | — |
| `Exchange`(82) | 国内 16 + 全球 30 + LOCAL / GLOBAL | `EUREX` 的 value 是 `"EUX"`（易踩坑） |
| `Interval`(152) | MINUTE="1m" / HOUR="1h" / DAILY="d" / WEEKLY="w" / TICK="tick" | 决定 BarGenerator 与时序库分组 |

### 6.3 OmsEngine：内存里的「唯一真相源之一」

`OmsEngine` 订阅 7 类事件（`engine.py:401-411`），维护以下状态：

| 缓存 | 键 | 更新时机（事件） | 附带动作 |
|---|---|---|---|
| `ticks` | `vt_symbol` | `eTick.` | 覆盖式最新值 |
| `orders` | `vt_orderid` | `eOrder.` | 同步维护 `active_orders`；喂 `OffsetConverter.update_order` |
| `trades` | `vt_tradeid` | `eTrade.` | 喂 `OffsetConverter.update_trade` |
| `positions` | `vt_positionid` | `ePosition.` | 喂 `OffsetConverter.update_position` |
| `accounts` | `vt_accountid` | `eAccount.` | — |
| `contracts` | `vt_symbol` | `eContract.` | 首次见到该网关时懒建 `OffsetConverter` |
| `quotes` | `vt_quoteid` | `eQuote.` | 维护 `active_quotes` |

读接口是一组 `get_x` / `get_all_x`（:495-590），写接口只有三个：`update_order_request`(:591)、`convert_order_request`(:599)、`get_converter`(:616)。

**这里要明确一条边界**：`OmsEngine` 的缓存是**进程内、非持久、无重放**的。进程重启后订单/成交历史为空，只有落库的 bar/tick 才在数据库里。任何「重启后还能查当天委托」的预期都不成立。

### 6.4 OffsetConverter：平今/平昨与锁仓/净仓

`PositionHolding`（`converter.py:22`）按合约维护多空持仓明细（今仓/昨仓/冻结），`OffsetConverter`（:340）按 `gateway_name` 各自持有一份 `holdings`。

三种换算策略：

| 方法 | 适用场景 | 分支要点 |
|---|---|---|
| `convert_order_request_shfe`(:192) | 上期所（平今平昨严格区分） | 按今仓/昨仓可用量拆分，必要时只平可平部分 |
| `convert_order_request_lock`(:228) | 锁仓模式（多空双向持仓并存） | 优先用反向持仓做「锁仓平仓」，再开新仓 |
| `convert_order_request_net`(:270) | 净仓模式（多空轧差） | 先平反向净持仓，剩余量转开仓 |

`is_convert_required(vt_symbol)`(:436) 是总开关：命中则所有 `update_order/trade/position/request` 都先按 `get_position_holding` 找/建 holding，再更新；不命中则整条链路 no-op。

**必须注意的反例**：`OffsetConverter` 只有收到该网关的 **contract 事件**才会被创建（`engine.py:470`）。如果某个网关从不推送合约，`convert_order_request` 就找不到 converter，只会原样返回请求——「自动拆平今平昨」在这些网关上不生效。

### 6.5 下单主链

```mermaid
sequenceDiagram
    participant UI as TradingWidget
    participant ME as MainEngine
    participant GW as BaseGateway
    participant EE as EventEngine
    participant OMS as OmsEngine

    UI->>ME: send_order(OrderRequest, gateway_name)
    ME->>GW: gateway.send_order(req)
    GW->>GW: 校验合约/价格/量、生成本地 OrderData(SUBMITTING)
    GW->>EE: on_order(order) → put(eOrder.)
    GW-->>ME: 返回 vt_orderid（或被拒时返回空串）
    ME-->>UI: 返回 vt_orderid
    EE->>OMS: process_order_event → 缓存 + converter.update_order
```

关键事实：`MainEngine.send_order` 在网关不存在时**返回空串而不是抛异常**（`engine.py:274-275`），`cancel_order` 在网关不存在时**直接静默返回**（:280-285）。这类「静默降级」是本框架的统一风格，调用方必须自己检查返回值。

### 6.6 BarGenerator / ArrayManager / optimize（`utility.py`）

| 组件 | 行号 | 职责 | 约束 |
|---|---|---|---|
| `BarGenerator` | 173 | Tick → 1 分钟 K；1 分钟 → N 分钟 / N 小时 / 日 K | N 分钟必须整除 60（docstring 明写 2/3/5/6/10/15/20/30）；小时窗口任意 |
| `ArrayManager` | 504 | 固定长度环形数组 + 36 组技术指标 | 依赖 `ta-lib`；每个指标都同时提供「标量」与「数组」两种重载 |
| `round_to` / `floor_to` / `ceil_to` | 126/136/146 | 按最小变动价位取整 | 与 `pricetick` 强绑定 |
| `virtual` 装饰器 | 1298 | 标记「可被覆盖/桩化」的接口 | 仅语义标记 |

`ArrayManager` 的指标覆盖 8 大类：均线（sma/ema/kama/wma）、动量（apo/cmo/mom/ppo/roc/rocr/rocp/rocr_100/trix）、波动统计（std/obv/cci/atr/natr/rsi）、趋势（macd/adx/adxr/dx/±di/willr/ultosc/trange）、通道（boll/keltner/donchian/aroon/aroonosc）、方向（±dm/mfi）、量能（ad/adosc/bop）、其他（stoch/sar）。**全部走 ta-lib**，没有纯 Python 兜底。

### 6.7 参数优化（`trader/optimize.py`）

- `OptimizationSetting`：`add_parameter(name, start, end=None, step=None)`，`end/step` 为空即固定参数；`generate_settings()` 用 `itertools.product` 展开全部组合（**组合数爆炸风险**）。
- `run_bf_optimization`：`ProcessPoolExecutor(mp_context=get_context("spawn"))` + `tqdm`，按 `key_func` 倒序排序。
- `run_ga_optimization`：DEAP `eaMuPlusLambda` + `selNSGA2` + `cxTwoPoint`；用 `Manager().dict()` 做**跨进程结果缓存**，`ga_evaluate` 命中缓存直接复用，避免同一组参数重复回测。
- 默认参数：`pop_size=100`、`ngen=30`、`cxpb=0.95`、`indpb=1.0`，`mu=0.8*pop_size`、`lambda_=pop_size`、`mutpb=1-cxpb`。

`spawn` 是硬约束：评估函数必须可 pickle，策略类不能在模块级持有不可序列化的对象。

---

## 七、外部边界

### 7.1 BaseGateway（`gateway.py:37`）

抽象契约 + 回调封装。抽象方法 10 个：`connect` / `close` / `subscribe` / `send_order` / `cancel_order` / `send_quote` / `cancel_quote` / `query_account` / `query_position` / `query_history`（默认返回 `[]`）。

类属性：`default_name=""`、`default_setting={}`、`exchanges=[]`——这三个就是 `add_gateway` 需要的全部元数据。

`on_*` 系列是**非抽象**的公共回调（`on_tick` `on_trade` `on_order` `on_position` `on_account` `on_quote` `on_log` `on_contract`），职责只有「组 `Event` + `put`」。`write_log`(:159) 也走事件，所以网关里所有日志最终都会经 `LogEngine` 落到 loguru。

docstring 明确了 4 条硬要求（这是写网关时的验收清单）：线程安全、回调非阻塞、断线自连、回调对象需 copy（因为下游会长期持有引用）。

### 7.2 数据服务（`datafeed.py`）

`BaseDatafeed`（:14）三个方法：`init()` 默认 `False`、`query_bar_history()` / `query_tick_history()` 默认打印「没有正确配置数据服务」并返回 `[]`。

`get_datafeed()`（:43）：

| 条件 | 结果 | 是否提示 |
|---|---|---|
| `SETTINGS["datafeed.name"] == ""`（**默认值**） | `BaseDatafeed()` | `print` 中文提示 |
| 模块可导入 | `module.Datafeed()` | 无 |
| `ModuleNotFoundError` | `BaseDatafeed()` | `print` 建议 `pip install vnpy_x` |
| 模块存在但 `Datafeed()` 构造抛异常 | **异常向上冒泡** | — |

结果缓存在模块级全局 `datafeed`，**之后改配置不会重新加载**（进程内单例）。

### 7.3 数据库（`database.py`）

`BaseDatabase`（:56）8 个抽象方法，`save_*` 都带 `stream: bool = False` 且返回 `bool`；两个 `@dataclass` 概览 `BarOverview`(30) / `TickOverview`(44)。

```mermaid
graph LR
    A["get_database()"] --> B{"database 已存在?"}
    B -->|是| C["直接返回单例"]
    B -->|否| D["读 SETTINGS['database.name']<br/>默认 sqlite"]
    D --> E["import vnpy_{name}"]
    E -->|成功| F["module.Database()"]
    E -->|ModuleNotFoundError| G["import vnpy_sqlite<br/>打印提示"]
    G --> H["module.Database()"]
```

和 datafeed 的关键差异：数据库是**自动兜底**（找不到驱动就用 SQLite），数据服务是**降级为空实现**（不报错但查不到数据）。两者都会吞掉 `ModuleNotFoundError`，但只有数据库会真的「换一个能用的实现」。若 `vnpy_sqlite` 也未安装，则 `ModuleNotFoundError` 直接向上抛出。

时区：`DB_TZ = ZoneInfo(SETTINGS["database.timezone"])`（默认 `get_localzone_name()`），`convert_tz(dt)` 转成本地时区后**去掉 tzinfo**再落库（`database.py:18-28`）——即库里存的是「naive 本地时间」。

### 7.4 日志与通知

| 通道 | 入口 | 实现 | 失败行为 |
|---|---|---|---|
| 日志 | 任意 `write_log` → `Event(EVENT_LOG, LogData)` | `LogEngine.process_log_event`(:361) 按 `log.active` 开关，`level_map` 映射到 loguru 级别，`logger.bind(gateway_name=...)` | 无异常兜底 |
| 邮件 | `EmailEngine.send_email`(:638) | 首次调用才启动线程；`Queue` + `smtplib.SMTP_SSL` | 捕获 `Exception` → `write_log`「邮件发送失败」，**不重试** |
| 微信 | `WechatEngine.send_wechat`(:822) | 独立线程 + `Queue` + `pending_msgs` + `send_interval=60` 秒限流 | 见 7.5 |

`MainEngine.send_notification`(:187) 会**同时**推向邮件和微信两路，`subject` 缺省为当前时间字符串。

### 7.5 微信推送（`trader/wechat.py` + `WechatEngine`）

- 走 iLink HTTP 接口（`DEFAULT_BASE_URL = https://ilinkai.weixin.qq.com`），固定请求头 `iLink-App-Id: bot`、`channel_version=2.2.0`。
- 绑定流程：`request_qrcode()` 取二维码 → `wait_for_login()` 轮询拿 `Credentials(bot_id, token, base_url)` → `WechatEngine.bind()` 落盘 `wechat_setting.json` 并启动发送线程。
- 错误分类：`WeixinError` / `SessionExpired`（`ret == -14`）/ `WeixinTimeout`。
- 凭据明文存于 `~/.vntrader/wechat_setting.json`（`load_setting`/`save_setting` 直接 `load_json`/`save_json`）。

---

## 八、表现层（L3）

### 8.1 Qt 应用与异常兜底（`trader/ui/qt.py`）

`create_qapp()` 做 5 件事：`qdarkstyle` 暗色皮肤、`font.family/size` 字体、`vnpy.ico` 图标、Windows 下设置 `AppUserModelID`（任务栏图标归组）、安装两个异常钩子：

| 钩子 | 捕获范围 | 动作 |
|---|---|---|
| `sys.excepthook` | Qt 主线程未捕获异常 | loguru CRITICAL + 调用原生 hook + 把 traceback 投给 `ExceptionWidget` |
| `threading.excepthook` | 后台线程未捕获异常 | 同上 |

`ExceptionWidget` 是 600×600 固定窗口，含「复制 / 求助（跳 vnpy 论坛）/ 关闭」三个按钮。

**这两个钩子的作用只是「看见」，不是「修复」**：线程该终止还是终止（见责任闭合卡 A）。

### 8.2 MainWindow（`mainwindow.py:40`）

`init_ui` 顺序固定：`setWindowTitle` → `init_dock` → `init_toolbar` → `init_menu` → `load_window_setting("custom")`。标题含版本号与 `TRADER_DIR`，一眼能看出当前配置根目录。

8 个 dock（`init_dock`:71-121）：

| 区域 | Dock |
|---|---|
| 左 | 交易（`TradingWidget`） |
| 右 | 行情 / 委托 / 活动 / 成交（`TickMonitor` `OrderMonitor` `ActiveOrderMonitor` `TradeMonitor`） |
| 底 | 日志 / 资金 / 持仓（`LogMonitor` `AccountMonitor` `PositionMonitor`） |

细节：`tabifyDockWidget(active, order)` 把「活动」和「委托」叠成标签页；建完立刻 `save_window_setting("default")` 存基线布局；行情表与持仓表的 `itemDoubleClicked` 都连到 `trading_widget.update_with_cell`（双击一行即把合约填进下单面板）。

菜单（`init_menu`:123-214）：

| 菜单 | 内容 | 动态性 |
|---|---|---|
| 系统 | 「连接{gateway_name}」× N + 退出 | 由 `get_all_gateway_names()` 决定，**网关必须在建窗前注册** |
| 功能 | 每个 App 一项 | 运行时 `import_module(app.app_module + ".ui")` + `getattr(widget_name)` |
| （工具栏动作） | 配置 / 微信 | 打开 `GlobalDialog` / `WechatDialog` |
| 帮助 | 查询合约 / 还原窗口 / 测试邮件 / 社区论坛 / 关于 | — |

窗口布局持久化：`save_window_setting`(:329) / `load_window_setting`(:337) / `restore_window_setting`(:349) 三个方法读写 `TEMP_DIR` 下的 json，`default` 与 `custom` 两套 key 分离——用户拖坏了布局可以用「还原窗口」回到出厂。

### 8.3 监控表与线程桥（`ui/widget.py`）

25 个类，按职责分四组：

| 分组 | 类（行号） |
|---|---|
| 单元格渲染 | `BaseCell`(60) `EnumCell`(101) `DirectionCell`(120) `BidCell`(143) `AskCell`(157) `PnlCell`(171) `TimeCell`(195) `DateCell`(230) `MsgCell`(253) |
| 监控表（`BaseMonitor` 派生） | `BaseMonitor`(266) `TickMonitor`(464) `LogMonitor`(491) `TradeMonitor`(507) `OrderMonitor`(530) `PositionMonitor`(573) `AccountMonitor`(595) `QuoteMonitor`(613) `ActiveOrderMonitor`(1132) |
| 交互控件 | `ConnectDialog`(656) `TradingWidget`(760) `ContractManager`(1153) `AboutDialog`(1262) `GlobalDialog`(1313) `WechatDialog`(1475) |
| 线程 | `WechatWorker(QThread)`(1399) |

`BaseMonitor` 的线程方案是本层最关键的一处设计：

```python
signal: QtCore.Signal = QtCore.Signal(Event)   # 类属性

def register_event(self):
    if self.event_type:
        self.signal.connect(self.process_event)          # 连接到本实例槽
        self.event_engine.register(self.event_type, self.signal.emit)  # 事件线程只 emit
```

事件线程调用 `signal.emit`，Qt 通过自动连接把槽调用排队到接收对象所在线程（即 Qt 主线程），`process_event` 因此在主线程执行。**这是把「事件线程」和「Qt 控件线程」隔开的唯一机制**，任何绕过它直接在 handler 里改控件的写法都会踩 Qt 线程限制。

`BaseMonitor` 还有三处共性能力：右键菜单（调整列宽 / 保存 CSV，`:313-325`）、列设置持久化（`save_setting`/`load_setting`）、排序开关（`sorting` 为真时插入行前后临时关闭排序，避免 Qt 排序抖动）。

`TradingWidget`（:760）是唯一的交易入口：`register_event`(:928) 订阅 `eTick.`，`process_tick_event`(:935) 刷新盘口与涨跌，`set_vt_symbol`(:979) 按合约拉取 `pricetick`/`size`/最小量，`send_order`(:1053) 组 `OrderRequest` 走 `MainEngine`，`cancel_all`(:1089) 批量撤单，`update_with_cell`(:1099) 响应外部双击。

### 8.4 K 线（`vnpy/chart`）

| 文件 | 关键符号 | 职责 |
|---|---|---|
| `base.py` | 颜色/字体/`PEN_WIDTH`/`BAR_WIDTH`/`to_int()` | 统一视觉常量 |
| `manager.py` | `BarManager` | 唯一数据源：`_bars` 按 datetime 排序；`_datetime_index_map` / `_index_datetime_map` 双向索引；价格/成交量区间**带缓存**，任何 `update_bar`/`update_history` 都会 `_clear_cache` |
| `axis.py` | `DatetimeAxis(pg.AxisItem)` | 把「bar 索引」映射成日期字符串；`spacing < 1` 时返回空串防重叠 |
| `item.py` | `ChartItem`(16) `CandleItem`(178) `VolumeItem`(288) | 每个 item 用 `QPicture` 预绘制，`paint` 按可视区 `_draw_item_picture(min_ix, max_ix)` 重绘 |
| `widget.py` | `ChartWidget`(25) `ChartCursor`(345) | 多 plot 纵向布局，`setXLink` 让所有 plot 共享 X 轴；`MIN_BAR_COUNT=100`；键盘 ←/→/↑/↓、滚轮缩放、鼠标十字光标联动 |

`ChartWidget` 的 API 是三步式：`add_plot(plot_name, ...)` → `add_item(item_class, item_name, plot_name)` → `update_history(bars)` / `update_bar(bar)`。`ChartWidget` **不订阅事件**，喂数据是调用方的责任（这也是它能被复用到任何策略图里的原因）。

---

## 九、研究层（L4 `vnpy/alpha`）

### 9.1 依赖与定位

`alpha` 的全部能力压在 `optional-dependencies.alpha`（polars / scipy / scikit-learn / lightgbm / torch / pyarrow）之上（E19）。核心安装 `pip install vnpy` **不会**带上这些，`import vnpy.alpha` 在缺 polars 时直接 `ImportError`（推断，未实机验证）。

它不是 App：`run.py` 里没有任何 alpha 的 `add_app`，alpha 是**库 + 研究环境**，通过 `AlphaLab` 直接操作文件系统。

### 9.2 AlphaLab：文件形态的「数据库」（`lab.py:26`）

```mermaid
graph TD
    LAB["AlphaLab(lab_path)"]
    LAB --> D["daily/<vt_symbol>.parquet"]
    LAB --> M["minute/<vt_symbol>.parquet"]
    LAB --> C["component/<成分股>"]
    LAB --> DS["dataset/<name>.pkl"]
    LAB --> MD["model/<name>.pkl"]
    LAB --> SG["signal/<name>.pkl"]
    LAB --> CT["contract.json"]
```

- 构造时自动创建全部目录（`__init__:44-56`）。
- `save_bar_data`(:58) 按 `bar.interval` 分派到 daily/minute，写 parquet，**已存在则读旧文件 concat 后覆盖**（不是 append 写文件，而是「读-合并-重写」，数据量大时是明显的性能瓶颈点）。
- `load_bar_data`(:103) / `load_bar_df`(:167) 读回为 `BarData` 列表或 `pl.DataFrame`。
- dataset / model / signal 全部用 **pickle**（`:410-503`）。pickle 意味着资产与类定义强绑定：改了 `AlphaDataset` 字段，旧 pkl 可能反序列化失败或行为异常。

### 9.3 AlphaDataset：表达式因子流水线（`dataset/template.py:31`）

```mermaid
graph LR
    A["原始 df (polars)"] --> B["prepare_data()<br/>表达式并行计算"]
    B --> C["result_df<br/>= df.with_columns(特征)"]
    C --> D["合并外部 feature_results"]
    D --> E["raw_df<br/>fill_null(nan) + 成分股过滤"]
    E --> F["process_data()"]
    F --> G["infer_df ← infer_processors"]
    F --> H["learn_df ← learn_processors<br/>(process_type=append 时先复制 infer_df)"]
```

- 三段切分用 `Segment` 枚举（`TRAIN=1 / VALID=2 / TEST=3`，`utility.py:286`）+ `data_periods` 字典。
- `prepare_data(filters, max_workers)`(:98) 用 `spawn` 进程池 `imap(calculate_feature, args)` 并行算所有表达式（含 `label`），结果用 `df.with_columns(results)` 拼回。
- `add_processor(task, processor)`(:89)：`task == "infer"` 进 `infer_processors`，否则进 `learn_processors`——这是「预测期与训练期用不同预处理」的实现位（例如预测期只能用截面标准化，不能用需要未来信息的时序标准化）。
- 内置 processor（`dataset/__init__.py` 导出 9 个）：`process_drop_na` `process_fill_na` `process_cs_norm` `process_robust_zscore_norm` `process_cs_rank_norm` `process_replace_inf` `process_ts_norm` `process_drop_feature` `process_cs_fill_na`。
- 因子评价：`show_feature_performance`(:218) / `show_signal_performance`(:276) 走 `factor_performance.py`（`prepare_factor_data` :87、`compute_factor_metrics` :164、`create_full_tear_sheet` :255），底层是 pandas + plotly 的 tear sheet（IC、分位收益、换手、IC 分布/QQ 等）。
- 表达式引擎：`register_functions(functions)`（`utility.py:17`）把自定义函数注册进 `DataProxy`，`calculate_by_expression`(:208) / `calculate_by_polars`(:264) 两种执行路径。

### 9.4 AlphaModel（`model/template.py`）

抽象只有两个方法：`fit(dataset)`、`predict(dataset, segment) -> np.ndarray`，`detail()` 默认返回 `None`。三个实现：

| 实现 | 文件 | 技术栈 |
|---|---|---|
| `LassoModel` | `models/lasso_model.py:17` | scikit-learn 线性 + L1 |
| `LgbModel` | `models/lgb_model.py:17` | LightGBM，`_prepare_data` 组 3 个 `lgb.Dataset` |
| `MlpModel` | `models/mlp_model.py:27` | PyTorch，含 `MlpNetwork`(404)、`AverageMeter`(374)、feature importance(:342) |

### 9.5 AlphaStrategy + BacktestingEngine（`strategy/`）

`AlphaStrategy`（`template.py`）是「目标仓位驱动」：`set_target(vt_symbol, target)` + `execute_trading(bars, price_add)`，内部 `cancel_all()` → 逐合约算 `diff = target - pos` → 按多空拆成 `cover/sell`（先平）与 `buy/short`（后开）四类指令。这是一个**先平后开、一次调仓清空未成交单**的模型，适合日频/低频，不适合高频挂单。

`BacktestingEngine`（`backtesting.py:26`）：

| 能力 | 位置 | 要点 |
|---|---|---|
| 参数 | `set_parameters`(:76) | `fill_price` 只接受 `open` / `vwap`（非法值直接 `ValueError`）；从 `contract.json` 取 `long_rate/short_rate/size/pricetick`，缺配置只 warning 不中断 |
| 加载数据 | `load_data`(:131) | 从 `AlphaLab` 逐合约读 bar，聚成 `dts` 时间片 |
| 回测主循环 | `run_backtesting`(:171) → `new_bars`(:607) → `cross_order`(:648) | 每根 bar 撮合、更新日终结果 |
| 结果 | `calculate_result`(:192) / `calculate_statistics`(:252) | `pl.DataFrame` 日频净值 + 统计字典 |
| 展示 | `show_chart`(:430) / `show_performance`(:466) | plotly；后者需 benchmark 合约 |
| 结算 | `ContractDailyResult`(841) / `PortfolioDailyResult`(918) | 逐合约 PnL → 组合 PnL，含手续费与滑点 |

---

## 十、RPC 层（L5 `vnpy/rpc`）

| 文件 | 内容 |
|---|---|
| `common.py` | `signal(SIGINT, SIG_DFL)`；`HEARTBEAT_TOPIC="heartbeat"`、`INTERVAL=10`、`TOLERANCE=30` |
| `server.py` | `RpcServer`：`REP` + `PUB` 两 socket；`run` 循环 `poll(1000)` → `check_heartbeat` → `recv_pyobj` → `try: func(*args) except Exception: 返回 traceback`；`publish` 先用 `pickle.dumps` 再 `send_multipart`（注释明确说明是为了避免「序列化失败留下半条消息」） |
| `client.py` | `RpcClient`：`REQ` + `SUB`；`__getattr__` 被 `@lru_cache(100)` 装饰，动态生成 `dorpc(*args, **kwargs)`，`timeout` 从 kwargs 弹出（默认 **30000ms**），超时抛 `RemoteException`；`subscribe_topic` 会自动补订 `heartbeat`（否则断开检测失效） |

协议细节：广播消息固定两帧 `[topic_bytes, pickle_payload]`，`len(frames) != 2` 直接丢弃。断开判定是「`poll(30s)` 拿不到任何消息」→ `on_disconnected()` 只 `print`。

安全边界：两端都用 `pickle` 反序列化，等价于「信任对端」。绑定地址不要暴露到不可信网络。

---

## 十一、`vnpy/` 全量文件索引

### 11.1 根与 `event`

| 路径 | 大小 | 职责 | 关键符号 |
|---|---|---|---|
| `vnpy/__init__.py` | 1.2KB | 许可证 + 版本号 | `__version__ = "4.5.0"` |
| `vnpy/event/__init__.py` | — | 导出 | `Event` `EventEngine` `EVENT_TIMER` |
| `vnpy/event/engine.py` | 4.5KB | 事件总线 | `Event`(16) `EventEngine`(35) `EVENT_TIMER`(13) |

### 11.2 `vnpy/trader`（内核）

| 路径 | 大小 | 职责 | 关键符号（行号） |
|---|---|---|---|
| `__init__.py` | 49B | 空壳 | 仅 docstring |
| `app.py` | 0.8KB | App 元数据接口 | `BaseApp`(14)，7 个类属性 |
| `constant.py` | 4.6KB | 全部枚举 | 9 个枚举（10–152） |
| `object.py` | 11KB | 数据对象 | 9 个 Data + 5 个 Request |
| `event.py` | 0.4KB | 事件类型常量 | 7 个带后缀 + `EVENT_LOG` |
| `gateway.py` | 8.1KB | 网关抽象 | `BaseGateway`(37)，10 抽象 + 8 回调 |
| `engine.py` | 29KB | 装配与内核引擎 | `BaseEngine`(63) `MainEngine`(89) `LogEngine`(338) `OmsEngine`(375) `EmailEngine`(623) `WechatEngine`(701) |
| `converter.py` | 16KB | 平今/锁仓/净仓换算 | `PositionHolding`(22) `OffsetConverter`(340) |
| `datafeed.py` | 2.2KB | 历史数据服务 | `BaseDatafeed`(14) `get_datafeed`(43)，全局 `datafeed`(40) |
| `database.py` | 3.9KB | 时序库抽象 | `DB_TZ`(18) `convert_tz`(21) `BaseDatabase`(56) `get_database`(143) |
| `setting.py` | 1KB | 全局配置 | `SETTINGS`(11) `SETTING_FILENAME`(42) |
| `logger.py` | 1.2KB | loguru 配置 | 模块级重配（36–59），导出 5 级 + `logger` |
| `utility.py` | 43KB | 路径/JSON/取整/Bar/指标 | `TRADER_DIR`(63) `BarGenerator`(173) `ArrayManager`(504) `virtual`(1298) |
| `optimize.py` | 9.1KB | 穷举 + 遗传优化 | `OptimizationSetting` `run_bf_optimization` `run_ga_optimization` `ga_evaluate` |
| `wechat.py` | 9.4KB | iLink 微信推送 | `Credentials`(47) `send_text`(57) `poll`(88) `request_qrcode`(125) `wait_for_login`(149) |

### 11.3 `vnpy/trader/locale` 与 `ui`

| 路径 | 大小 | 职责 | 关键符号 |
|---|---|---|---|
| `locale/__init__.py` | 0.3KB | gettext 翻译 | `translations`、`_`；`fallback=True` |
| `locale/build_hook.py` | 1.1KB | wheel 构建钩子：`vnpy.po → vnpy.mo` | `LocaleBuildHook.initialize` |
| `locale/vnpy.pot` | 12.3KB | 翻译模板 | 供 `generate_pot.bat` 更新 |
| `locale/en/LC_MESSAGES/vnpy.po` | 20.5KB | 英文翻译源 | 仓库内**没有** `vnpy.mo` |
| `locale/generate_pot.bat` / `generate_mo.bat` | 0.1KB | 本地生成脚本 | — |
| `ui/__init__.py` | 0.3KB | 导出 | `MainWindow` `QtCore/QtWidgets/QtGui/Qt` `create_qapp` |
| `ui/qt.py` | 4.4KB | QApplication 与异常窗口 | `create_qapp` `ExceptionWidget` |
| `ui/mainwindow.py` | 12.6KB | 主窗口/菜单/布局持久化 | `MainWindow`(40) |
| `ui/widget.py` | 65KB | 全部控件 | 25 个类（见 8.3） |
| `ui/ico/` | 11 个 .ico | 菜单与窗口图标 | `vnpy.ico` `connect.ico` 等 |

> 翻译的真实生效时机：仓库里只有 `.po` 与 `.pot`，`vnpy.mo` 由 `pyproject.toml` 的 `[tool.hatch.build.hooks.custom]` 在**构建 wheel 时**生成。源码直跑时 `gettext.translation(fallback=True)` 会拿到 `NullTranslations`，`_()` 等价于原样返回——也就是「源码树里看到的英文界面，是 PO 已经翻好、但没有 MO 可用时最常见的一种错觉」。

### 11.4 `vnpy/chart`、`vnpy/alpha`、`vnpy/rpc`

| 路径 | 大小 | 职责 | 关键符号 |
|---|---|---|---|
| `chart/__init__.py` | 0.2KB | 导出 | `ChartWidget` `CandleItem` `VolumeItem` |
| `chart/base.py` | 1.4KB | 视觉常量 | `UP_COLOR` `DOWN_COLOR` `CURSOR_COLOR` `to_int` |
| `chart/axis.py` | 1.4KB | 时间轴 | `DatetimeAxis` |
| `chart/manager.py` | 5.4KB | bar 存储与索引 | `BarManager` |
| `chart/item.py` | 10.6KB | 绘图项 | `ChartItem`(16) `CandleItem`(178) `VolumeItem`(288) |
| `chart/widget.py` | 18.1KB | 图表容器/光标 | `ChartWidget`(25) `ChartCursor`(345) |
| `alpha/__init__.py` | 0.5KB | 导出 9 个对象 | `AlphaDataset` `AlphaModel` `AlphaStrategy` `BacktestingEngine` `AlphaLab` … |
| `alpha/logger.py` | 0.3KB | 彩色终端日志 | 模块级重配 |
| `alpha/lab.py` | 16.9KB | 研究资产库 | `AlphaLab`(26) |
| `alpha/dataset/template.py` | 11.8KB | 数据集流水线 | `AlphaDataset`(31) `prepare_data`(98) `process_data`(175) |
| `alpha/dataset/utility.py` | 10.2KB | 表达式引擎 | `Segment`(286) `register_functions`(17) `DataProxy`(24) |
| `alpha/dataset/processor.py` | 6.3KB | 9 个预处理函数 | `process_cs_norm` 等 |
| `alpha/dataset/factor_performance.py` | 40.2KB | 因子评价与 tear sheet | `create_full_tear_sheet`(255) |
| `alpha/dataset/cs_function.py` `math_function.py` `ta_function.py` `ts_function.py` | 2.1 / 6.0 / 1.9 / 23.6KB | 截面/数学/技术/时序算子 | 供表达式注册 |
| `alpha/dataset/datasets/alpha_101.py` `alpha_158.py` | 20.6 / 5.7KB | 现成因子集 | 注册后可直接用于特征 |
| `alpha/model/template.py` | 0.8KB | 模型抽象 | `AlphaModel.fit/predict` |
| `alpha/model/models/lasso_model.py` `lgb_model.py` `mlp_model.py` | 3.7 / 4.0 / 17.5KB | 三个模型实现 | `LassoModel` `LgbModel` `MlpModel` |
| `alpha/strategy/template.py` | 7.3KB | 目标仓位策略 | `AlphaStrategy.execute_trading` |
| `alpha/strategy/backtesting.py` | 37.0KB | 组合回测 | `BacktestingEngine`(26) `ContractDailyResult`(841) `PortfolioDailyResult`(918) |
| `alpha/strategy/strategies/equity_demo_strategy.py` | 5.3KB | 示例策略 | 可直接替换的模板 |
| `rpc/__init__.py` | 0.2KB | 导出 | `RpcClient` `RpcServer` |
| `rpc/common.py` | 0.3KB | 心跳常量 | `HEARTBEAT_INTERVAL=10` `HEARTBEAT_TOLERANCE=30` |
| `rpc/client.py` | 5.5KB | 客户端 | `RpcClient` `RemoteException` |
| `rpc/server.py` | 4.6KB | 服务端 | `RpcServer` |

---

## 十二、责任闭合卡

> 只有跨函数/跨线程/带效果量词的结论才出卡。普通局部事实不占篇幅。

### 卡 A：事件处理器抛异常 → 事件消费线程终止

| 格 | 内容 |
|---|---|
| 对象/范围 | `EventEngine._run`（`vnpy/event/engine.py`） |
| 触发者 | 任一 handler（OMS、LogEngine、监控表、策略）抛出非 `queue.Empty` 异常 |
| 当前装配/开关 | `_run` 循环 `try: ... except Empty: pass`，**没有 `except Exception`**；`_process` 内也无 try/except |
| 实际执行者 | 异常逃出 `_run` → 交由 `threading.excepthook`；`create_qapp()` 已把它替换为「写 loguru CRITICAL + 调原生 hook + 弹 ExceptionWidget」 |
| 成功副作用与观察点 | 异常被**记录并可见**（日志 + 弹窗）；进程不退出；`_run_timer` 线程仍在跑 |
| 失败是否返回且被检查 | 否。`_run` 无返回值，线程静默结束 |
| 重试/重放来源 | 无。事件仍会被 `put` 进队列，但**不再有消费者** |
| 不能覆盖的对象 | 已入队未处理的事件；UI 表格的最终状态；策略侧对事件的后续依赖 |
| status | confirmed（代码路径与 hook 装配）；「队列持续增长」为 inferred |

推论：`BaseMonitor` 把 handler 换成 `signal.emit`，等于把「业务处理」搬到 Qt 主线程，从而**把 handler 异常从事件线程移到主线程**——事件线程因此更难死，但异常仍会让 UI 逻辑中断，只是表现不同。这是当前结构里最值得警惕的单点。

### 卡 B：数据服务缺失 → 返回空实现

| 格 | 内容 |
|---|---|
| 对象/范围 | `get_datafeed()`（`vnpy/trader/datafeed.py:43`） |
| 触发者 | 首次调用 `get_datafeed()`（如 DataManager App 查历史） |
| 当前装配/开关 | `SETTINGS["datafeed.name"]`，默认 `""` |
| 实际执行者 | 空 → `BaseDatafeed()`；非空 → `import_module("vnpy_"+name).Datafeed()` |
| 成功副作用与观察点 | 模块级全局 `datafeed` 缓存；无配置时 `print` 中文提示 |
| 失败是否返回且被检查 | 只捕 `ModuleNotFoundError`；返回 `[]` + `print`，**调用方通常不检查** |
| 重试/重放来源 | 无。单例缓存后不再读配置 |
| 不能覆盖的对象 | 已构造的 `BaseDatafeed` 不会因配置改变而升级；模块内其它异常（构造失败、依赖缺失引发的其它 `ImportError`）不被吞，会冒泡 |
| status | confirmed |

### 卡 C：数据库驱动缺失 → 自动换 SQLite

| 格 | 内容 |
|---|---|
| 对象/范围 | `get_database()`（`vnpy/trader/database.py:143`） |
| 触发者 | 首次调用（DataManager、`alpha` 落库等） |
| 当前装配/开关 | `SETTINGS["database.name"]`，默认 `"sqlite"` |
| 实际执行者 | `import_module("vnpy_"+name)`；`ModuleNotFoundError` → `import vnpy_sqlite` |
| 成功副作用与观察点 | 全局单例；打印「找不到数据库驱动X，使用默认的SQLite数据库」 |
| 失败是否返回且被检查 | 不返回失败，仅打印；`vnpy_sqlite` 也缺时异常上抛 |
| 重试/重放来源 | 无 |
| 不能覆盖的对象 | 「数据写到了哪个库」不会被校验：用户以为写 MySQL，实际可能写进了 `~/.vntrader/database.db` |
| status | confirmed（降级逻辑）；「用户无感知」为 inferred |

### 卡 D：通知「投递」不等于「送达」

| 格 | 内容 |
|---|---|
| 对象/范围 | `MainEngine.send_notification`(:187) → `EmailEngine` + `WechatEngine` |
| 触发者 | 策略/App 主动调用 |
| 当前装配/开关 | 邮件：首次发送才启线程；微信：需已绑定 `wechat_setting.json`，否则 `creds` 为空即不启动 |
| 实际执行者 | 邮件：`SMTP_SSL` 同步发；微信：独立线程 + `send_interval=60s` 限流 |
| 成功副作用与观察点 | 入队即返回，无「已送达」回执 |
| 失败是否返回且被检查 | 邮件失败只 `write_log`，**不重试、不返回错误**；微信失败依 `WeixinError` 分支处理，同样无重试 |
| 重试/重放来源 | 无（队列丢弃或 `pending_msgs` 暂存，进程退出即丢） |
| 不能覆盖的对象 | 「用户已看到消息」；跨进程/跨通道一致性 |
| status | confirmed（无回执）；邮件送达可靠性 unknown（依赖外部 SMTP） |

### 卡 E：`vnpy.alpha` 的可用性受可选依赖约束

| 格 | 内容 |
|---|---|
| 对象/范围 | `import vnpy.alpha` 及其 6 个模块族 |
| 触发者 | 研究者显式导入 |
| 当前装配/开关 | 核心依赖不含 polars/torch；仅在 `alpha` extra 中声明 |
| 实际执行者 | 无运行时开关，纯靠安装结果 |
| 成功副作用与观察点 | 装上则全量可用（含 plotly 报告、torch 训练） |
| 失败是否返回且被检查 | 缺包 → `ModuleNotFoundError`/`ImportError`，无框架级兜底 |
| 重试/重放来源 | 不适用 |
| 不能覆盖的对象 | `run.py` 的实盘链路完全不依赖 alpha，二者可独立部署 |
| status | confirmed（依赖声明）／运行未验证 |

---

## 十三、会改变结论的未知项与最小验证动作

| 未知项 | 为什么重要 | 最小验证 |
|---|---|---|
| 处理器异常后线程是否真的死亡 | 决定「卡 A」在生产中的实际影响面 | `python -c` 构造 `EventEngine`，注册一个 `raise` 的 handler，投递 2 个事件，观察第 2 个是否被处理 |
| `EventEngine.put/register` 无锁的实际一致性 | 并发注册 + 投递时 `defaultdict(list)` 是否会出现「漏处理」 | 多线程压测 handlers 增删与事件计数对账 |
| `wechat` / `email` 的真实送达 | 卡 D 的业务影响 | 用测试邮箱与已绑定微信各发一条，核对到达 |
| `vnpy_sqlite` 是否随环境安装 | 决定 `get_database()` 是否会直接抛异常 | `python -c "import vnpy_sqlite"` |
| `ArrayManager` 全部指标可用性 | 依赖 ta-lib 的编译版 | 逐个调用 36 组指标的冒烟脚本 |
| `alpha` 三个模型的可训练性 | torch/lightgbm 版本敏感 | 用 `alpha_101` 小样本跑 `fit/predict` |
| 图表在真实 tick 频率下的性能 | `BarManager` 每次 `update_bar` 清空范围缓存 | 1 万根 bar 连续 `update_bar` 计时 |

本机未做实机运行验证：`run.py` 依赖 `vnpy_ctp`、`vnpy_ctastrategy`、`vnpy_ctabacktester`、`vnpy_datamanager` 等外部包，且 `vnpy_upstream` 目录不在本轮可写范围内，只做了静态阅读。

---

## 十四、与 `myvnpy`（4.3.0 fork）的差异提示

上一份 `myvnpy-架构梳理.md` 的结论不能直接搬到本仓库，已确认的差异：

| 维度 | myvnpy（旧结论） | vnpy_upstream 4.5.0（本次） |
|---|---|---|
| 版本 | 4.3.0 | **4.5.0** |
| 内置引擎 | 3 个（Log/Oms/Email） | **4 个**（新增 `WechatEngine`，iLink 扫码推送） |
| `datafeed.name` 默认值 | `"lixinger"` | **空字符串**（未配置即空实现） |
| `vnpy/alpha` | 模板骨架，未装配 | **完整实现**：`AlphaLab`、101/158 因子集、3 个模型、组合回测、plotly tear sheet |
| UI 异常处理 | — | `create_qapp` 装 `sys.excepthook` + `threading.excepthook` 双钩子 |
| 回测撮合价 | — | `BacktestingEngine.fill_price` 支持 `open` / `vwap` |

---

## 十五、变更记录

| 日期 | 变更 |
|---|---|
| 2026-11-26 | 首次生成：基于 `master@c6e231ca` 只读调查，覆盖 `vnpy/` 全量文件；证据矩阵 22 条，责任闭合卡 5 张 |
