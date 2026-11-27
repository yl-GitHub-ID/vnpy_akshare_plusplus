# 插件 editable 安装后的环境比对结论（TC-02-9 / TC-02-10）

> 交付物编号：TC-02-9
> 执行日期：2026-11-27
> 执行方式：人工（AI 侧受 R-08 限制，无法代跑 Python；本文件由 AI 依据回贴输出整理）

## 1. 执行信息

| 项 | 值 |
|---|---|
| 采集命令 | `python .\env_snapshot.py --out env-after-plugin.json --tag T2 --freeze-out env-freeze-after-plugin.txt --force-freeze` |
| 比对命令 | `python .\env_diff.py --current env-after-plugin.json` |
| 工作目录 | `C:\Users\yanglei\PycharmProjects\vnpy_akshare_plusplus\scripts` |
| 解释器 | `python`（终端已激活 `(.venv)`，Python 3.13.9） |
| 基线文件 | `docs/env-baseline.json`，`tag = T1-akshare-installed`，采集于 `2026-11-26T14:19:23+08:00` |
| 当前文件 | `docs/env-after-plugin.json`，`tag = T2`，采集于 `2026-11-27T10:09:37+08:00` |
| 与基线间隔 | 约 19 小时 50 分 |

> 本次为**第二次**采集。首轮命令漏了 `--tag T2` 与 `--freeze-out`，导致快照被标成 `T0`、T1 的 freeze 文本被覆盖（登记 I-03 / I-04，已在 v2.26 修脚本并把两处产物纠正）。

### 原始输出

```text
(.venv) PS ...\scripts> python .\env_snapshot.py --out env-after-plugin.json --tag T2 --freeze-out env-freeze-after-plugin.txt --force-freeze
[OK] 基线写入 C:\Users\yanglei\PycharmProjects\vnpy_akshare_plusplus\docs\env-after-plugin.json
[OK] freeze 写入 C:\Users\yanglei\PycharmProjects\vnpy_akshare_plusplus\docs\env-freeze-after-plugin.txt
[INFO] python=3.13.9 packages=63 pip_check=True plugin.installed=True

(.venv) PS ...\scripts> python .\env_diff.py --current env-after-plugin.json
基线: T1-akshare-installed env-baseline.json  (2026-11-26T14:19:23+08:00)
当前: 快照 env-after-plugin.json  (2026-11-27T10:09:37+08:00)
Python 基线 3.13.9 / 当前 3.13.9
pip check 基线 True / 当前 True

状态      对象                                变化
------------------------------------------------------------------------------
OK      vnpy_akshare_plusplus             新增包（非阻断级）
OK      plugin.installed                  False -> True
OK      plugin.version                    None -> 1.0.0
OK      plugin.editable                   None -> True
OK      plugin.import_ok                  None -> True
OK      plugin.has_datafeed               None -> True

汇总：FAIL=0 REVIEW=0 WARN=0
结论：通过（仅 WARN 或无变化）。
```

## 2. 判定

| 维度 | 结果 |
|---|---|
| 退出码 | 0（通过） |
| FAIL / REVIEW / WARN | 0 / 0 / 0 |
| 阻断级 6 包（vnpy / numpy / pandas / peewee / tzlocal / PySide6） | 全部未变 |
| Python 解释器 | 3.13.9 / 3.13.9，一致 |
| 包总数 | 62（T1）→ 63（T2），净增 1 |
| `pip.check` | 基线 `True` / 当前 `True`，头部已显式打印 |
| `plugin` 段 | `installed=false → true`、`editable=null → true`、`version=null → 1.0.0`、`import_ok=null → true`、`has_datafeed=null → true` |

**结论：通过。** 新增的 1 个包就是插件自身，没有顺带引入任何第三方包；阻断级依赖零变动。

## 3. 新增包登记（T1 → T2）

| # | 包 | 版本 | 来源 | 判据 |
|---|---|---|---|---|
| 1 | vnpy_akshare_plusplus | 1.0.0 | `pip install -e .`（TC-02-1） | `location=file:///C:/Users/yanglei/PycharmProjects/vnpy_akshare_plusplus`，`editable=true` |

声明依赖五项，**全部在 T1 已存在，本次未新增**：

