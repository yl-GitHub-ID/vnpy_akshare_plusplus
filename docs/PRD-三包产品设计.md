# PRD：akshare 指数数据三包产品设计（数据源 / 存储 / 界面）

## 0. 文档控制

| 项 | 内容 |
|---|---|
| 文档类型 | 产品需求文档（PRD），面向后续插件开发 |
| 版本 | v1.0 |
| 日期 | 2026-11-26 |
| 上游依据 | 《修改计划书》v2.14、《vnpy 4.5.0 架构梳理（vnpy_upstream）》 |
| 适用环境 | vnpy 4.5.0 + Python 3.13.9；测试解释器 `vnpy_upstream\.venv\Scripts\python.exe` |
| 状态 | **已归档（2026-11-26）**：DR-P02 定为「本期不做指数档案」，A–D 阶段与 P3 卡组整体转入 backlog；本文档作为下期重启的契约基线保留 |

### 0.1 术语

| 术语 | 含义 |
|---|---|
| P1 / 数据源包 | `vnpy_akshare_plusplus`，符合 vnpy `BaseDatafeed` 契约的数据源插件 |
| P2 / 存储包 | `vnpy_akshare_index`，指数档案的持久化库（**不是** vnpy 的 database 插件） |
| P3 / 界面包 | `vnpy_akshare_index_app`，符合 vnpy `BaseApp` 契约的 App 插件 |
| 指数档案 | 指数代码、名称、发布机构、分类、样本数等主数据，非 K 线行情 |
| 装配方 | 最终把 P1/P2/P3 接起来的那一层：P3 的 Engine，或用户的脚本 |

## 1. 背景与要解决的问题

### 1.1 现状

插件的指数能力目前由三部分挤在一个 404 行的 datafeed 模块里：抓取（akshare 调用）、落库（`models.py` 自建 sqlite 连接）、查询（返回 Peewee 的 `__data__`）。

三个阶段评审已经确认的缺陷与风险：

| 编号 | 问题 | 出处 |
|---|---|---|
| C7 | 自定义表自建连接，与 `vnpy_sqlite` 各持一条连接指向 **同一个** `database.db` | `models.py:10-12` |
| R-03 | SQLite 同文件并发写 → `database is locked`，两边都无跨连接重试约定 | 修改计划书 §11 |
| C5 | 指数分类硬编码「宽基」 | `akshare_plusplus_datafeed.py:92` |
| C6 | 查询返回 `row.__dict__["__data__"]`，不可 JSON 序列化 | `akshare_plusplus_datafeed.py:185` |
| C4 | 指数只采档案，行情查询不支持指数标的 | `akshare_plusplus_datafeed.py:26-44` |
| — | 表创建挂在 `Datafeed.init()` 生命周期上，未 init 则表不存在，查询静默返回 `[]` | `:203-219` |

### 1.2 已确认的架构事实（作为设计约束）

1. `BaseDatafeed` 只有 3 个方法：`init` / `query_bar_history` / `query_tick_history`（`vnpy/trader/datafeed.py:19/25/32`）。**指数档案不在契约内**。
2. `BaseDatabase` 的 8 个方法只围绕 bar/tick，**无法表达任意主数据表**（`vnpy/trader/database.py:56`）。
3. `Exchange` 枚举**没有 `CSI` / `SW`**（`vnpy/trader/constant.py`），所以不能借 bar 表存指数。
4. `MainEngine.add_app(app_class)` 直接实例化，widget 通过 `app.app_module` + `widget_name` 加载；`BaseApp` 需要 7 个类属性。
5. 官方范式为「数据源取数 → 数据库存库 → App 编排」：`vnpy_datamanager/engine.py:213/216`。

### 1.3 一句话结论

**拆成三个包是可行的，但必须按“能力分层”而不是“模块搬家”来拆**：P1 只产出数据、P2 只负责落库、P3 只负责编排与展示；三者不共享 sqlite 文件，P1 与 P2 互不依赖。

## 2. 目标与非目标

### 2.1 目标

