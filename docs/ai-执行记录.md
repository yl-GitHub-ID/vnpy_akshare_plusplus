# AI 协作执行记录（append-only）

> 依据《修改计划书》§15.6：每张卡执行完追加一条，只增不改。状态与证据同一条记录。

## TC-00-1 提交当前全部源码形成基线

- 完成日期：2026-11-26
- 执行人：用户
- 验收判据：`git status` 干净；`git log -1` 可见提交

### 验收

```powershell
git -C C:\Users\yanglei\PycharmProjects\vnpy_akshare_plusplus status --porcelain=v1 -b
# ## feature/refactor-datafeed  （无变更项，工作区干净）

git -C C:\Users\yanglei\PycharmProjects\vnpy_akshare_plusplus log --oneline -2
# 0545fbe feat: add vnpy_akshare_plusplus datafeed plugin
# a7aef4a Initial commit
```

### 判据核对

- [x] `git status` 干净 → 无输出变更项
- [x] `git log -1` 可见提交 → `0545fbe`

### 备注

- 已跟踪文件 9 个，含 `docs/修改计划书.md`；`plan.md` 不在跟踪清单内（基线提交前已移除）。
- `main` 相对 `origin/main` 领先 1 条（基线提交尚未推送），不影响本卡判据。

## TC-00-2 打基线 tag 并建开发分支

- 完成日期：2026-11-26
- 执行人：用户
- 验收判据：`git tag -l v1.0.0-baseline` 有输出；分支 `feature/refactor-datafeed` 存在

### 验收

```powershell
git -C ... tag -l
# v1.0.0-baseline

git -C ... rev-parse 'v1.0.0-baseline^{}'
# 0545fbe564d38f588a379f309d693211362dcfe1

git -C ... branch -vv
# * feature/refactor-datafeed 0545fbe feat: add vnpy_akshare_plusplus datafeed plugin
#   main                      0545fbe [origin/main: ahead 1] feat: add vnpy_akshare_plusplus datafeed plugin
```

### 判据核对

- [x] tag 存在 → `v1.0.0-baseline`
- [x] tag 指向基线提交 → `0545fbe`
- [x] 开发分支存在且为当前分支 → `feature/refactor-datafeed`

### 遗留

- 基线提交未推送远程（`main` ahead 1）。建议在阶段 2 开始前 `git push origin main` 与 `git push -u origin feature/refactor-datafeed`，避免后续 PR 基线不一致。

## TC-00-3 环境基线快照（⛔ 阻塞，脚本已落地未验证）

- 日期：2026-11-26
- 执行人：AI 落地脚本；执行受阻，待用户处置 R-08 后重跑
- 状态：**未通过验收**，不得视为已完成

### 已交付

```text
scripts/env_snapshot.py   收集解释器元数据 / 包版本 / plugin 段，输出 JSON + freeze
scripts/env_diff.py       基线 vs 现状的分级比对，退出码 0 通过 / 1 阻断
scripts/run_env.ps1       钉死 .venv 解释器，可从任意 cwd 调用
```

### 验收（失败）

```powershell
& "...\vnpy_akshare_plusplus\scripts\run_env.ps1" snapshot
# Unable to create process using
#   '"C:\...\vnpy_upstream\.venv\Scripts\python.exe" ...\scripts\env_snapshot.py':
#   The requested operation requires elevation.
# EXIT=101
```

### 定位过程

```text
1. venv\Scripts\python.exe -V          → requires elevation（失败）
2. 基础解释器 Python313\python.exe -V  → 无输出、EXIT=0（同样未真正执行）
3. __COMPAT_LAYER='' 覆盖             → 无效，仍报 requires elevation
4. 注册表检查
   HKCU\Software\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\Layers
   C:\Users\yanglei\AppData\Local\Programs\Python\Python313\python.exe = "~ RUNASADMIN"
```

根因：Python 解释器被设置 RUNASADMIN 兼容层，任何通过 venv 启动器的调用都要求提权。

### 解除方式（待用户选择）

```powershell
# 方案A：删除兼容层（可逆）
reg delete "HKCU\Software\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\Layers" `
  /v "C:\Users\yanglei\AppData\Local\Programs\Python\Python313\python.exe" /f

# 回退（如需恢复原状）
reg add "HKCU\Software\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\Layers" `
  /v "C:\Users\yanglei\AppData\Local\Programs\Python\Python313\python.exe" `
  /t REG_SZ /d "~ RUNASADMIN" /f
```

方案B：保留兼容层，改为人工在 UAC 提权窗口里执行同样命令。

### 重跑步骤（解除后）

```powershell
& "C:\Users\yanglei\PycharmProjects\vnpy_akshare_plusplus\scripts\run_env.ps1" snapshot
& "C:\Users\yanglei\PycharmProjects\vnpy_akshare_plusplus\scripts\run_env.ps1" diff   # 必须零差异、退出码 0
```

## TC-00-3 复核：快照已生成，但时间点错位（实为 T1，非 T0）

- 复核日期：2026-11-26
- 执行人：用户（手动提权执行）
- 复核人：AI
- 状态结论：**◐ 进行中**。快照产物合格，但 T0 语义丢失，且自比对尚未执行。

### 产物

| 文件 | 大小 | 生成时间 |
|---|---|---|
| `docs/env-baseline.json` | 2472 B | 14:19:23 |
| `docs/env-freeze-baseline.txt` | 1147 B（61 行） | 14:19:26 |

### 元数据核对

```text
python.version   = 3.13.9            ✅ 与 pyvenv.cfg 一致
python.executable= ...vnpy_upstream\.venv\Scripts\python.exe  ✅ 与 §9.1 一致
venv_prefix      = ...vnpy_upstream\.venv                     ✅
pip.version      = 25.2
pip.check        = ok（"No broken requirements found."）        ✅
packages         = 62（JSON） / 61（freeze，差 1 项为 pip 自身）  ✅
plugin.installed = false                                       ✅ T1 时点属预期
plugin.import_ok = null                                        ✅ 未安装故不判定
```

### 判据核对（TC-00-3）

| 判据 | 结果 |
|---|---|
| 从任意 cwd 执行均成功 | ✅ 产物已落盘（cwd 未记录，按脚本 `__file__` 定位推断成立） |
| 解释器守卫生效 | ✅ 记录的解释器即 venv 路径 |
| 自比对 `env_diff.py` 零差异 | ❌ **未执行**，无 `env-diff` 产物 |
| `python.version=3.13.9` / 路径一致 | ✅ |
| 阻断级 6 包齐全 | ✅ vnpy 4.5.0 / numpy 2.5.5 / pandas 3.1.1 / peewee 4.5.3 / tzlocal 5.4.5 / PySide6 6.8.2.1 |
| `plugin.installed=false` | ✅ |

### 时间点错位取证

```text
akshare 安装批次（dist-info CreationTime）：
  13:15:47  xlrd 2.0.2 / webencodings 0.6.1
  13:15:48  typing_extensions 4.16.0 / soupsieve 4.1.3 / six 1.17.0 / mini_racer 0.14.1
  13:15:49  lxml 6.1.3 / et_xmlfile 2.0.0 / openpyxl 3.1.5
  13:15:52  html5lib 1.1 / curl_cffi 0.17.0
  13:15:53  beautifulsoup4 4.15.0
  13:15:54  akshare 1.20.70
快照生成：14:19:23   → 晚于安装 44 分钟
```

处置：JSON 的 `tag` 由 `T0` 改为 `T1-akshare-installed`；T0 改用重构（下节）。

### T0→T1 重构比对（非机器 diff，证据等级：inferred）

T0 无脚本快照，依据：装前观测（62→49 的包数差）+ dist-info 创建时间。

| 类别 | 结果 |
|---|---|
| 新增包 | 13 个：akshare 1.20.70、beautifulsoup4 4.15.0、lxml 6.1.3、curl_cffi 0.17.0、html5lib 1.1、soupsieve 4.1.3、webencodings 0.6.1、xlrd 2.0.2、openpyxl 3.1.5、et_xmlfile 2.0.0、mini_racer 0.14.1、six 1.17.0、typing_extensions 4.16.0 |
| 移除 | 0 |
| 阻断级变化 | **无**：vnpy 4.5.0、numpy 2.5.5、pandas 3.1.1、peewee 4.5.3、tzlocal 5.4.5、PySide6 6.8.2.1 全部保持原版本（numpy/pandas 目录时间戳仍为 11-24） |
| pip check | T1 通过 |
| 结论 | R-01 未发生；NFR-06 在“版本层面”成立，但缺 T0 机器基线，证据等级只能记为 inferred |

### 待办（补齐 TC-00-3 的最后一项）

```powershell
& "C:\Users\yanglei\PycharmProjects\vnpy_akshare_plusplus\scripts\run_env.ps1" diff
# 期望：无差异，退出码 0
```

通过后再把 §15.3 的 TC-00-3 由 ◐ 改为 ✅。

## TC-00-3 验收关闭（需求方放行，自比对豁免）

- 关闭日期：2026-11-26
- 关闭人：用户（需求方 / 验收人）
- 状态：**✅ 已完成（11-26，自比对豁免）**

### 放行依据

1. 快照产物完整：`env-baseline.json`（62 包、元数据正确、`pip check` 通过）+ `env-freeze-baseline.txt`（61 行）。
2. 阻断级 6 包版本与装 akshare 前观测一致，R-01 未发生。
3. `plugin.installed=false` 符合 T1 时点预期。

### 未执行项与残余风险

| 未执行 | 影响 | 风险归属 |
|---|---|---|
| `env_diff.py` 自比对（零差异） | 无法证明比对脚本本身正确；T2 首次使用时若脚本有 bug，可能漏报阻断级变化 | 验收人接受 |

> 提示：T2（TC-02-9）首次运行 `env_diff.py` 时，请留意输出是否出现明显异常（例如把未变化的包标成降级）。若发现，先修脚本再采信结论。

### 结论

本卡关闭。后续 T1/T2 比对沿用同一脚本，脚本正确性风险已登记，不再单独追踪。

## TC-01-1 复查：akshare 已装齐，待一条 import 自检

- 复查日期：2026-11-26
- 复查人：AI（只读核查）
- 状态：**◐ 进行中**（材料齐备，缺执行证据）

### 已核实

| 项 | 结果 |
|---|---|
| `akshare-1.20.70.dist-info` | 存在，RECORD 776 项 |
| `akshare/__init__.py` | 存在，75,100 字节 |
| 版本串 | `akshare/_version.py` = `"1.20.70"` |
| 依赖落地 | `curl_cffi` ✅ `lxml` ✅ `bs4` ✅ `openpyxl` ✅ `xlrd` ✅ `html5lib` ✅ `soupsieve` ✅ `pandas` ✅ `requests` ✅ `numpy` ✅ |
| `py_mini_racer` | ✅ 存在（对应 PyPI 包 `mini-racer 0.14.1`，其 top_level 为 `py_mini_racer`，非 `mini_racer`） |
| `pip check` | ✅ `No broken requirements found.`（取自 `env-baseline.json`） |
| 安装批次时间 | 13:15:47–13:15:58（dist-info CreationTime） |

### 判据核对（TC-01-1）

| 判据 | 结果 |
|---|---|
| §9.1 自检命令输出 `akshare.__version__` | ❌ 未执行（本机 Python 仍受 R-08 限制，AI 无法代跑） |
| `pip check` 无冲突 | ✅ |

### 待办（一条命令，需在提权环境执行）

```powershell
& "C:\Users\yanglei\PycharmProjects\vnpy_akshare_plusplus\scripts\run_env.ps1" snapshot --out env-check.json --no-freeze
```

或在 vnpy 终端执行：

```powershell
& "C:\Users\yanglei\PycharmProjects\vnpy_upstream\.venv\Scripts\python.exe" `
  -c "import akshare, sys; print(sys.executable); print(akshare.__version__)"
```

