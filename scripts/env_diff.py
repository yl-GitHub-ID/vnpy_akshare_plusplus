"""对比当前环境与基线快照，给出可判定的结论（TC-00-3 / TC-01-2 / TC-02-9 / TC-02-10）。

比对三段：`packages`（版本清单）、`plugin`（本插件安装与导入状态）、
`pip.check`（依赖约束是否自洽，v2.26 补入，对应 I-01）。

用法：
    python scripts/env_diff.py                                   # 基线 vs 当前实况
    python scripts/env_diff.py --current env-after-plugin.json   # 基线 vs 指定快照
退出码：0 通过（可含 WARN）；1 存在 FAIL/REVIEW（阻断）；2 解释器或文件异常。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import env_snapshot

DOCS = Path(__file__).resolve().parents[1] / "docs"

BLOCKING = ["vnpy", "numpy", "pandas", "peewee", "tzlocal", "pyside6"]
SEVERITY_ORDER = {"FAIL": 3, "REVIEW": 2, "WARN": 1, "OK": 0}


def load_json(path: Path) -> dict:
    if not path.exists():
        sys.stderr.write(f"[FAIL] 找不到文件：{path}\n")
        raise SystemExit(2)
    return json.loads(path.read_text(encoding="utf-8"))


def version_key(raw: str) -> tuple:
    """把版本串切成可比较元组；非数字段退化为字符串比较。"""
    parts = re.split(r"[.\-+_]", raw or "")
    key: list[tuple[int, int, str]] = []
    for part in parts:
        if part.isdigit():
            key.append((0, int(part), ""))
        else:
            key.append((1, 0, part.lower()))
    return tuple(key)


def classify(name: str, before: str | None, after: str | None) -> tuple[str, str]:
    blocking = name.lower() in BLOCKING
    if before is None and after is None:
        return "OK", ""
    if before is None:
        # 注意：note 必须跟着判定走。非阻断级的新增包不能写成"阻断级"，否则
        # 报告文字与状态列自相矛盾，读表的人会误判。
        if blocking:
            return "REVIEW", "新增阻断级包，需确认来源"
        return "OK", "新增包（非阻断级）"
    if after is None:
        return ("FAIL" if blocking else "WARN"), "包被移除"
    if before == after:
        return "OK", ""

    b_key, a_key = version_key(before), version_key(after)
    if a_key == b_key:
        return "OK", "版本串不同但排序等价"
    if a_key < b_key:
        return ("FAIL" if blocking else "WARN"), f"降级 {before} -> {after}"

    base_major = re.split(r"[.\-+_]", before)[0]
    new_major = re.split(r"[.\-+_]", after)[0]
    if base_major != new_major:
        return "REVIEW", f"跨主版本升级 {before} -> {after}"
    return "OK", f"升级 {before} -> {after}"


def diff_plugin(base: dict, cur: dict) -> list[tuple[str, str, str]]:
    rows: list[tuple[str, str, str]] = []
    b, c = base.get("plugin", {}), cur.get("plugin", {})
    if b.get("installed") != c.get("installed"):
        rows.append(("plugin.installed", f"{b.get('installed')} -> {c.get('installed')}", "OK"))
    for field in ("version", "editable", "import_ok", "has_datafeed"):
        if b.get(field) != c.get(field):
            severity = "OK"
            if field == "import_ok" and c.get("import_ok") is False:
                severity = "FAIL"
            if field == "has_datafeed" and c.get("has_datafeed") is False:
                severity = "FAIL"
            rows.append((f"plugin.{field}", f"{b.get(field)} -> {c.get(field)}", severity))
    if not c.get("installed") and c.get("import_ok") is False:
        rows.append(("plugin.import", "已安装但导入失败", "FAIL"))
    return rows


def diff_pip(base: dict, cur: dict) -> list[tuple[str, str, str]]:
    """比对 pip check（TC-02-10 补的欠账，对应 I-01）。

    判定口径：**任一侧 ok=False 即 FAIL**。理由：`pip check` 报 false 说明当前
    环境的依赖约束已经不自洽（缺包或版本冲突），此时无论"是从 True 变 False"
    还是"两边都 False"，都不该进下一阶段。

    为什么要单独比一段：`packages` 段只看"装了什么版本"，看不出"版本之间打不
    打架"。pip check 是唯一能反映约束自洽性的信号，漏掉它，环境快照就只是
    一份清单而不是一份体检报告。
    """
    rows: list[tuple[str, str, str]] = []
    b = (base.get("pip") or {}).get("check") or {}
    c = (cur.get("pip") or {}).get("check") or {}
    b_ok, c_ok = b.get("ok"), c.get("ok")
    if b_ok is None and c_ok is None:
        return rows
    if b_ok != c_ok:
        severity = "FAIL" if c_ok is False else "OK"
        rows.append(("pip.check", f"{b_ok} -> {c_ok}", severity))
    elif c_ok is False:
        # 两侧都 false：没有"变化"，但状态本身不通过，必须显形
        rows.append(("pip.check", f"仍为 False（rc={c.get('returncode')}）", "FAIL"))
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description="环境基线比对")
    parser.add_argument("--baseline", default="env-baseline.json")
    parser.add_argument("--current", default=None, help="另一份快照；缺省则现场采集")
    args = parser.parse_args()

    base = load_json(DOCS / args.baseline)
    if args.current:
        cur = load_json(DOCS / args.current)
    else:
        env_snapshot.guard_interpreter()
        cur = env_snapshot.collect()

    base_pkgs: dict[str, str] = base.get("packages", {})
    cur_pkgs: dict[str, str] = cur.get("packages", {})

    rows = []
    for name in sorted(set(base_pkgs) | set(cur_pkgs), key=str.lower):
        severity, note = classify(name, base_pkgs.get(name), cur_pkgs.get(name))
        if severity == "OK" and not note:
            continue
        rows.append((name, note, severity))

    plugin_rows = diff_plugin(base, cur)
    pip_rows = diff_pip(base, cur)
    all_rows = rows + plugin_rows + pip_rows

    print(f"基线: {base.get('tag', '?')} {args.baseline}  ({base.get('captured_at')})")
    print(f"当前: {'快照 ' + args.current if args.current else '实况采集'}  ({cur.get('captured_at')})")
    print(f"Python 基线 {base.get('python', {}).get('version')} / 当前 {cur.get('python', {}).get('version')}")
    print(f"pip check 基线 {base.get('pip', {}).get('check', {}).get('ok')} / 当前 {cur.get('pip', {}).get('check', {}).get('ok')}")
    print("")

    if not all_rows:
        print("无差异：环境与基线一致。")
        return 0

    print(f"{'状态':<8}{'对象':<34}{'变化'}")
    print("-" * 78)
    for name, note, severity in all_rows:
        print(f"{severity:<8}{name:<34}{note}")

    worst = max([SEVERITY_ORDER.get(sev, 0) for _, _, sev in all_rows] + [0])
    fails = sum(1 for _, _, sev in all_rows if sev == "FAIL")
    reviews = sum(1 for _, _, sev in all_rows if sev == "REVIEW")
    warns = sum(1 for _, _, sev in all_rows if sev == "WARN")
    print("")
    print(f"汇总：FAIL={fails} REVIEW={reviews} WARN={warns}")

    if worst >= SEVERITY_ORDER["REVIEW"]:
        print("结论：不通过（存在阻断级变化或需人工确认项），禁止进入下一阶段。")
        return 1
    print("结论：通过（仅 WARN 或无变化）。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
