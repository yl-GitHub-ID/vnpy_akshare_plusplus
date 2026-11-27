# 装 akshare 后的环境比对结论（TC-01-2）

> 交付物编号：TC-01-2
> 执行日期：2026-11-26
> 执行方式：人工（AI 侧受 R-08 限制，无法代跑 Python）

## 1. 执行信息

| 项 | 值 |
|---|---|
| 命令 | `python .\env_diff.py` |
| 工作目录 | `C:\Users\yanglei\PycharmProjects\vnpy_akshare_plusplus\scripts` |
| 解释器 | `python`（终端已激活 `(.venv)`，Python 3.13.9） |
| 基线文件 | `docs/env-baseline.json`，`tag = T1-akshare-installed`，采集于 `2026-11-26T14:19:23+08:00` |
| 比对时点 | 实况采集，`2026-11-26T15:07:37+08:00` |
| 与基线间隔 | 48 分钟 |

### 原始输出

```text
基线: T1-akshare-installed env-baseline.json  (2026-11-26T14:19:23+08:00)
当前: 实况采集  (2026-11-26T15:07:37+08:00)
Python 基线 3.13.9 / 当前 3.13.9

无差异：环境与基线一致。
```

## 2. 判定

| 维度 | 结果 |
|---|---|
| 退出码 | 0（通过） |
| FAIL（阻断级降级 / 阻断级包被移除） | 0 |
| REVIEW（跨主版本升级 / 新增阻断级包） | 0 |
| WARN（非阻断级降级或移除） | 0 |
| 阻断级 6 包（vnpy / numpy / pandas / peewee / tzlocal / PySide6） | 全部原版本，未变 |
| Python 解释器 | 基线 3.13.9 / 当前 3.13.9，一致 |
| `plugin` 段 | 两侧均 `installed=false`，无变化 |

**结论：通过。** akshare 的装入未触动 vnpy 数值栈，`R-01`（akshare 装坏数值栈）未发生，可进入下一阶段。

## 3. 新增包清单（T0 → T1 登记）

基线 `T1` 与 `T0` 的差异不再由 `env_diff.py` 直接给出（基线已在 T1）。以下清单取自 `site-packages` 下各 `*.dist-info` 的创建时间（13:15:47–13:15:58 批次），与 `env-baseline.json` 中的版本交叉核对。

| # | 包 | 版本 | 来源 |
|---|---|---|---|
| 1 | akshare | 1.20.70 | 直接安装 |
| 2 | beautifulsoup4 | 4.15.0 | akshare 依赖 |
| 3 | lxml | 6.1.3 | akshare 依赖 |
| 4 | curl_cffi | 0.17.0 | akshare 依赖 |
| 5 | html5lib | 1.1 | akshare 依赖 |
| 6 | soupsieve | 4.1.3 | beautifulsoup4 依赖 |
| 7 | webencodings | 0.6.1 | html5lib 依赖 |
| 8 | xlrd | 2.0.2 | akshare 依赖 |
| 9 | openpyxl | 3.1.5 | akshare 依赖 |
| 10 | et_xmlfile | 2.0.0 | openpyxl 依赖 |
| 11 | mini-racer | 0.14.1 | akshare 依赖（模块名 `py_mini_racer`） |
| 12 | six | 1.17.0 | 传递依赖 |
| 13 | typing_extensions | 4.16.0 | 传递依赖 |

包总数：49（装前）→ 62（装后），净增 13；移除 0。

### 命名坑记录

`mini-racer` 的 PyPI 包名与实际模块名不一致：包名 `mini-racer`，`top_level.txt` 为 `py_mini_racer`。仅按目录名 `mini_racer` 判断会误报“缺依赖”。后续排查依赖时以 `top_level.txt` 或 `RECORD` 为准，不以包名字面匹配。

## 4. 附带结论

1. **`env_diff.py` 首次执行通过**，输出与文件系统事实一致（无误报、无漏报迹象）。这补强了 `TC-00-3` 因“自比对豁免”遗留的脚本可靠性疑虑——比对引擎在“零差异”这一路径上已被验证。
2. **`pip check` 未出现在本次输出中**。`env_diff.py` 只比对 `packages` 与 `plugin` 两段，不比对 `pip.check`。当前可用的 `pip check` 证据仍是 `env-baseline.json` 中的 `ok=true`（T1 时点）与 TC-01-1 的人工判定，本次 15:07 的实况未记录。

## 5. 遗留与建议

| 编号 | 事项 | 建议 | 归属 |
|---|---|---|---|
| I-01 | `env_diff.py` 不打印 `pip check` 对比 | 在 `TC-02-9`（T2 快照）之前，让 `env_diff.py` 输出两侧 `pip.check` 状态并在 `ok=false` 时判 FAIL | 阶段 2 增强项 |
| I-02 | 本次实况未落盘为快照文件 | 无需补，`T2` 会在插件 editable 安装后正式采集 | — |

> I-01 不影响 TC-01-2 的验收：本卡的 `pip check` 判据由 T1 基线与人工 `import` 实测覆盖，环境自 13:15 起无任何包变动（本次 diff 已证明）。

## 6. 验收签字

| 项 | 内容 |
|---|---|
| 判据 1：`env_diff.py` 无阻断级降级 | ✅ FAIL=0、REVIEW=0 |
| 判据 2：新增包清单已登记 | ✅ 13 包见 §3 |
| 判据 3：`pip check` 通过 | ✅ T1 基线 `ok=true`；本次 diff 证明期间无变动 |
| 交付物 | 本文件 `docs/env-diff-after-akshare.md` |
| 判定 | **通过** |