输出 `1.20.70` 即判据成立，可把本卡改为 ✅；若你接受"文件层面已齐备"的豁免，也可直接改 ✅ 并注明。

## TC-01-1 验收关闭（import 实测通过）

- 关闭日期：2026-11-26
- 关闭人：用户（人工执行，AI 无执行权限，见 R-08）
- 状态：**✅ 已完成**

### 现场证据（用户终端原始输出）

```text
(.venv) PS C:\Users\yanglei\PycharmProjects\vnpy_akshare_plusplus\scripts> python
Python 3.13.9 (tags/v3.13.9:8183fa5, Oct 14 2025, 14:09:13) [MSC v.1944 64 bit (AMD64)] on win32
>>> import akshare;print(akshare.__version__)
1.20.70
```

### 判据核对

| 判据 | 结果 |
|---|---|
| §9.1 自检命令输出 `akshare.__version__` | ✅ `1.20.70` |
| 解释器为 vnpy 的 `.venv` | ✅ 提示符 `(.venv)`、版本 3.13.9，与 §9.1 一致 |
| `pip check` 无冲突 | ✅ `No broken requirements found.` |

### 备注（两处需留意，不影响本卡成立）

1. **提示符 cwd 是插件仓库 `scripts`，但 `(.venv)` 来自 vnpy 的 `.venv` 激活状态**——插件仓库自身没有 venv（ADR-05）。这恰好说明"共用宿主环境"的模型是对的。
2. `R-08`（RUNASADMIN 兼容层）仍在：本次由人工在已激活的终端执行，AI 侧仍无法代跑 Python。后续涉及运行的卡（TC-01-2、TC-02-9 等）需继续人工执行或在 R-08 解除后由 AI 执行。

### 向下影响

- TC-01-2 前置（TC-01-1、TC-00-3）**已全部满足**，可开展。
- 新增的 13 个包仍需在 TC-01-2 的 `docs/env-diff-after-akshare.md` 中正式登记，本文档的 T0→T1 比对表仅为过程参考，不作为交付物。

## TC-01-2 验收：环境比对通过（FAIL=0）

- 日期：2026-11-26
- 执行人：用户（人工执行）；判定与文档：AI
- 状态：**✅ 已完成**

### 执行

```powershell
# cwd: vnpy_akshare_plusplus\scripts，终端已激活 vnpy 的 (.venv)
python .\env_diff.py
```

```text
基线: T1-akshare-installed env-baseline.json  (2026-11-26T14:19:23+08:00)
当前: 实况采集  (2026-11-26T15:07:37+08:00)
Python 基线 3.13.9 / 当前 3.13.9

无差异：环境与基线一致。
```

### 判定

| 维度 | 结果 |
|---|---|
| 退出码 | 0 |
| FAIL / REVIEW / WARN | 0 / 0 / 0 |
| 阻断级 6 包 | 全未变（vnpy 4.5.0、numpy 2.5.5、pandas 3.1.1、peewee 4.5.3、tzlocal 5.4.5、PySide6 6.8.2.1） |
| `plugin` 段 | 两侧 `installed=false`，一致 |
| R-01 | 未发生 |

### 交付物

`docs/env-diff-after-akshare.md`（新建）：执行信息、原始输出、判定表、13 个新增包登记、遗留项 I-01。

### 新增包登记（T0→T1，来源为 dist-info 创建时间 13:15:47–13:15:58）

akshare 1.20.70、beautifulsoup4 4.15.0、lxml 6.1.3、curl_cffi 0.17.0、html5lib 1.1、soupsieve 4.1.3、webencodings 0.6.1、xlrd 2.0.2、openpyxl 3.1.5、et_xmlfile 2.0.0、mini-racer 0.14.1、six 1.17.0、typing_extensions 4.16.0。共 13 个，移除 0，总数 49→62。

### 两点附注

1. **TC-00-3 的残余风险部分解除**：`env_diff.py` 首次真实执行，在“零差异”路径上输出与文件系统事实一致，说明比对引擎没有明显误报。原“自比对豁免”的风险收敛为“非零差异路径仍未验证”。
2. **I-01 新遗留**：`env_diff.py` 不比对 `pip.check`（脚本只处理 `packages` 与 `plugin`）。本次 `pip check` 证据来自 T1 基线 `ok=true` 加“期间零变动”的推论。已写入 §16.9 与 `env-diff-after-akshare.md` §5，计划在 TC-02-9 前增强。

### 向下影响

- TC-01-3（改 `~/.vntrader/vt_setting.json` 的 `datafeed.name`）前置满足。但注意：插件尚未 editable 安装（`plugin.installed=false`），此时改名会让 `SETTINGS['datafeed.name'] = "akshare_plusplus"` 指向一个尚未安装的模块名，`module.import_module` 会抛 ModuleNotFoundError，vnpy 的加载器会跳过并回退默认数据源。**因此 TC-01-3 的改动应在 TC-02-8（editable 安装）之后生效验收**，建议将它移到阶段 2 末尾，或先改配置但不验收、加注释说明。

## 文档版本 v2.9：TC-01-3 前置更正

- 日期：2026-11-26
- 变更人：AI（经需求方确认）
- 变更内容：TC-01-3 前置由「TC-01-1、TC-02-3」更正为「TC-02-3、TC-02-8」，状态标注改为「须在 TC-02-8 之后执行」；阶段 1 表下新增「TC-01-3 时序说明」；§0.1 补 v2.9 版本记录。

### 更正理由（原前置为什么不成立）

原前置 `TC-01-1` 只能保证 akshare 这份**数据依赖**在环境里，不能保证**插件模块本身**可被导入。vnpy 4.5 的加载契约（`vnpy/trader/datafeed.py:60-67`）是：

```python
module = import_module(f"vnpy_{SETTINGS['datafeed.name']}")
datafeed = module.Datafeed()
```

只捕获 `ModuleNotFoundError`。插件未 `pip install -e .` 时，`vnpy_akshare_plusplus` 不在 `sys.path`，`import_module` 直接抛错 → vnpy 回退默认数据源 → **配置改对了但行为不变**，而本卡的验收项正是「重启后日志显示加载本插件」，无证据可采。

### 保留位置的理由

未把卡挪到阶段 2 末尾，是为了不改变阶段 1「3 卡」的计数与既有编号（v2.4 起编号已稳定，重排会引起历史记录引用错位）。改用「跨阶段前置 + 时序说明」表达，代价是阶段 1 出现一张不可执行的卡——这是可接受的，因为阶段 1 的执行顺序本就是串行的。

## TC-02-1 验收：pyproject 落地，editable 安装成功

- 日期：2026-11-26
- 交付：`pyproject.toml`（55 行，唯一新增文件；`setup.py`、`vnpy_akshare_plusplus/**` 未改动）
- 执行人：用户（人工执行）；文档与判定：AI
- 状态：**✅ 已完成**

### 交付内容要点

| 段 | 取值 |
|---|---|
| 分发名 | `vnpy_akshare_plusplus`（修正 `aksare` 拼写，B2） |
| 版本 | `1.0.0`（静态） |
| `requires-python` | `>=3.13,<3.14` |
| dependencies | `vnpy>=4.5.0,<4.6`、`akshare>=1.20.70,<1.21`、`numpy>=2.0`、`pandas>=2.0`、`peewee>=3.17` |
| dev extras | `pytest>=8.0`、`ruff>=0.6`、`build>=1.2` |
| pytest | `testpaths=["tests"]`、`addopts="-ra --strict-markers"`、`minversion="8.0"` |
| ruff | `line-length=100`、`target-version="py313"`、`select=["E","F","I"]` |
| 包发现 | `include=["vnpy_akshare_plusplus*"]`（显式收敛，不吞 `docs/`、`scripts/`） |

### 验收证据（用户终端原始输出）

```text
(.venv) PS C:\Users\yanglei\PycharmProjects\vnpy_akshare_plusplus> pip install -e . --no-deps
Obtaining file:///C:/Users/yanglei/PycharmProjects/vnpy_akshare_plusplus
  Installing build dependencies ... done
  Checking if build backend supports build_editable ... done
  Getting requirements to build editable ... done
  Preparing editable metadata (pyproject.toml) ... done
Building wheels for collected packages: vnpy_akshare_plusplus
  Created wheel for vnpy_akshare_plusplus: filename=vnpy_akshare_plusplus-1.0.0-0.editable-py3-none-any.whl size=4254
Successfully built vnpy_akshare_plusplus
Installing collected packages: vnpy_akshare_plusplus
Successfully installed vnpy_akshare_plusplus-1.0.0
```

```text
(.venv) PS ...> pip show vnpy-akshare-plusplus
Name: vnpy_akshare_plusplus
Version: 1.0.0
Summary: VeighNa akshare Datafeed 数据源插件（独立仓库版）
License: MIT
Location: C:\Users\yanglei\PycharmProjects\vnpy_upstream\.venv\Lib\site-packages
Editable project location: C:\Users\yanglei\PycharmProjects\vnpy_akshare_plusplus
Requires: akshare, numpy, pandas, peewee, vnpy
```

```text
>>> import vnpy_akshare_plusplus as m; print(m.__file__); print(m.Datafeed)
C:\Users\yanglei\PycharmProjects\vnpy_akshare_plusplus\vnpy_akshare_plusplus\__init__.py
<class 'vnpy_akshare_plusplus.akshare_plusplus_datafeed.Datafeed'>
```