| 依赖约束 | T1 版本 | 是否变动 |
|---|---|---|
| `vnpy>=4.5.0,<4.6` | 4.5.0 | 否 |
| `akshare>=1.20.70,<1.21` | 1.20.70 | 否 |
| `numpy>=2.0` | 2.5.5 | 否 |
| `pandas>=2.0` | 3.1.1 | 否 |
| `peewee>=3.17` | 4.5.3 | 否 |

这正是 TC-02-9 判据「新增项仅限本插件及声明依赖」成立的方式：**新增项只有插件本身，声明依赖零新增**。

## 4. 附带结论

1. **TC-02-10 的 `pip.check` 比对已生效**：头部固定打印 `pip check 基线 True / 当前 True`，这一行在旧脚本中不存在，是新增代码路径被真实执行的直接证据。两侧同为 `True` 时按卡片约定不输出明细行，避免噪声。
2. **文案 bug 修复已生效**：新增包那一行从「新增阻断级包，需确认来源」变为「新增包（非阻断级）」，与 `OK` 状态一致。
3. **`--current` 必须显式传**。首轮比对没带该参数，脚本会现场重新采集一份内存快照，刚保存的 JSON 根本不参与比对；本轮带上了，头部「当前: 快照 env-after-plugin.json」即证明走的是文件路径。
4. **freeze 文本不能当提交证据（I-05）**。T2 freeze 中插件被记为 `-e git+ssh://…@0545fbe#egg=vnpy_akshare_plusplus`，而 `direct_url.json` 为 `file:///C:/…`；原因是 pip 用 origin 远程 + HEAD 提交描述 git 仓库内的 editable 安装，而 HEAD 仍停在 `0545fbe`（阶段 0–2 改动全部未提交）。运行时加载的是含未提交改动的工作区，freeze 描述的是已提交状态。

## 5. 遗留与建议

| 编号 | 事项 | 建议 | 归属 |
|---|---|---|---|
| O-01 | `plugin.version=1.0.0` 与 `__init__.__version__="1.0.0.0"` 不一致 | 统一版本号来源，`pyproject` 为单一事实源 | TC-02-11 |
| I-05 | freeze 的 VCS 描述与工作区不一致 | 提交阶段 0–2 产物，让 HEAD 与工作区对齐；此后 freeze 才可作参考 | TC-02-12 |
| — | 负向路径未被实测（`pip.check.ok=false` 时是否真判 FAIL） | 可用一份现造的快照做负向测试，见 §6 | 可选 |

## 6. 负向测试（可选，验证 FAIL 分支）

`pip.check` 的 FAIL 分支在本轮未被触发（两侧都 `True`）。若要把「任一侧 `false` 判 FAIL」也变成实测而非推断，可在 `docs/` 下临时造一份快照，跑完即删：

```text
python -c "import json,pathlib; p=pathlib.Path('..')/'docs'/'env-after-plugin.json'; d=json.loads(p.read_text('utf-8')); d['pip']['check']['ok']=False; (pathlib.Path('..')/'docs'/'env-neg.json').write_text(json.dumps(d,ensure_ascii=False),'utf-8')"

python .\env_diff.py --current env-neg.json

Remove-Item ..\docs\env-neg.json
```

期望：出现 `FAIL pip.check True -> False`，汇总 `FAIL=1`，`结论：不通过…`，退出码 1。

## 7. 验收签字

| 卡片 | 判据 | 结果 |
|---|---|---|
| TC-02-9 | diff 新增项仅限本插件及声明依赖 | ✅ 净增 1 包 = 插件；五项声明依赖零新增 |
| TC-02-9 | `plugin.installed=true`、`import_ok=true` | ✅ 另含 `has_datafeed=true`、`editable=true` |
| TC-02-9 | 阻断级无变化 | ✅ 6 个阻断级包全部未变，FAIL/REVIEW/WARN 全 0 |
| TC-02-10 | 任一侧 `ok=false` 判 FAIL | ✅ 代码已实现（负向路径见 §6，可选实测） |
| TC-02-10 | 两侧一致时只在摘要行体现 | ✅ 头部一行，明细无 `pip.check` 行 |
| 交付物 | 本文件 + `docs/env-after-plugin.json` + `docs/env-freeze-after-plugin.txt` | ✅ |

**判定：TC-02-9 与 TC-02-10 通过。**