| 编号 | 目标 | 衡量 |
|---|---|---|
| G-01 | 指数档案有唯一的落库路径，且与 K 线库物理隔离 | 库文件不同路径；C7 关闭 |
| G-02 | 数据源包回归 vnpy 契约，不持有写连接 | P1 的 import 链中无 peewee、无 sqlite 连接创建 |
| G-03 | 指数档案可被第三方代码查询（不依赖 GUI） | P2 的 API 可 `json.dumps` 全部结果 |
| G-04 | 界面与数据解耦，GUI 崩溃不影响数据源 | P3 卸载后 P1/P2 仍可独立工作 |
| G-05 | 三个包可独立安装、独立测试、独立升版 | 三个 `pip install -e` 各自成功；`pip check` 通过 |

### 2.2 非目标（明确不做）

1. **不实现 `BaseDatabase` 子类**。P2 不是 database 插件，`SETTINGS["database.name"]` 切不到它，README 必须写明。
2. **不改 `vnpy_upstream`**（含 `.venv` 内包源码），不为 `Exchange` 增补 `CSI/SW`。
3. **不做指数行情 K 线**（FR-09 范围内仍只做档案；行情支持取决于 DR-01/DR-04）。
4. **不做实时行情 Gateway、不做交易接口、不做 PyQt 以外的界面框架**。
5. **不做跨库 join**。指数档案与 K 线分库，禁止在 SQL 层关联。
6. **不做云端同步、不做多用户并发写**。

## 3. 干系人与职责

| 角色 | 人 | 职责 |
|---|---|---|
| 产品/验收 | 用户（YangLei） | 拍板 DR-P01～P03、验收 SM 与 E2E |
| 开发 | 用户 + AI | 三包实现、测试、文档 |
| 环境责任人 | 用户 | `.venv` 依赖变更、editable 安装、T2 基线 |
| 架构评审 | 本 PRD §6 | 契约变更前的复核 |

## 4. 产品结构与依赖

```mermaid
graph TD
    P3["P3 vnpy_akshare_index_app<br/>BaseApp / Engine / Widget"]
    P1["P1 vnpy_akshare_plusplus<br/>BaseDatafeed（3 方法）+ 指数抓取 API"]
    P2["P2 vnpy_akshare_index<br/>IndexStore（peewee + 独立 sqlite）"]
    AK["akshare / pandas"]
    PY["peewee"]
    VN["vnpy 4.5.0"]

    P3 --> P1
    P3 --> P2
    P1 --> AK
    P1 --> VN
    P2 --> PY
    P2 --> VN
```

**依赖规则（硬约束）**

| 规则 | 内容 | 违反后果 |
|---|---|---|
| D-01 | P1 **不得**依赖 P2，也不得 import 任何数据库模块 | 契约被污染，回到 C7 |
| D-02 | P2 **不得**依赖 akshare / pandas | 存储层被网络 I/O 绑死，无法离线测试 |
| D-03 | P3 可依赖 P1、P2，反向不允许 | 循环依赖，安装顺序失控 |
| D-04 | 三者都只依赖 vnpy 4.5.x，不依赖第三方 UI 库 | 版本漂移 |

## 5. 功能需求

### 5.1 P1：数据源包（`vnpy_akshare_plusplus`）

| 编号 | 需求 | 优先级 | 验收判据 |
|---|---|---|---|
| FR-P1-01 | 实现 `BaseDatafeed` 三方法，行为与现版一致（除指数 API 外） | Must | 查询平安银行日线返回 `BarData` 列表；`query_tick_history` 返回 `[]` 并打印原因 |
| FR-P1-02 | 提供指数档案抓取 API，**只产出数据、不写入任何存储** | Must | `fetch_index_meta()` 返回 `list[dict]`，调用后 `~/.vntrader` 下无新文件、无 mtime 变化 |
| FR-P1-03 | 抓取 API 覆盖三来源：中证（csi）、申万（sw）、全球（global） | Must | 三来源各返回 ≥1 条，且每条含 §7 字段 |
| FR-P1-04 | 抓取过程限流与失败重试（每来源间隔 0.3s、单来源失败重试 1 次） | Should | 日志可见 sleep 与重试记录；连续两次失败后放弃并返回已成功部分 |
| FR-P1-05 | 移除 `sync_index_meta()` / `query_index_meta()` | Must | 包内 `grep` 无这两个方法的定义；`__init__` 仅导出 `Datafeed` |
| FR-P1-06 | 抓取结果做字段归一化（列名 → §7 字段 dict），不暴露 akshare 原始列名 | Must | 返回的 dict 键集合固定，与 akshare 版本无关 |