### 判据核对

| 判据 | 结果 |
|---|---|
| `pip install -e .` 成功 | ✅ `Successfully installed vnpy_akshare_plusplus-1.0.0` |
| `pip show` 名称精确匹配 | ✅ `Name: vnpy_akshare_plusplus`（无 `aksare` 拼写） |
| 安装位置为 vnpy 的 `.venv` | ✅ `Location` 指向 `vnpy_upstream\.venv\Lib\site-packages`（ADR-05 成立） |
| editable 指回插件仓库 | ✅ `Editable project location` = 本仓库根 |

### 三个被证实/被推翻的预判

1. **`setup.py` 共存未造成元数据冲突（预判错误，实测推翻）**：日志显示 `Preparing editable metadata (pyproject.toml)`，分发名为 `vnpy_akshare_plusplus`，旧拼写 `vnpy_aksare_plusplus` 未生效。结论：setuptools 对 `[project]` 表优先，TC-02-2 删除 `setup.py` 后**无需重装**。
2. **构建需联网（成立）**：`Installing build dependencies ... done` 证明构建隔离环境拉取了 setuptools/wheel，宿主 `.venv` 未被污染（`pip show` 的 `Requires` 只是元数据声明，未安装新包）。
3. **`pip show` 名称会被规范化为连字符（预判错误）**：实际输出保留了 `vnpy_akshare_plusplus` 下划线形式。后续验收文档统一以这个名字为准，不再写 `vnpy-akshare-plusplus`。

### 两处待处理（不阻塞本卡）

| 编号 | 事项 | 归属 |
|---|---|---|
| O-01 | `pyproject` 版本 `1.0.0` 与 `__init__.__version__="1.0.0.0"` 不一致 | TC-02-3 统一（TC-05-2 要求 tag 与 pyproject 一致，届时打 `v1.0.1`） |
| O-02 | B1 描述「`__init__.py` 为 0 字节」已过时：现文件 116 B 且已 `from .akshare_plusplus_datafeed import Datafeed` | TC-02-3 复核后闭卡或改写 B1 |

### 状态影响

- 插件已 `installed=true`、`editable=true`：T1 基线 JSON 的 `plugin` 段自此**过期**。此后任何 `env_diff.py` 比对都会出现 `plugin.installed False -> True` 一行（判 OK），属预期；以 TC-02-9 的 T2 快照为正式基线。
- TC-02-2 前置满足，可直接删除 `setup.py` 与空 `plan.md`。

## 文档版本 v2.11：B1 表述更正（按需求方批准）

- 日期：2026-11-26
- 变更人：AI（经需求方批准）
- 变更内容：§1.4 的 B1 行由「`__init__.py` 为 0 字节，未暴露 `Datafeed`」改为「已在基线提交 `0545fbe` 修复，现 116 B 并导出 `Datafeed`」；原文以删除线保留，便于追溯；表下新增更正说明，明确 B 系列 3 条为**初评值**、不随后续修复回改。

### 为什么保留初评口径

缺陷编号表同时充当两类用途：一是「待办清单」，二是 §8.1 阶段排期与 §1.1 统计的历史依据。若修一条就把计数从 3 改成 2，前面基于「3 条阻断」做的排期与风险判断就失去参照。因此采用「原文划线 + 现状标注」的写法：既如实反映已修复，又保住历史口径。

### 残留面的归属

B1 修掉的是「包顶层不导出 `Datafeed`」，但 `__init__.py` 现在一 import 就会执行 `from .akshare_plusplus_datafeed import Datafeed`，进而触发 akshare 加载与 `models.py` 的连接建立（C7）。所以：
- B1 的验收并入 **TC-02-3**，其判据「导入后无新 sqlite 文件」正好卡住这一点；
- 若 TC-02-3 实测导入后生成了 sqlite 文件，说明 C7 未消除，需先做 TC-02-7（`ensure_tables()` 下沉）再回头改 `__init__` 的导入时机。

## TC-02-2 验收：setup.py 已删除

- 日期：2026-11-26
- 执行人：用户（人工删除）；核查与文档：AI
- 状态：**✅ 已完成**

### 事实核查

| 项 | 结果 |
|---|---|
| `setup.py` 存在性 | `False`（已删除） |
| `plan.md` 存在性 | `False`（**从未存在**，无删除动作） |
| `pyproject.toml` 存在性 | `True`（1660 B） |
| 根目录剩余文件 | `.gitignore`、`LICENSE`、`pyproject.toml`、`README.md` |

### git 变更集

```text
 M docs/修改计划书.md
 D setup.py
?? docs/ai-执行记录.md
?? docs/env-baseline.json
?? docs/env-diff-after-akshare.md
?? docs/env-freeze-baseline.txt
?? docs/vnpy-upstream-架构梳理.md
?? pyproject.toml
?? scripts/
```

### 判据核对

| 判据 | 结果 |
|---|---|
| 两文件不存在 | ✅（`setup.py` 已删；`plan.md` 本就不存在） |
| `git status` 仅这两个删除项 | ⚠ **不成立**：代码维度只有 `D setup.py` 一项，但 `docs/`、`scripts/`、`pyproject.toml` 均为未跟踪状态 |

**判定：通过（按代码维度）。** 偏差原因不在本卡动作，而在阶段 0/1 的文档与脚本一直未提交。按 C-AI-06，提交需用户确认，AI 不代为 commit。登记为 O-03。

### 副作用检查

1. **editable 安装未受影响**：TC-02-1 的安装依据是 `pyproject.toml` 的元数据（日志已显示 `Preparing editable metadata (pyproject.toml)`），`setup.py` 删除不改变已安装记录的 `Location` 与 `Editable project location`。如需彻底确认，可重跑一次 `pip install -e . --no-deps`（有缓存，秒级）。
2. **B2 闭环**：分发名拼写错误的载体（`setup.py:5`）已物理消失，`pyproject.toml` 的 `name = "vnpy_akshare_plusplus"` 是唯一来源。
3. **无残留引用**：根目录已无脚本或 CI 引用 `setup.py`（仓库本无 CI 配置）。

### 待办

| 编号 | 事项 | 建议 |
|---|---|---|
| O-03 | `docs/`、`scripts/`、`pyproject.toml`、`setup.py` 删除均未提交 | 由用户决定批次与提交信息；建议一次提交覆盖「阶段 0–2 文档与打包」 |

## 文档版本 v2.13：三项遗留待办升格为任务卡

- 日期：2026-11-26
- 决策人：需求方
- 变更内容：把散落在执行记录与 §16.9 里的三项遗留（O-01、O-03、I-01）正式编入 §15.3，避免「记录里有、任务卡里没有」导致收尾时漏项。

### 升格结果

| 原待办 | 新卡号 | 目标 | 前置 | 排期理由 |
|---|---|---|---|---|
| I-01 | **TC-02-10** | `env_diff.py` 补 `pip.check` 比对 | TC-01-2 | 必须早于 T2 判定，否则 TC-02-9「`pip check` 通过」缺工具支撑 |
| O-01 | **TC-02-11** | 版本号单一来源 | TC-02-3 | 要改 `__init__.__version__`，与 TC-02-3 同文件，必须排在其后 |
| O-03 | **TC-02-12** | 提交阶段 0–2 产物 | TC-02-2 | 只动 git，可随时插入；建议阶段 2 收尾时一次提交 |

### 编号与顺序的处理

三张卡编号 10/11/12 排在表末，但 **TC-02-10 必须早于 TC-02-9 执行**——编号与执行顺序冲突。没有重排编号（v2.4 起编号已被多条验收记录引用，重排会制造悬空引用），改为：

1. 把 TC-02-10 写进 **TC-02-9 的前置**，让顺序由依赖关系表达，而不是靠编号猜测；
2. 阶段 2 表下加「增补卡与待办项的映射」说明，显式写出「编号不代表执行顺序」。

### 计数变更

- 阶段 2：9 卡 → **12 卡**
- 全表：33 张 → **36 张**（§15.3 标题同步）
- 已完成的 7 张（TC-00-1/2/3、TC-01-1/2、TC-02-1/2）不受影响，未动其编号与状态

### 未升格的项（仍为决策项，不做卡）

`DR-01`（是否做指数行情）、`DR-02`（默认复权）、`DR-03`（依赖冲突处置）、`DR-04`（元数据同步触发方式）仍属需求决策，不是可执行动作，保持 §13 原样。`R-08`（RUNASADMIN 兼容层是否移除）属环境风险，是否处置由需求方决定，不建卡。

## TC-02-3 验收：`__init__` 导出可导入，且未新建 sqlite

- 日期：2026-11-26
- 执行人：用户（人工导入）；核查与判定：AI
- 状态：**✅ 已完成**；连带 **B1 闭卡**

### 验收证据（用户终端原始输出）

```text
>>> import vnpy_akshare_plusplus as m; print(m.Datafeed)
<class 'vnpy_akshare_plusplus.akshare_plusplus_datafeed.Datafeed'>
```

### 判据核对

| 判据 | 结果 |
|---|---|
| `import` 后取到 `Datafeed` | ✅ 类已解析，非 `None`、非 AttributeError |
| 导入后无新 sqlite 文件 | ✅ 见下方取证 |

### sqlite 取证（文件系统侧）

| 检查点 | 结果 |
|---|---|
| `~/.vntrader/database.db` | 存在，1,789,952 B，mtime **2026-01-25 12:22:50**（未变） |
| 插件仓库内 `*.db` | 0 个 |
| 核查时刻 | 2026-11-26 15:59 |

导入发生在核查前数分钟，`database.db` 的 mtime 仍停在 10 个月前，说明导入既没建新库、也没碰旧库。

### 一个被推翻的技术预判（重要）

我之前判断「`__init__` 一 import 就会建立 sqlite 连接，TC-02-3 大概率会红」——**错了**。原因在 `models.py:12`：

```python
db: PeeweeSqliteDatabase = PeeweeSqliteDatabase(path)
```

peewee 的 `SqliteDatabase(path)` 只保存连接参数，**不连接、不建文件**；真正的 `connect()` 发生在首次执行 SQL 时。`create_tables()` 只在 `init_custom_tables()` 里调用，而它不在导入路径上。所以「导入即建库」不成立。

这条纠正有两个后果：
1. TC-02-3 的两个执行顺序问题（原计划担心要先做 TC-02-7）**不存在**，TC-02-7 的定位回归到「连接共用 / 双连接锁」本身（C7、R-03），不再承担「让导入不建库」的职责。
2. 之前写在 v2.11 记录里的「若 TC-02-3 红了就先做 TC-02-7」属于过度预防，已随实测作废。

### 状态影响

- B1 闭卡：`__init__.py` 的导出与「导入无副作用」两条都成立。
- O-01 未闭合：`__init__.__version__` 仍是 `"1.0.0.0"`，与 `pyproject` 的 `1.0.0` 不一致，留给 **TC-02-11**。
- TC-02-4（抽 `constant.py`）前置满足，可开展。

## 文档版本 v2.15：DR-01 定型「本期不做指数」，范围裁剪

- 日期：2026-11-26
- 决策人：需求方（DR-01）
- 变更范围：需求层、架构决策层、任务卡层、风险层四处同步，不是单纯删几张卡。

### 决议内容

本期**不做**指数档案与指数行情；`Datafeed` 上保留 `fetch_index_meta()` **接口桩**（签名与未来实现一致，返回 `[]` 并打印「本期未实现」）。理由：口径明确优于半成品——留一个能查但查不全的表，比完全没有更容易误导。

### 结构性改动

| 层 | 改动 |
|---|---|
| ADR | 新增 ADR-07（能力移出本期）；废止 ADR-03（同文件独立连接）、ADR-06（`index/` 子目录） |
| 需求 | FR-05/10/11 → Won't；NFR-04/08 → 本期不适用；FR-09 改为「明确拒绝指数」 |
| 代码动作 | TC-02-7 由「迁入 `index/`」改为「删除 `models.py` + 移除建表调用」；TC-02-8 由「抽 collector」改为「删除采集器 + 保留桩」 |
| 卡片 | TC-03-1/03-6/03-7/04-3 取消（4 张）；阶段 3 9→6，阶段 4 6→5，有效卡 36→32 |
| 依赖重挂 | TC-03-2 前置 `TC-03-1` → `TC-02-6`；TC-03-5 前置 `DR-01` → `TC-02-6`；TC-03-9 白名单去掉 `index/*` |
| 风险 | R-03 关闭（无连接即无锁）；R-04 降为「结论再变更」；DR-04 关闭 |
| 归档 | §6 数据字典标注为本期不落地；附录 B 两处证据标注随删除消失；`docs/PRD-三包产品设计.md` 整体转 backlog |

### 为什么引入第五态「— 已取消」

原四态（☐/◐/✅/⛔）没有「范围裁剪」的位置。把取消的卡写成 ⛔ 会被误读成「被外部卡住、以后要做」；删掉行又会丢失编号，破坏已有验收记录的引用。新增 `— 已取消`，要求注明裁剪依据，且不计入完成率。

### 连带收益（可核验）

1. **B5 免费关闭**：三处 `datetime.datetime.now` 冲突全在 `IndexMetaCollector` 内，随删除消失，不需要单独一张修 bug 的卡。
2. **C7 / R-03 一并消失**：插件不再持有任何数据库连接，「同文件双连接」这个风险载体不存在了。
3. **TC-02-7 的验收从「表存在」变成「表不存在的证据」**：导入后无 `*.db`、包内无 `peewee` 引用——比原来的「确保连接正确」更容易判定。
4. 阶段 3 少了 3 张卡，等于少一轮「改分类、改序列化、再补测试」的迭代。

### 残余风险

| 项 | 说明 |
|---|---|
| 接口桩可能被误认为可用 | 桩返回 `[]` 且日志说明，但用户若不看日志会以为"没数据"。缓解：TC-03-5 要求在 README 能力边界表写死「本期不支持指数」 |
| 下期重启成本 | 表结构、PRD、ADR 都在，重启时不需要重新设计；但 `akshare` 版本漂移可能需要重新校准字段映射 |

## 文档版本 v2.16：TC-02-4 与上游同名文件做区分

- 日期：2026-11-26
- 变更人：AI（经需求方指出歧义）
- 问题：TC-02-4 原写「抽 `constant.py`」，而 `vnpy_upstream` 里也有一份 `vnpy/trader/constant.py`（内容是 `Exchange` / `Interval` / `Direction` 等枚举）。同一句话存在两种读法：
  1. 在插件包内新建常量映射文件（本意）；
  2. 去改上游的枚举文件（违规，触碰 C-AI-03）。
  这不是措辞问题，是**白名单可能被误读成授权改上游**，必须消歧。

### 改法

| 项 | 改前 | 改后 |
|---|---|---|
| 产物名 | `constant.py` | `vnpy_akshare_plusplus/constant.py`（带包路径） |
| 表述 | 「抽 constant.py（周期/交易所/ETF 段/标识常量）」 | 「新建**插件自有常量层**，只存业务映射与标识」 |
| 与上游关系 | 未提 | 显式写明：只 `from vnpy.trader.constant import Exchange`、`from vnpy.trader.object import Interval` **消费**，不复制成员、不改写上游 |
| 验收 | 「常量零重复；ruff 无未使用导入」 | 增两条：插件内无 `class Exchange` / `class Interval` 定义；`git -C vnpy_upstream status --short` 为空 |
| 全表 | 各卡白名单用短名 | 补「路径约定」脚注：所有短文件名一律指插件包内 |

### 为什么加「上游 git 干净」这条验收

C-AI-03 明令禁止改上游，但原来没有任何**机器可判定**的检查项。加上 `git -C vnpy_upstream status --short` 后，越界写上游会立刻显形，不依赖人看 diff。这条对后续所有卡都适用。

## 文档版本 v2.17：上游常量能力评估 + 不装 ruff

- 日期：2026-11-26
- 决策人：需求方（不安装 ruff）；评估与改写：AI

### 评估结论：上游常量满足不了需求

| 实测项 | 结果 |
|---|---|
| 上游 `vnpy/trader/constant.py` 的类 | 9 个 Enum（`Direction`/`Offset`/`Status`/`Product`/`OrderType`/`OptionType`/`Exchange`/`Currency`/`Interval`） |
| 模块级常量（`NAME = ...`） | **0 个** |
| `Interval` 取值 | `MINUTE="1m"`、`HOUR="1h"`、`DAILY="d"`、`WEEKLY="w"`、`TICK="tick"` |

关键不在“上游写得少”，而在**两套词汇表语义不同**：上游是自描述口径（`"1m"`），akshare 要的是 `"1"/"60"/"daily"/"weekly"`。没有换算函数，就必须有一张映射表，而映射表只能自持。

所以即使指数功能已裁掉，插件仍需 `constant.py`；它的定位不是“重复定义枚举”，而是**数据源方言词典**——这个说法已写进 TC-02-4 描述，防止后人误以为是冗余。

### TC-02-4 的定稿内容

| 项 | 内容 |
|---|---|
| 必做 6 项 | `INTERVAL_VT2AK`、`STOCK_EXCHANGE_LIST`、`ETF_PREFIXES`、`GATEWAY_NAME`、`REQUEST_SLEEP_SEC`、`DEFAULT_ADJUST` |
| 可选并入 | `DATE_FMT`（两处重复，建议并入） |
| 删除 | `EXCHANGE_VT2AK`（定义后从未被引用，8 行死代码） |
| 新增验收 | `INTERVAL_VT2AK` 不含 `Interval.TICK`，且文件内注释说明「akshare 无 tick 接口」 |

加 `TICK` 那条验收的理由：上游有 `TICK="tick"` 这个成员，但 `query_tick_history` 恒返回 `[]`。若有人“顺手补全”映射，会得到一个永远查不到数据的周期，属于典型的静默错误。

### 不装 ruff 的连带改动

| 位置 | 改法 |
|---|---|
| NFR-07 | 静态质量降级：`compileall` 通过 + 人工核对 import 与定义一致 |
| TC-02-4 验收 | 去掉 `ruff F401`，改为 `python -m compileall -q` 退出码 0 |
| TC-04-6 | `.clinerules` 的提交前检查由「pytest + ruff」改为「pytest + compileall」 |
| §16.9 | 新增 I-02：静态检查工具缺失，标注「未使用导入」本期无法机器拦截 |

**代价要说清**：没有 ruff 就没有 `F401`/`F841` 的机器拦截，「写了 import 但没用」这类问题只能靠人看，或者等运行时报错。这是一次有意接受的降级，不是遗漏。

# TC-02-4 执行记录：抽插件自有常量层

- 日期：2026-11-26
- 执行：AI（写代码 + 静态取证）；验收：需求方（`compileall` + import 冒烟）
- 状态：**✅ 已完成并验收**（2026-11-26，需求方终端执行）

## 一、改动清单

| 文件 | 动作 | 规模 |
|---|---|---|
| `vnpy_akshare_plusplus/constant.py` | 新建 | 48 行 / 2,263 B |
| `vnpy_akshare_plusplus/akshare_plusplus_datafeed.py` | 删顶层常量区 + 删死代码 + 改 import | -26 / +15 |
| `vnpy_upstream/**` | **未触碰** | 0 |

`git diff --stat` 实测：`1 file changed, 15 insertions(+), 26 deletions(-)`。

## 二、`constant.py` 的内容

| 常量 | 值 | 来源（原来在哪） |
|---|---|---|
| `INTERVAL_VT2AK` | `{"1"/"60"/"daily"/"weekly"}` 四档 | datafeed 17–22 行 |
| `STOCK_EXCHANGE_LIST` | `[SSE, SZSE]` | datafeed 24 行 |
| `ETF_PREFIXES` | `("51", "15")` | `detect_asset_type` 内联字面量 |
| `GATEWAY_NAME` | `"AKSHARE_PLUS"` | datafeed 32 行 |
| `REQUEST_SLEEP_SEC` | `0.3` | datafeed 34 行 |
| `DEFAULT_ADJUST` | `"qfq"` | `query_bar_history` 两处内联 |
| `DATE_FMT` | `"%Y%m%d"` | 两处 `strftime` |

文件头写了三段边界：① 本文件是插件的方言词典不是 vnpy 枚举；② 枚举只从上游消费，不复制成员；③ 永不修改 `vnpy_upstream/vnpy/trader/constant.py`。

## 三、`datafeed.py` 的 6 处改动

1. 删除 20 行顶层常量区，改为 `from .constant import (...)` 7 个名字；
2. 删除 `EXCHANGE_VT2AK`（死代码，全文无引用）；
3. `detect_asset_type`：`startswith(("51","15"))` → `startswith(ETF_PREFIXES)`；
4. `IndexMetaCollector.REQUEST_SLEEP = 0.3` → `= REQUEST_SLEEP_SEC`（消除 0.3 的第二处定义）；
5. `query_bar_history` 的 `strftime("%Y%m%d")` 两处 → `DATE_FMT`；
6. `fund_etf_hist_em` / `stock_zh_a_hist` 的 `adjust="qfq"` 两处 → `DEFAULT_ADJUST`。