**接口契约**

```python
class Datafeed(BaseDatafeed):
    def init(self, output: Callable = print) -> bool: ...
    def query_bar_history(self, req: HistoryRequest, output: Callable = print) -> list[BarData]: ...
    def query_tick_history(self, req: HistoryRequest, output: Callable = print) -> list[TickData]: ...
    def fetch_index_meta(self, sources: tuple[str, ...] = ("csi", "sw", "global"),
                         output: Callable = print) -> list[dict]: ...
```

### 5.2 P2：存储包（`vnpy_akshare_index`）

| 编号 | 需求 | 优先级 | 验收判据 |
|---|---|---|---|
| FR-P2-01 | 独立库文件，路径默认 `get_file_path("akshare_index.db")`，可由构造参数覆盖 | Must | 默认路径 ≠ `database.db`；`abspath` 打印可见 |
| FR-P2-02 | 显式建表 `ensure_tables()`，**导入不建表、不连接** | Must | `import vnpy_akshare_index` 后目标文件不存在；调用 `ensure_tables()` 后表存在 |
| FR-P2-03 | `save_index_meta(rows, source)` 幂等：以 `vt_symbol` 唯一键 upsert | Must | 同一批数据连存两次，`count()` 不变 |
| FR-P2-04 | `query_index_meta(vt_symbol=None, category=None, limit=None)` 返回**纯 dict** | Must | `json.dumps(结果)` 成功；无 `__data__` |
| FR-P2-05 | `count(source=None)` 与 `export(fmt, path)`（json / csv） | Should | 导出文件行数 = `count()` |
| FR-P2-06 | 所有写入时间为 **naive 本地时间**，与 vnpy 的 `convert_tz` 口径一致 | Must | 插入后读回的时间无 tzinfo；与 `datetime.now()` 差值 < 1s |
| FR-P2-07 | 不依赖 akshare / pandas；`source` 字段由调用方传入 | Must | `pip show` 的 Requires 不含 akshare/pandas |

**接口契约**

```python
@dataclass
class SaveResult:
    inserted: int
    updated: int
    skipped: int
    failed: int

class IndexStore:
    def __init__(self, db_path: str | Path | None = None) -> None: ...
    def ensure_tables(self) -> None: ...
    def save_index_meta(self, rows: list[dict], source: str) -> SaveResult: ...
    def query_index_meta(self, vt_symbol: str | None = None,
                         category: str | None = None,
                         limit: int | None = None) -> list[dict]: ...
    def count(self, source: str | None = None) -> int: ...
    def export(self, fmt: Literal["json", "csv"], path: str | Path) -> Path: ...
```

### 5.3 P3：界面包（`vnpy_akshare_index_app`）

| 编号 | 需求 | 优先级 | 验收判据 |
|---|---|---|---|
| FR-P3-01 | `IndexApp(BaseApp)` 七属性齐备，可被 `main_engine.add_app()` 加载 | Must | 启动 VN Trader 后菜单出现「指数档案」 |
| FR-P3-02 | 引擎持有 `IndexStore` 与 `Datafeed`，负责编排 fetch → save | Must | 点同步后 `IndexStore.count()` 增加 |
| FR-P3-03 | 表格展示：代码、简称、来源、分类、样本数、更新时间 | Must | 列与 §7 字段对应 |
| FR-P3-04 | 同步在后台线程执行，UI 不冻结，进度可取消 | Must | 同步期间拖动窗口无卡顿；重复点击被禁用 |
| FR-P3-05 | 过滤查询：按 `vt_symbol`、`category` | Should | 输入后表格即时收敛 |
| FR-P3-06 | 导出 CSV / JSON 到用户选择路径 | Should | 文件存在且行数匹配 |
| FR-P3-07 | 数据源或存储缺失时给出可读错误，不静默 | Must | 卸载 P2 后启动，界面提示「未安装存储包」而非空白 |