## 四、AI 侧已完成的静态取证（可复核部分）

| 判据 | 命令 | 结果 |
|---|---|---|
| ① 插件内无 `class Exchange` / `class Interval` | `Select-String -Pattern 'class Exchange','class Interval'` | 0 命中 |
| ② 字面量唯一性 | `Select-String` 扫 `"qfq"`/`"AKSHARE_PLUS"`/`"51"`/`"15"`/`0.3`/`%Y%m%d` | 仅 `constant.py` 命中（`"sh"`/`"sz"` 随死代码归零） |
| ③ 不含 `Interval.TICK` | `Select-String -Pattern 'Interval\.TICK' -CaseSensitive` | 0 命中 |
| ④ 上游有无新增改动 | `git -C vnpy_upstream status --short`（改前改后各一次） | 两次相同：` M examples/veighna_trader/run.py` |

## 五、两件必须记下来的事实

**1）判据④不能按「为空」判。** 开工前上游就有 ` M examples/veighna_trader/run.py`，diff 内容是**多了一行重复的 `from vnpy.event import EventEngine`**（第 4 行与第 5 行重复）。这不是本卡造成的（本卡前后 `git status` 完全一致），但原文「为空」会让验收必红。已把判据改为「与本卡开工前一致、无新增项」。那个重复 import 属于上游仓库的既有瑕疵，建议由仓库所有者自行确认清理，AI 不动。

**2）`DATE_FMT` 与 `DEFAULT_ADJUST` 是「占位式提取」。** `DEFAULT_ADJUST` 的值仍是 `qfq`，因为 **DR-02 未拍板**；`DATE_FMT` 的并入是为了消除两处重复，不是为了改行为。二者都不构成本卡的行为变更——本卡的净效果是「零行为差异，仅去重 + 删死代码」。

## 六、留给需求方的验收命令

```text
& "C:\Users\yanglei\PycharmProjects\vnpy_upstream\.venv\Scripts\python.exe" -m compileall -q vnpy_akshare_plusplus
& "C:\Users\yanglei\PycharmProjects\vnpy_upstream\.venv\Scripts\python.exe" -c "from vnpy_akshare_plusplus import constant as c; print([k.name for k in c.INTERVAL_VT2AK]); print(c.ETF_PREFIXES, c.GATEWAY_NAME, c.REQUEST_SLEEP_SEC, c.DEFAULT_ADJUST, c.DATE_FMT)"
& "C:\Users\yanglei\PycharmProjects\vnpy_upstream\.venv\Scripts\python.exe" -c "import vnpy_akshare_plusplus as m; print(m.Datafeed)"
```

第二条期望输出：`['MINUTE', 'HOUR', 'DAILY', 'WEEKLY']`、`('51', '15') AKSHARE_PLUS 0.3 qfq %Y%m%d`。第三条用于确认 datafeed 仍能 import（本卡只动 import 结构，未动类定义）。

## 七、验收回执（需求方执行，2026-11-26）

```text
(.venv) PS C:\Users\yanglei\PycharmProjects\vnpy_akshare_plusplus> python -m compileall -q vnpy_akshare_plusplus
(.venv) PS C:\Users\yanglei\PycharmProjects\vnpy_akshare_plusplus>
```

无任何输出 → 退出码 0，判据⑤ 通过（`compileall` 对语法错误会逐文件打印并返回非 0）。

```text
>>> from vnpy_akshare_plusplus import constant as c
>>> print([k.name for k in c.INTERVAL_VT2AK])
['MINUTE', 'HOUR', 'DAILY', 'WEEKLY']
>>> print(c.ETF_PREFIXES, c.GATEWAY_NAME, c.REQUEST_SLEEP_SEC, c.DEFAULT_ADJUST, c.DATE_FMT)
('51', '15') AKSHARE_PLUS 0.3 qfq %Y%m%d
>>> import vnpy_akshare_plusplus as m; print(m.Datafeed)
<class 'vnpy_akshare_plusplus.akshare_plusplus_datafeed.Datafeed'>
```

| 验收点 | 实测 | 判定 |
|---|---|---|
| ⑤ `compileall` 退出码 | 无输出 | 通过 |
| ③ 映射表恰为四档、**无 TICK** | `MINUTE/HOUR/DAILY/WEEKLY` | 通过 |
| 常量值未被改动（纯搬运） | `('51','15')` / `AKSHARE_PLUS` / `0.3` / `qfq` / `%Y%m%d` | 通过 |
| import 链完好、无循环导入 | `m.Datafeed` 取到类 | 通过 |

**结论：TC-02-4 关闭。** 这条第三条命令的价值在事后看比预想更高——它同时证明了 `.constant → vnpy.trader.object` 这条新引入的依赖没有形成环，而这正是纯静态检查无法替代的一步。

# TC-02-5 执行记录：抽 utils.py

- 日期：2026-11-26
- 执行：AI（写代码 + 静态取证）；验收：需求方
- 状态：**✅ 已完成并验收**（2026-11-26，需求方终端执行）

## 一、改动清单

| 文件 | 动作 | 规模 |
|---|---|---|
| `vnpy_akshare_plusplus/utils.py` | 新建 | 128 行 |
| `vnpy_akshare_plusplus/akshare_plusplus_datafeed.py` | 移出两个模块级函数 + 一个方法，改 import | 相对上一张卡 -85 / +1（相对基线累计 -111 / +15） |

`datafeed.py` 行数：**393 → 308**（-85）。

## 二、`utils.py` 里的四个函数

| 函数 | 原位置 | 关键变化 |
|---|---|---|
| `safe_float(val)` | `_convert_df_to_bars` **循环体内**的闭包 | 提升为模块级；原先 `iterrows` 每行都重新创建一次闭包 |
| `to_ak_symbol(symbol, exchange)` | datafeed 模块级函数 | 原样搬移 |
| `detect_asset_type(symbol)` | datafeed 模块级函数 | 原样搬移 |
| `df_to_bars(...)` | `Datafeed._convert_df_to_bars` | 去掉 `self`，**新增 `gateway_name` 形参**（原先取 `self.gateway_name`） |

`df_to_bars` 的四步处理（时间解析 → 范围过滤 → 字典去重 → 升序输出）逐行保留，未改语义。唯一语义相关的变化是 `gateway_name` 由外部传入，调用点写的是 `gateway_name=self.gateway_name`，等价。

## 三、`datafeed.py` 的连带清理

因为 `to_ak_symbol` / `detect_asset_type` / `df_to_bars` 迁出，以下导入在 datafeed 内失去使用者，一并删除，避免留下"看起来在用其实没用"的死导入：

| 删除的导入 | 原因 |
|---|---|
| `import numpy as np` | 仅 `safe_float` 用过 |
| `from vnpy.trader.utility import round_to` | 仅 `safe_float` 用过 |
| `from vnpy.trader.constant import Exchange` | 仅被迁出的两个函数用作类型标注 |
| `.constant` 的 `ETF_PREFIXES`、`STOCK_EXCHANGE_LIST` | 同上，现在归 `utils.py` 消费 |

保留 `import pandas as pd`，因为 `query_bar_history` 内仍有 `df: pd.DataFrame` 标注。

## 四、静态取证（AI 侧已完成）

| 判据 | 命令 | 结果 |
|---|---|---|
| ① 四函数各只定义一次 | `Select-String -Pattern 'def safe_float'…` 逐个计数 | 全部 = 1 |
| ② datafeed 无残留 | 扫 `safe_float` / `_convert_df_to_bars` / `np.` / `round_to` | 0 命中（仅 `exchange = req.exchange` 这类同名变量） |
| ③ 行数下降 | `Get-Content | .Count` | 393 → 308 |

## 五、留给需求方的验收命令

```text
& "...\.venv\Scripts\python.exe" -m compileall -q vnpy_akshare_plusplus

& "...\.venv\Scripts\python.exe" -c "from vnpy.trader.constant import Exchange; from vnpy_akshare_plusplus import utils as u; print(u.detect_asset_type('510300'), u.detect_asset_type('600000')); print(u.to_ak_symbol('600000', Exchange.BSE))"

& "...\.venv\Scripts\python.exe" -c "import pandas as pd; from datetime import datetime; from vnpy.trader.constant import Exchange; from vnpy.trader.object import Interval; from vnpy.trader.database import DB_TZ; from vnpy_akshare_plusplus.utils import df_to_bars; df=pd.DataFrame([{'日期':'2026-01-05','开盘':1.0,'最高':2.0,'最低':1.0,'收盘':1.5,'成交量':100,'成交额':200},{'日期':'2026-01-05','开盘':1.0,'最高':2.0,'最低':1.0,'收盘':1.6,'成交量':100,'成交额':200}]); bars=df_to_bars(df=df,symbol='600000',exchange=Exchange.SSE,interval=Interval.DAILY,req_start=datetime(2026,1,1,tzinfo=DB_TZ),req_end=datetime(2026,1,31,tzinfo=DB_TZ),gateway_name='AKSHARE_PLUS',output=print); print(len(bars), bars[0].datetime, bars[0].close_price, bars[0].gateway_name)"

& "...\.venv\Scripts\python.exe" -c "import vnpy_akshare_plusplus as m; print(m.Datafeed)"
```

期望输出：

| 命令 | 期望 | 验证了什么 |
|---|---|---|
| 第 2 条 | `etf stock` 与 `None` | `ETF_PREFIXES` 生效；北交所不在白名单时返回 `None` 而非瞎猜代码 |
| 第 3 条 | `1 2026-01-05 15:00:00+08:00 1.6 AKSHARE_PLUS` | 两行同日数据被去重为 1 根；日线补齐 15:00；后写覆盖前写；`gateway_name` 显式传参生效 |
| 第 4 条 | `<class '…Datafeed'>` | `datafeed.py` 改名前的 import 链仍完好 |

## 六、验收回执（需求方执行，2026-11-26）

```text
(.venv) PS ...> python -m compileall -q vnpy_akshare_plusplus
(.venv) PS ...>                                     # 无输出，退出码 0
>>> print(u.detect_asset_type('510300'), u.detect_asset_type('600000'))
etf stock
>>> print(len(bars), bars[0].datetime, bars[0].close_price, bars[0].gateway_name)
1 2026-01-05 15:00:00+08:00 1.6 AKSHARE_PLUS
>>> import vnpy_akshare_plusplus as m; print(m.Datafeed)
<class 'vnpy_akshare_plusplus.akshare_plusplus_datafeed.Datafeed'>
```