**BaseApp 契约**

```python
class IndexApp(BaseApp):
    app_name = "IndexManager"
    app_module = "vnpy_akshare_index_app.ui"
    app_path = Path(__file__).parent / "ui"
    display_name = "指数档案"
    engine_class = IndexEngine
    widget_name = "IndexWidget"
    icon_name = "index.ico"
```

## 6. 接口契约与变更管理

| 契约 | 归属 | 变更规则 |
|---|---|---|
| `BaseDatafeed` 三方法签名 | vnpy 上游 | 不可改 |
| `Datafeed.fetch_index_meta()` | P1 | 参数新增需兼容默认值；返回键集合变更视为破坏性 |
| `IndexStore` 六方法 | P2 | 破坏性变更需主版本号+1 |
| §7 字段集合 | P2 | 新增字段可，删除/重命名不可（视为破坏性） |
| `BaseApp` 七属性 | vnpy 上游 | 不可缺项 |

**破坏性变更登记**：P1 移除 `sync_index_meta` / `query_index_meta` 属于破坏性变更。因三包尚未对外发布（本期仅本地打包验证），按内部版本处理：P1 版本 `1.0.0 → 1.1.0`，release notes 首行标注 `BREAKING`。

## 7. 数据模型（指数档案）

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `symbol` | TEXT | NOT NULL | 纯代码，如 `000300` |
| `exchange_prefix` | TEXT | NOT NULL | `csi` / `sw` / `global` |
| `vt_symbol` | TEXT | NOT NULL, UNIQUE | `000300.csi` |
| `index_name` | TEXT | NOT NULL | 全称 |
| `short_name` | TEXT | NOT NULL | 简称 |
| `publisher` | TEXT | NULL | 发布机构 |
| `list_date` | DATETIME | NULL | 上市日期（naive 本地时间） |
| `category` | TEXT | NULL | 宽基 / 行业 / 主题 / 风格 / 全球 / 商品 |
| `sample_count` | INTEGER | NULL | 样本数 |
| `pe_ttm` / `pb` | REAL | NULL | 估值（可选） |
| `remark` | TEXT | NULL | 备注 |
| `source` | TEXT | NOT NULL | 采集来源标识，由 P2 接收参数写入 |
| `update_time` | DATETIME | NOT NULL | 最后写入时间（naive 本地时间） |

**索引**：`UNIQUE(vt_symbol)`；普通索引 `(symbol, exchange_prefix)`。

**存储参数**：`journal_mode=wal`、`busy_timeout=5000`、单进程单写者（同步流程串行）。

## 8. 非功能需求

| 编号 | 类别 | 要求 | 验证 |
|---|---|---|---|
| NFR-P1-01 | 依赖洁净 | P1 的 import 链不含 `peewee`、不含 sqlite 连接创建 | `python -c "import vnpy_akshare_plusplus"` 后无新 `*.db`；`pip show` 无 peewee |
| NFR-P1-02 | 兼容 | 只承诺 vnpy 4.5.x + CPython 3.13.9 | `pip show` 的 Requires 与 README 矩阵一致 |
| NFR-P2-01 | 可靠性 | 重复同步幂等；单条失败不中断整批 | 故意塞重复 `vt_symbol`，`SaveResult` 计数正确 |
| NFR-P2-02 | 隔离 | 库文件与 `database.db` 物理分离，不与 `vnpy_sqlite` 共享 | 路径断言 + 同步期间 `database.db` mtime 不变 |
| NFR-P2-03 | 可测性 | 全部测试可离线执行（不联网） | 测试用固定 DataFrame 夹具 |
| NFR-P3-01 | 响应 | 同步期间 UI 线程不阻塞 >200ms | 手动操作观察 |
| NFR-P3-02 | 降级 | 任一依赖缺失给出可读提示，不抛裸异常到 UI | 卸载依赖后启动 |
| NFR-X-01 | 可安装 | 三包各自 `pip install -e .` 成功，`pip check` 通过 | 终端输出 |
| NFR-X-02 | 可追溯 | 每次 T2 快照新增包仅限三包及其声明依赖 | `env_diff.py` 退出码 0 |
| NFR-X-03 | 不越界 | 任何包都不修改 `vnpy_upstream/**` | `git -C vnpy_upstream status` 干净 |

## 9. 架构决策记录（ADR）

| 编号 | 决策 | 状态 | 理由 |
|---|---|---|---|
| ADR-P1 | 拆三个独立发布包，而非单包多模块 | 待决策 DR-P01 | 隔离彻底、可独立升版；代价是安装与测试 ×3 |
| ADR-P2 | 指数档案独立库文件，不与 `database.db` 同文件 | Accepted | 消除 C7/R-03；不依赖上游私有 `db` 对象 |
| ADR-P3 | P2 不实现 `BaseDatabase` | Accepted | 8 个方法装不下主数据；`Exchange` 无 CSI/SW，无法借 bar 表；强实现会误导 `database.name` 可切换 |
| ADR-P4 | P1 移除指数 API，改为纯 fetch | Accepted | Datafeed 不持有写连接（D-01）；破坏性变更按内部版本处理 |
| ADR-P5 | P3 同步走后台线程，不用 `QThread` 之外机制 | Accepted | 与 vnpy App 生态一致，避免引入新依赖 |
| ADR-P6 | 版本锁步：1.x 系列主版本同步 | Accepted | 三包互为契约，主版本错位会导致接口不匹配 |

## 10. 发布与版本策略

| 项 | 规则 |
|---|---|
| 版本 | 三包主版本锁步（1.x）；补丁独立 |
| 依赖声明 | P3 声明 `vnpy_akshare_plusplus>=1.1,<1.2`、`vnpy_akshare_index>=1.0,<1.1` |
| 安装顺序 | P2 → P1 → P3；P1 不依赖 P2，可单独装 |
| editable | 三个目录各自 `pip install -e . --no-deps` |
| 打包验证 | `python -m build` 产出 wheel，`pip install <wheel>` 到临时 venv 验证（不影响宿主） |
| T2 基线 | 三包装齐后采集一次；`plugin` 段扩展为三行（见修改计划书 §16.8 待改） |

## 11. 验收与 DoD

### 11.1 单包 DoD

| 包 | DoD |
|---|---|
| P1 | `import` 冒烟通过；三方法行为与旧版一致（指数 API 除外）；`fetch_index_meta` 三来源可返回；无 sqlite 文件产生；`ruff check` 通过 |
| P2 | 可离线跑全部单测（建表、upsert 幂等、查询可序列化、时区 naive、导出）；库文件路径与 `database.db` 不同；`ruff check` 通过 |
| P3 | `add_app` 后可加载；同步/过滤/导出可用；依赖缺失有提示；`ruff check` 通过 |

### 11.2 集成 E2E（必须人工执行）

```powershell
# 1) 三包均可见
python -c "import vnpy_akshare_plusplus, vnpy_akshare_index, vnpy_akshare_index_app; print('ok')"
# 2) 存储层独立可跑
python -c "from vnpy_akshare_index import IndexStore; s=IndexStore(); s.ensure_tables(); print(s.count())"
# 3) 抓取不落盘（执行前后比对 mtime）
python -c "from vnpy_akshare_plusplus import Datafeed; f=Datafeed(); print(len(f.fetch_index_meta()))"
# 4) 端到端：抓取 → 落库 → 查询
python -c "from vnpy_akshare_plusplus import Datafeed; from vnpy_akshare_index import IndexStore; \
rows=Datafeed().fetch_index_meta(); s=IndexStore(); s.ensure_tables(); r=s.save_index_meta(rows,'csi'); print(r, s.count())"
# 5) GUI：VN Trader 启动 → 菜单「指数档案」→ 点同步 → 表格出现数据
```

### 11.3 集成验收判据