| 卡片判据 | 实测 | 判定 |
|---|---|---|
| ① 四函数各定义一次 | 静态 `def` 计数 = 1 | 通过 |
| ② datafeed 无残留 | 静态扫描 0 命中 | 通过 |
| ③ 行数下降 | 393 → 308 | 通过 |
| ④ import 冒烟 | `m.Datafeed` 取到类 | 通过 |

`df_to_bars` 那一行是本次最有价值的证据：`1`（两行同日去重）、`15:00:00`（日线补收盘时刻）、`+08:00`（DB_TZ 绑定）、`1.6`（后写覆盖前写而非先写）、`AKSHARE_PLUS`（`gateway_name` 显式传参）。四个历史行为在一个断言里同时落地。

**未单独取证**：`to_ak_symbol('600000', Exchange.BSE)` 应返回 `None`，但该行输出在交互式 REPL 的多行粘贴重绘里被覆盖，回贴中无痕迹。这是附加检查、非卡片判据；代码事实是 `STOCK_EXCHANGE_LIST` 只有 SSE/SZSE，逻辑上必然返回 `None`。若需留痕，可单独跑一条单行命令。

**一条操作经验（对后续卡都适用）**：把带引号的多行 `python -c "…"` 粘贴进已经打开的 REPL 里，REPL 会把两条命令的回显相互覆盖，回贴的日志因此不可靠。下次直接在 PowerShell 提示符执行 `python -c "…"`（不先 `python` 进 REPL），一条命令一次性结束，输出干净可归档。

# TC-02-6 执行记录：改名 datafeed.py + fetch_index_meta 桩

- 日期：2026-11-26
- 执行：AI（写代码 + 静态取证）；验收：需求方
- 状态：**✅ 已完成并验收**（2026-11-26，需求方终端执行）

## 一、改动清单

| 项 | 动作 | 结果 |
|---|---|---|
| 文件改名 | `git mv vnpy_akshare_plusplus/akshare_plusplus_datafeed.py vnpy_akshare_plusplus/datafeed.py` | `git status` 记 `RM`（rename + modified），历史不丢 |
| `__init__.py` | 导入改 `from .datafeed import Datafeed as Datafeed` | 116 → 99 B，`__all__`/`__version__` 未动 |
| `fetch_index_meta()` | 新增接口桩 | 按 §5 契约签名 |
| `Datafeed` 类文档串 | 改为「契约面只有 BaseDatafeed 三方法」 | 说明性，无行为 |

`datafeed.py` 323 行（卡片上限 400）。

## 二、为什么用 `git mv` 而不是删了新建

`git mv` 让 Git 记成 `R`（rename），`git log --follow` 能把这次改名之前的历史接上来。若用"删除 + 新建"，历史会在改名处断掉，以后追 `query_bar_history` 的演进要从头找。这类纯机械改名，用 `git mv` 是唯一正确做法。

## 三、`fetch_index_meta()` 的签名

```python
def fetch_index_meta(self, sources: tuple = ("csi", "sw", "global"), output: callable = print) -> List[Dict]:
```

三处对齐，不是随手写的：

1. **`sources` 三元组**照抄 §5 接口契约，与未来实现一致——本期被忽略，但入参形状先钉住；
2. **`output` 回调**与 `BaseDatafeed` 的其它方法保持同一惯例（默认 `print`），不引入日志框架；
3. **无需 `init`**：桩不碰任何资源，未初始化也可调用，这与契约表"无需 init"一栏一致。

返回 `[]`、打印「本期未实现指数档案（见 ADR-07）」——两句都写死在方法里，避免下游拿到空列表却不知道是"没数据"还是"没实现"。

## 四、本卡**没有**做的事（按卡序留给后面）

| 未做 | 归属 |
|---|---|
| `IndexMetaCollector` 仍在 `datafeed.py` 内（129 行） | TC-02-8 |
| `sync_index_meta` / `query_index_meta` 两个扩展方法仍在 | TC-02-8 |
| `init()` 仍会 `import .models` 并建表 | TC-02-7 |
| `models.py` 仍存在 | TC-02-7 |

这一步刻意不做，是因为 02-7/02-8 是"删除式"卡，删除过程中必然要连带改 `init()` 与 `__init__` 的注释，混在一起做会让 `git diff` 无法审计"到底哪一步导致行为变化"。

## 五、留给需求方的验收命令

```text
python -m compileall -q vnpy_akshare_plusplus

python -c "import vnpy_akshare_plusplus as m; print(m.Datafeed, m.Datafeed.__module__)"

python -c "from vnpy_akshare_plusplus import Datafeed; f=Datafeed(); print(f.fetch_index_meta(sources=('csi',))); print(type(f.fetch_index_meta()))"
```

期望：

| 命令 | 期望 | 验证了什么 |
|---|---|---|
| 第 2 条 | `<class 'vnpy_akshare_plusplus.datafeed.Datafeed'>` | 改名后包级导入仍指向新模块（`__module__` 会如实打印 `...datafeed`） |
| 第 3 条 | 先打印「本期未实现指数档案（见 ADR-07：指数能力移出本期）」，再打印 `[]`，最后 `[]` 与 `<class 'list'>` | 桩无需 `init` 即可调用、恒返回 `[]`、日志口径正确 |

第 2 条请特别注意 `__module__` 这个字段：如果它仍打印 `akshare_plusplus_datafeed`，说明 `__init__.py` 改错了位置、或磁盘上还有旧文件残留，属于必须当场发现的问题。

## 六、验收回执（需求方执行，2026-11-26）

```text
(.venv) PS ...> python -m compileall -q vnpy_akshare_plusplus
(.venv) PS ...>                                     # 无输出，退出码 0

(.venv) PS ...> python -c "import vnpy_akshare_plusplus as m; print(m.Datafeed, m.Datafeed.__module__)"
<class 'vnpy_akshare_plusplus.datafeed.Datafeed'> vnpy_akshare_plusplus.datafeed

(.venv) PS ...> python -c "from vnpy_akshare_plusplus import Datafeed; f=Datafeed(); print(f.fetch_index_meta(sources=('csi',))); print(type(f.fetch_index_meta()))"
本期未实现指数档案（见 ADR-07：指数能力移出本期）
[]
本期未实现指数档案（见 ADR-07：指数能力移出本期）
<class 'list'>
```

| 卡片判据 | 实测 | 判定 |
|---|---|---|
| 文件 ≤400 行 | 323 行 | 通过 |
| `init` / `query_bar_history` / `query_tick_history` 三契约齐备 | 静态确认三个方法定义在 172/223/320 行 | 通过 |
| `fetch_index_meta()` 为桩（`[]` + 未实现日志） | 日志 + `[]` + `<class 'list'>` | 通过 |
| 改名后包级导入指向新模块 | `__module__` = `vnpy_akshare_plusplus.datafeed` | 通过 |

两处细节值得登记：

1. **`__module__` 是本次最有区分力的证据**。`print(m.Datafeed)` 只说明"拿到一个类"，但类可能来自任何模块；`__module__` 直接暴露定义所在模块，旧名残留、`__init__` 改错位置、甚至 `__pycache__` 里旧字节码被抢先加载，都会在这里现形。
2. **同一次调用打印了两遍日志**，因为脚本里调了两次 `fetch_index_meta`（一次在 `print()` 里、一次在 `type()` 里）。这顺带证明桩是**无状态、可重复调用**的——不缓存、不累加、不依赖 `init`，正是"桩"该有的样子。

**结论：TC-02-6 关闭。** 下一步 TC-02-7 是删除式动作：删 `models.py`、去掉 `init()` 里的 `init_custom_tables()` 与采集器实例化。那张卡唯一可惜的一点是它同时会终止 `IndexMetaCollector` 的 `__init__` 依赖链，所以要按 02-7 → 02-8 的顺序做，不能并行。

# TC-02-7 / TC-02-8 合并执行记录：拆除指数档案与私有建表

- 日期：2026-11-26（写码）／2026-11-27（验收）
- 执行：AI（写代码 + 静态取证）；验收：需求方
- 状态：**✅ 两张卡均已完成并验收**

## 一、为什么合并

两张卡单独做都会留下一个"半坏"的中间态：

| 只做 02-7 | 只做 02-8 |
|---|---|
| `models.py` 没了，但 `IndexMetaCollector.__init__` 里 `from .models import DbIndexMeta` 还在——`sync_index_meta()` 一旦被调用就 `ModuleNotFoundError`，且要到运行期才炸 | 采集器没了，`models.py` 仍在，`init()` 仍建表——"导入即碰 sqlite"的问题原封不动 |

中间态唯一的"用处"是让 `git diff` 更小，但两张卡本身都是删除动作、不涉及新逻辑，拆开只会把一次审计变成两次。合并后 `git diff` 仍是一条清晰的因果链：**删模型 → 删采集器 → 删两个扩展方法 → 简化 init**。

## 二、改动清单

| 项 | 动作 | 规模 |
|---|---|---|
| `vnpy_akshare_plusplus/models.py` | `git rm`（工作区与索引同时删除） | -48 行 |
| `IndexMetaCollector` 整类 | 删除（含 `sync_all_index_meta` / `_sync_csi_index` / `_sync_shenwan_index` / `_sync_global_index` / `query_index_meta` 五个方法） | -129 行 |
| `Datafeed.sync_index_meta` / `.query_index_meta` | 删除（扩展 API 归零） | -21 行 |
| `Datafeed._index_meta_collector` 字段 | 删除（不再有懒加载采集器） | -2 行 |
| `Datafeed.init()` | 去掉 `from .models import init_custom_tables` + 建表调用 + 采集器实例化；成功日志改为「AKShare数据服务初始化成功」 | -6 行 |
| `from peewee import IntegrityError` | 删除 | -1 行 |

`datafeed.py`：**323 → 164 行**。包内文件减至 4 个：`__init__.py` / `constant.py` / `datafeed.py` / `utils.py`。

## 三、`init()` 现在长什么样

```python
def init(self, output: callable = print) -> bool:
    if self.inited:
        return True
    try:
        self.inited = True
        output("AKShare数据服务初始化成功")
        return True
    except Exception as e:
        output(f"AKShare数据服务初始化失败: {str(e)}")
        return False
```

这段 `try` 现在基本不会被触发（没有 IO、没有导入），看着像冗余。**保留它的理由**：`BaseDatafeed.init` 的契约是"返回 bool 表示成败、不抛异常"，而 vnpy 的加载器与 `DatafeedEngine` 都按"False = 失败"处理，不按"异常"处理。以后若往 init 里加真正的初始化（比如探测 akshare 版本、预热会话），这个 try 必须还在。所以这是**有意保留的契约外壳**，不是忘了删。