| 判据 | 阈值 |
|---|---|
| 同步条数 | 三来源合计 ≥ 1000（中证 + 申万 + 全球，实测下限） |
| 二次同步 | `count()` 不增加，`SaveResult.inserted=0` |
| 查询 | `json.dumps(query_index_meta())` 成功，UTF-8 中文不失真 |
| 隔离 | 同步全程 `~/.vntrader/database.db` 的 mtime 不变 |
| 依赖 | `pip check` 无冲突；`env_diff.py` 退出码 0 |

## 12. 风险

| 编号 | 风险 | 概率/影响 | 触发信号 | 处置 |
|---|---|---|---|---|
| R-P1 | 三个仓库版本漂移，P3 引用旧 P1 接口 | 中/高 | 启动报 `AttributeError: fetch_index_meta` | 锁步升版 + P3 声明版本区间 |
| R-P2 | 用户只装 P1，以为有指数能力 | 高/中 | 报告「fetch 有了但查不到」 | README 首屏写「指数能力需 P2+P3」 |
| R-P3 | akshare 接口字段漂移导致归一化失败 | 中/中 | `fetch_index_meta` 抛 KeyError | FR-P1-06 固定键映射 + 缺列返回 `None` 不抛 |
| R-P4 | 三包同时 editable，`__pycache__`/路径混淆 | 低/低 | import 到旧副本 | 统一 `src` 布局 + 安装后打印 `__file__` |
| R-P5 | GUI 同步阻塞主线程 | 中/中 | 界面假死 | FR-P3-04 后台线程 + 禁用重复点击 |
| R-P6 | 指数库文件被误当 K 线库备份/覆盖 | 低/高 | `database.db` 被替换 | 文件名区分 + README 警告 + 校验表名 |

## 13. 交付阶段

| 阶段 | 内容 | 前置 | 卡数（预估） |
|---|---|---|---|
| A | P2 存储包：骨架、schema、ensure_tables、save/query、单测 | DR-P02 决定“做指数” | 4 |
| B | P1 改造：删指数 API、加 `fetch_index_meta`、字段归一化 | A 完成（P2 接口冻结） | 3 |
| C | P3 界面：App 骨架、表格、同步线程、过滤、导出 | B 完成 | 4 |
| D | 集成 E2E + 三包 README + T2 基线 | C 完成 | 2 |

> 卡编号与现有《修改计划书》§15 的映射在计划书 v2.15 中同步：原 TC-02-7/TC-02-8 由“拆分模块”改为“移出存储层”，原 TC-03-1/03-6/03-7 挂到 P2，新增 P3 卡组。

## 14. 待决策

| 编号 | 决策点 | 选项 | 推荐 |
|---|---|---|---|
| DR-P01 | 仓库形态 | ① 三独立仓库 ② 单仓库三 `pyproject`（`packages/` 布局） ③ 单仓库多模块暂不拆包 | ①（P1 已落地且 editable 安装，单列最省改动） |
| DR-P02 | 本期是否做指数档案 | 做 / 不做（继承修改计划书 DR-01） | **已决：不做（2026-11-26）**。修改计划书 v2.15 据此删除 `models.py`/`IndexMetaCollector` 与 4 张卡；本 PRD 全部功能转入 backlog |
| DR-P03 | P3 是否与 P1 同批交付 | 同批 / 延后到 P1 稳定 | 延后：界面依赖 P1/P2 接口冻结，早做易返工 |

## 15. 追溯矩阵

| PRD 需求 | 解决的既有缺陷/风险 | 对应计划书条目 |
|---|---|---|
| G-01 / FR-P2-01 | C7、R-03 | ADR-03 改写、TC-02-7 |
| FR-P1-05 / ADR-P4 | C4 之外的耦合、表创建挂 init | TC-02-6、TC-02-8 |
| FR-P2-04 | C6 | TC-03-7 |
| FR-P2-06 | 时区口径不一致（推断项） | 新增 |
| FR-P3-xx | 无 GUI 入口（缺失能力） | 新增卡组 |
| NFR-X-02 | R-01/R-06 回归监测 | §16 T2 / TC-02-9 |