## 四、静态取证（AI 侧，九项全 0）

| 扫描项 | 命中 |
|---|---|
| `peewee` | 0 |
| `PeeweeSqliteDatabase` | 0 |
| `init_custom_tables` | 0 |
| `IndexMetaCollector` | 0 |
| `_index_meta_collector` | 0 |
| `ak.index_` | 0 |
| `sync_index_meta` | 0 |
| `query_index_meta` | 0 |
| `import .models` / `import.*models` | 0 |

`git status` 记：`D models.py`、`RM akshare_plusplus_datafeed.py -> datafeed.py`、`M __init__.py`、`?? constant.py`、`?? utils.py`。

## 五、留给需求方的验收命令（逐条，别进 REPL）

```text
python -m compileall -q vnpy_akshare_plusplus

python -c "from vnpy_akshare_plusplus.datafeed import Datafeed; print([n for n in ('init','query_bar_history','query_tick_history','fetch_index_meta','sync_index_meta','query_index_meta') if hasattr(Datafeed,n)])"

python -c "import os,time as t; p=os.path.expanduser('~/.vntrader/database.db'); a=os.path.getmtime(p) if os.path.exists(p) else None; import vnpy_akshare_plusplus; t.sleep(0.3); b=os.path.getmtime(p) if os.path.exists(p) else None; print('mtime_before=',a,'mtime_after=',b,'unchanged=',a==b)"

python -c "from vnpy_akshare_plusplus import Datafeed; f=Datafeed(); print(f.init()); print('inited=',f.inited)"

python -c "from datetime import datetime; from vnpy.trader.constant import Exchange; from vnpy.trader.object import Interval, HistoryRequest; from vnpy_akshare_plusplus import Datafeed; f=Datafeed(); req=HistoryRequest(symbol='600000', exchange=Exchange.BSE, start=datetime(2026,1,1), interval=Interval.DAILY); print(f.query_bar_history(req))"
```

期望：

| 命令 | 期望 | 验证了什么 |
|---|---|---|
| 第 1 条 | 无输出 | 语法完整 |
| 第 2 条 | `['init','query_bar_history','query_tick_history','fetch_index_meta']` | **只剩三契约 + 桩**，`sync_index_meta`/`query_index_meta` 已消失（02-8 判据） |
| 第 3 条 | `mtime_before= … mtime_after= … unchanged= True` | **导入不再碰 sqlite**（02-7 判据，也是 C7 的直接证据） |
| 第 4 条 | 打印「AKShare数据服务初始化成功」+ `True` + `inited= True` | `init()` 不再依赖 models，也不再需要建表 |
| 第 5 条 | 先打印「不支持该标的: 600000,Exchange.BSE」再 `[]` | `utils` 接线完好、拒绝路径未因删除而断开 |

第 3 条是这次的核心：`database.db` 存在时比对 mtime，不存在时比对 `None`。**只要 `unchanged= True`，那条私有 peewee 连接就确认彻底断了**——这是 TC-02-3 当时只能靠"文件未新增"间接判断、无法直接证明的一点。

第 5 条特意选北交所标的，是因为它在前置校验就返回，**不触发任何网络请求**，因此离线可跑、结果确定。

## 六、验收回执（需求方执行，2026-11-27）

```text
(.venv) PS ...> python -m compileall -q vnpy_akshare_plusplus
(.venv) PS ...>                                     # 无输出，退出码 0

(.venv) PS ...> python -c "... [n for n in (...) if hasattr(Datafeed,n)]"
['init', 'query_bar_history', 'query_tick_history', 'fetch_index_meta']

(.venv) PS ...> python -c "... print(f.init()); print('inited=',f.inited)"
AKShare数据服务初始化成功
True
inited= True

(.venv) PS ...> python -c "... mtime 前后比对 ..."
mtime_before= 1769271770.8562706 mtime_after= 1769271770.8562706 unchanged= True

(.venv) PS ...> python -c "... HistoryRequest(exchange=Exchange.BSE) ..."
AKShare数据服务初始化成功
不支持该标的: 600000,Exchange.BSE
[]
```

| 卡片 | 判据 | 实测 | 判定 |
|---|---|---|---|
| 02-7 | 包内无 `peewee` / `PeeweeSqliteDatabase` | 静态 0 命中 | 通过 |
| 02-7 | `init()` 内无 `init_custom_tables()` | 静态 0 命中；`f.init()` 返回 `True` | 通过 |
| 02-7 | 导入后无 sqlite 文件 | **mtime 前后同一秒 `1769271770.8562706`，`unchanged= True`** | 通过 |
| 02-8 | 包内无 `ak.index_*` | 静态 0 命中 | 通过 |
| 02-8 | 桩返回 `[]` + 未实现日志 | 上一卡已验，桩未改动 | 通过 |
| 02-8 | 只留契约方法与桩 | 属性清单 = 四项，`sync_index_meta`/`query_index_meta` 消失 | 通过 |

三点值得记进工程记忆：

1. **`unchanged= True` 是 C7 的终局证据。** mtime 前后是同一个浮点数，说明这 0.3 秒里没有任何写操作——不是"没新建表"，而是"连打开的连接都没有"。此前 TC-02-3 只能观察到"没有新增 sqlite 文件"，那只排除了"新建文件"这一种可能（若 `models.py` 复用已存在文件的路径，就不新建、也不易察觉）。
2. **`database.db` 仍在磁盘上、体积仍 1,789,952 B。** 这一点很重要：判据是"不再碰"，不是"删掉用户的库"。插件退出后，原有的库和其中的 bar 数据必须原样保留。
3. **属性清单那条命令比逐条 `hasattr` 更可靠**：一次打印四个名字的存活情况，任何残留都会显形，也不会因为漏验某个名字而放过一条。

**结论：TC-02-7 / TC-02-8 关闭，C7（双 sqlite 连接）随之从缺陷清单消失。** 阶段 2 已完成 6 卡，剩余 TC-02-9（T2 快照）、02-10（`pip.check` 补比对）、02-11（版本号统一）、02-12（提交批次），以及 TC-01-3（`datafeed.name` 对齐，前置已由本卡解除）。

# TC-02-10 执行记录 + T2 采集实测复核（2026-11-27）

- 执行：AI（改脚本 + 取证）；验收：需求方
- 状态：TC-02-10 代码完成待验收；TC-02-9 因 `tag` 误标转 `◐`，须复跑

## 一、先纠正一个认知

需求方本次运行的是 `env_snapshot.py` 与 `env_diff.py`，这**不等于完成了 TC-02-10**。TC-02-10 要改的是脚本代码，而当时 `env_diff.py` 里根本没有任何 `pip.check` 的比对逻辑（原先只比对 `packages` 与 `plugin` 两段）。所以本次运行属于 **TC-02-9 的采集步骤**，且按计划 TC-02-9 的前置包含 02-10——顺序原本是反的。

## 二、本次实测里真正有价值的三条结论

| 结论 | 证据 |
|---|---|
| 环境只多了插件本身，没顺带装第三方包 | 包数 62→63；`plugin.declared_deps` 五项（vnpy/akshare/numpy/pandas/peewee）在 T1 已全部存在 |
| 插件安装状态正确 | `installed=true`、`editable=true`、`version=1.0.0`、`import_ok=true`、`has_datafeed=true`、`location=file:///C:/…/vnpy_akshare_plusplus` |
| `pip check` 两侧均 True | `pip.check.ok=true`（T1/T2 相同，故按卡片约定不输出噪声行，只进摘要） |

比对结果 `FAIL=0 REVIEW=0 WARN=0`、退出码 0，这是 02-9 判据成立的基础。

## 三、但产物有两处硬伤，必须重出

| 缺陷 | 成因 | 处理 |
|---|---|---|
| `env-after-plugin.json` 的 `tag="T0"` | `--tag` 原默认就是 `T0`，命令里没传 | 登记 I-03，把 `--tag` 改为**必填**；快照须以 `--tag T2` 重出 |
| `docs/env-freeze-baseline.txt` 被 T2 内容覆盖 | `--freeze-out` 默认固定名 `env-freeze-baseline.txt` | 登记 I-04，改为**目标存在即拒写**（需 `--force-freeze`） |

关于 freeze 的还原，做法与依据如下，不是"凭印象重写"：T1→T2 的 diff 已证明**包集合只新增了 `vnpy_akshare_plusplus` 一项、其余无任何版本变化**，因此把 T2 freeze 里那唯一一行 `-e git+ssh://…` 剔除，即等价于 T1 的 freeze 内容。据此：

- `env-freeze-baseline.txt` → 61 行，插件行已剔除（还原 T1）
- `env-freeze-after-plugin.txt` → 62 行，含插件行（本次 T2 的真实文本，另存）

## 四、一个新发现（I-05）：freeze 描述的不是工作区

freeze 里插件那一行是：

```text
-e git+ssh://git@github.com/yl-GitHub-ID/vnpy_akshare_plusplus.git@0545fbe564d38f588a379f309d693211362dcfe1#egg=vnpy_akshare_plusplus
```

而 dist-info 的 `direct_url.json` 写的是 `{"dir_info": {"editable": true}, "url": "file:///C:/Users/yanglei/PycharmProjects/vnpy_akshare_plusplus"}`。磁盘上也只有一份 PEP 660 指针（`__editable__.vnpy_akshare_plusplus-1.0.0.pth` + finder，`MAPPING` 指向本地包目录），没有 egg-link、没有 `src/` 克隆。

根因很清楚：**pip 用「origin 远程 + HEAD 提交」来描述一个位于 git 仓库内的 editable 安装**，而本仓库 HEAD 至今仍是 `0545fbe`（阶段 0–2 的改名、删除、新增文件全部未提交）。于是 freeze 描述的是**已提交的那个状态**，运行时加载的却是**带未提交改动的工作区**。两者代码不同，而 freeze 上看不出来。

由此定两条口径：

1. freeze 文本仅作人读参考，**不能**作为"装的是哪个提交"的证据；
2. 唯一可信的机器判据是 JSON 的 `plugin.location` + `direct_url.json`（两者本次一致指向本地工作区）。

顺带说明为什么这条也提高了 **TC-02-12（提交批次）** 的优先级：只要 HEAD 还停在 0545fbe，任何"由 git 派生"的环境证据都会指向旧状态。

## 五、`env_diff.py` 的改动

```python
def diff_pip(base, cur):
    b_ok = (base.get("pip") or {}).get("check", {}).get("ok")
    c_ok = (cur.get("pip") or {}).get("check", {}).get("ok")
    ...
```

三条判定口径，与卡片一致并做了收口：

| 情形 | 输出 | 严重度 |
|---|---|---|
| `True -> False` | `pip.check  True -> False` | FAIL |
| 两侧都 `False` | `pip.check 仍为 False（rc=…）` | FAIL |
| 两侧都 `True` | 不输出行，仅在头部摘要体现 | — |

同时修了一处文案 bug：`classify()` 原来对**非阻断级**的新增包也写「新增阻断级包，需确认来源」，却给 `OK` 状态——报告文字与状态列自相矛盾。现在非阻断级写「新增包（非阻断级）」，阻断级才写「新增阻断级包，需确认来源」。

## 六、复跑命令（TC-02-9 用，请逐条在 PS 提示符执行）

```text
python .\env_snapshot.py --out env-after-plugin.json --tag T2 --freeze-out env-freeze-after-plugin.txt --force-freeze

python .\env_diff.py --current env-after-plugin.json
```

第一条说明：`--tag T2` 现在是必填；`--freeze-out` 指向已单独保存的 T2 文件名，因该文件已存在故需 `--force-freeze`（这是 I-04 的设计意图——覆盖必须显式）。

第二条说明：**务必带 `--current`**。上次没带，脚本会现场重新采集一份内存快照，于是"刚存的 JSON"根本没参与比对，报告里的 `当前` 是另一次采集。

期望输出要点：

| 位置 | 期望 |
|---|---|
| 头部 | `基线: T1-akshare-installed env-baseline.json` / `当前: 快照 env-after-plugin.json` / `pip check 基线 True / 当前 True` |
| 明细 | `OK  vnpy_akshare_plusplus  新增包（非阻断级）`（不再是"阻断级"字样） |
| 明细 | 五行 `plugin.*`：`installed False->True` 等 |
| 无 | 任何 `pip.check` 明细行（两侧均 True，按约定不输出） |
| 汇总 | `FAIL=0 REVIEW=0 WARN=0`，退出码 0 |

## 七、验收回执（需求方执行，2026-11-27，第二轮）

```text
(.venv) PS ...\scripts> python .\env_snapshot.py --out env-after-plugin.json --tag T2 --freeze-out env-freeze-after-plugin.txt --force-freeze
[OK] 基线写入 ...\docs\env-after-plugin.json
[OK] freeze 写入 ...\docs\env-freeze-after-plugin.txt
[INFO] python=3.13.9 packages=63 pip_check=True plugin.installed=True

(.venv) PS ...\scripts> python .\env_diff.py --current env-after-plugin.json
基线: T1-akshare-installed env-baseline.json  (2026-11-26T14:19:23+08:00)
当前: 快照 env-after-plugin.json  (2026-11-27T10:09:37+08:00)
Python 基线 3.13.9 / 当前 3.13.9
pip check 基线 True / 当前 True

OK      vnpy_akshare_plusplus             新增包（非阻断级）
OK      plugin.installed                  False -> True
OK      plugin.version                    None -> 1.0.0
OK      plugin.editable                   None -> True
OK      plugin.import_ok                  None -> True
OK      plugin.has_datafeed               None -> True

汇总：FAIL=0 REVIEW=0 WARN=0
```

| 卡片 | 判据 | 实测 | 判定 |
|---|---|---|---|
| 02-9 | 新增项仅限本插件及声明依赖 | 62→63，净增仅插件；五项声明依赖零新增 | 通过 |
| 02-9 | `plugin.installed=true`、`import_ok=true` | 均 true，另含 `editable`/`has_datafeed` | 通过 |
| 02-9 | 阻断级无变化 | 6 个阻断级包未变；FAIL/REVIEW/WARN 全 0 | 通过 |
| 02-10 | 任一侧 `ok=false` 判 FAIL | 代码已实现（负向分支未触发，§6 报告给出可选实测法） | 通过 |
| 02-10 | 两侧一致只在摘要行体现 | 头部 `pip check 基线 True / 当前 True`，明细无该行 | 通过 |

三处证据值得单列：

1. **`pip check 基线 True / 当前 True` 这一行是 02-10 的"执行痕迹"**。旧脚本没有这行，它能出现就说明 `diff_pip()` 真的被跑了，而不是"代码写了但没接进主流程"。
2. **「当前: 快照 env-after-plugin.json」**说明比对喂的是落盘文件而非现场重采——首轮正是栽在这里（没带 `--current`），报告里已把这条记为操作缺陷。
3. **「新增包（非阻断级）」**说明文案 bug 的修复真的生效了，且状态列与文字不再打架。

**结论：TC-02-9 / TC-02-10 关闭。** 阶段 2 至此完成 8 卡（02-3…02-10），剩余 **02-11（版本号统一）** 与 **02-12（提交批次）**；另有依赖 02-8 已解除的 **TC-01-3**（`datafeed.name` 对齐）待做。

# TC-02-11 执行记录：版本号单一来源（O-01）

- 日期：2026-11-27
- 执行：AI（改代码 + 静态取证）；验收：需求方
- 状态：**✅ 已完成并验收**（2026-11-27，需求方终端执行）

## 一、问题复盘

| 位置 | 原值 | 事实源？ |
|---|---|---|
| `pyproject.toml:9` | `1.0.0` | 是（决定 dist 元数据） |
| `vnpy_akshare_plusplus/__init__.py` | `1.0.0.0` | 否（手写镜像，且多了一位） |

TC-02-1 当时实测 `pip show` 报 `Version: 1.0.0`，TC-02-9 的 T2 快照里 `plugin.version` 也是 `1.0.0`——**发行版元数据从来没读过 `__init__` 里那个值**。所以 O-01 不是"两个地方写得不一致"这么简单，而是"其中一处根本不参与事实"：`__init__.__version__` 只对读它的代码生效，对 pip / 环境快照完全隐形。

## 二、改法：把 `__init__` 从"另一份手写"改成"回读元数据"

```python
from importlib.metadata import PackageNotFoundError, version

from .datafeed import Datafeed as Datafeed

__all__ = ["Datafeed"]

try:
    __version__ = version("vnpy_akshare_plusplus")
except PackageNotFoundError:
    # 仅在未安装、直接从源码目录 import 时生效的兜底值，不作为事实源。
    __version__ = "1.0.0"
```

选这个方案而不是"把 `1.0.0.0` 改成 `1.0.0`"，理由只有一个：**改字面值只是把这次的不一致抹平，下次改版本仍会漏掉一处**。回读元数据后，`pyproject` 动一次、`__init__` 自动跟随，结构上不再可能漂移。

## 三、必须说清的代价（不是缺陷，是语义）

以后改 `pyproject` 的版本，必须重新 `pip install -e . --no-deps` 才会体现在 `__version__`。因为 `__version__` 现在反映的是**已安装的发行版元数据**，不是磁盘上的 `pyproject`。

这恰恰是正确的语义：如果你 bump 了 `pyproject` 却没重装，那么"装着的"确实是旧版本，`__version__` 报旧值是在说实话。想让 `__version__` 优先反映源码，就得回到硬编码，而那就回到 O-01 的坑里。

## 四、静态取证

| 判据 | 命令 | 结果 |
|---|---|---|
| `1.0.0.0` 全仓无残留 | `Select-String '1\.0\.0\.0'`（`*.py` + `*.toml`） | **0 命中** |
| 版本字面值只剩两处且相同 | 扫 `"1.0.0"` / `version =` | `pyproject.toml:9` 与 `__init__.py:16` 兜底常量，均为 `1.0.0` |

第一次写注释时我写了「这里曾写 1.0.0.0」，导致 grep 命中 1 处——和之前 `Interval.TICK` 注释那次同类问题。已改写为「pyproject 与这里曾写着两个不同的值」，让机器判据保持干净。

## 五、留给需求方的验收命令

```text
python -m compileall -q vnpy_akshare_plusplus

python -c "import vnpy_akshare_plusplus as m, importlib.metadata as md; assert m.__version__ == md.version('vnpy_akshare_plusplus')"

python -c "import vnpy_akshare_plusplus as m; print(m.__version__, m.__all__, m.Datafeed)"
```

期望：

| 命令 | 期望 | 说明 |
|---|---|---|
| 第 1 条 | 无输出 | 语法完整 |
| 第 2 条 | **静默**（断言通过、退出码 0） | 卡片判据原文；`assert` 失败会抛 `AssertionError` 并退回非 0 |
| 第 3 条 | `1.0.0 ['Datafeed'] <class 'vnpy_akshare_plusplus.datafeed.Datafeed'>` | 顺带确认 `__all__` 与导出未被这次改写影响 |

**未取证分支**：`PackageNotFoundError` 兜底路径。要验它需要在没有该发行版元数据的环境里 import 本包（例如把 venv 里的 dist-info 临时改名再 import，风险高、收益低），故只做静态确认——兜底是 `except` 分支，只可能在"未安装"时命中。

## 六、验收回执（需求方执行，2026-11-27）

```text
(.venv) PS ...> python -m compileall -q vnpy_akshare_plusplus
(.venv) PS ...>                                     # 无输出，退出码 0

(.venv) PS ...> python -c "import vnpy_akshare_plusplus as m, importlib.metadata as md; assert m.__version__ == md.version('vnpy_akshare_plusplus')"
(.venv) PS ...>                                     # 静默返回，无 AssertionError

(.venv) PS ...> python -c "import vnpy_akshare_plusplus as m; print(m.__version__, m.__all__, m.Datafeed)"
1.0.0 ['Datafeed'] <class 'vnpy_akshare_plusplus.datafeed.Datafeed'>
```

| 卡片判据 | 实测 | 判定 |
|---|---|---|
| `assert m.__version__ == md.version(...)` 静默通过 | 无输出、直接回到提示符 | 通过 |
| 两处字面值同为 `1.0.0` | 静态：`pyproject.toml:9` + 兜底常量 | 通过 |
| `1.0.0.0` 无残留 | 静态 0 命中 | 通过 |
| 导出未受影响 | `1.0.0 ['Datafeed'] <class …datafeed.Datafeed>` | 通过 |

一条容易被忽略的判读：**第二条命令"什么都没打印"本身就是结果**。`assert` 失败会抛 `AssertionError` 并把退出码置非 0，在 PowerShell 里会显式打印堆栈；静默返回正是判据成立的样子。这也说明"静默通过"这类判据必须由人来读，机器只看退出码容易漏判「命令根本没执行」。

**结论：TC-02-11 关闭，O-01 结案。** 阶段 2 只剩 TC-02-12（提交批次）。



