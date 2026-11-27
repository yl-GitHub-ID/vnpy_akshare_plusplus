"""生成 vnpy 虚拟环境基线快照（TC-00-3 / T0-T2 通用）。

用法（必须用 vnpy_upstream 的 .venv 解释器，脚本不依赖当前工作目录）：
    python scripts/env_snapshot.py                  # 写 docs/env-baseline.json
    python scripts/env_snapshot.py --out env-after-akshare.json --tag T1
    python scripts/env_snapshot.py --no-freeze      # 只出 JSON，不出 freeze 文本

产物：
    docs/env-baseline.json        机器可读基线（含宿主包 + plugin 段）
    docs/env-freeze-baseline.txt  人读快照，仅取证用
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tomllib
from datetime import datetime, timezone
from importlib import import_module, metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
PLUGIN_DIST = "vnpy_akshare_plusplus"
PLUGIN_MODULE = "vnpy_akshare_plusplus"


def guard_interpreter() -> None:
    """解释器守卫：拒绝在 venv 之外执行，避免生成假基线（对应 R-06）。"""
    exe = Path(sys.executable).resolve()
    prefix = Path(sys.prefix).resolve()
    in_venv = sys.base_prefix != sys.prefix and (prefix.name == ".venv" or ".venv" in str(prefix))
    if not (in_venv and ".venv" in str(exe)):
        sys.stderr.write(
            "[FAIL] 解释器不是 vnpy 的虚拟环境，拒绝生成基线。\n"
            f"  当前解释器: {exe}\n"
            f"  sys.prefix : {prefix}\n"
            "  期望解释器: C:\\Users\\yanglei\\PycharmProjects\\vnpy_upstream\\.venv\\Scripts\\python.exe\n"
        )
        raise SystemExit(2)


def pipeline_check() -> dict:
    """pip check：只反映约束是否自洽，不反映版本是否漂移。"""
    proc = subprocess.run(
        [sys.executable, "-m", "pip", "check"],
        capture_output=True,
        text=True,
        check=False,
    )
    return {
        "ok": proc.returncode == 0,
        "returncode": proc.returncode,
        "output": (proc.stdout + proc.stderr).strip(),
    }


def pip_version() -> str | None:
    proc = subprocess.run(
        [sys.executable, "-m", "pip", "--version"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return None
    return proc.stdout.strip().split()[1] if proc.stdout.strip() else None


def collect_packages() -> dict[str, str]:
    packages: dict[str, str] = {}
    for dist in metadata.distributions():
        name = dist.metadata["Name"]
        if name:
            packages[name] = dist.version
    return dict(sorted(packages.items(), key=lambda kv: kv[0].lower()))


def read_declared_deps() -> list[str]:
    pyproject = ROOT / "pyproject.toml"
    if not pyproject.exists():
        return []
    try:
        data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
        return list(data.get("project", {}).get("dependencies", []))
    except Exception as exc:  # 解析失败不阻断快照
        return [f"<pyproject 解析失败: {exc}>"]


def collect_plugin() -> dict:
    """插件自身安装状态：editable / 版本 / 能否导入并暴露 Datafeed。"""
    info = {
        "installed": False,
        "distribution_name": None,
        "version": None,
        "editable": None,
        "location": None,
        "import_ok": None,
        "import_error": None,
        "has_datafeed": None,
        "declared_deps": read_declared_deps(),
    }
    try:
        dist = metadata.distribution(PLUGIN_DIST)
    except metadata.PackageNotFoundError:
        return info

    info["installed"] = True
    info["distribution_name"] = dist.metadata["Name"]
    info["version"] = dist.version

    direct_url = dist.read_text("direct_url.json")
    info["editable"] = False
    if direct_url:
        try:
            payload = json.loads(direct_url)
            info["editable"] = bool(payload.get("dir_info", {}).get("editable", False))
            info["location"] = payload.get("url")
        except json.JSONDecodeError:
            pass

    try:
        module = import_module(PLUGIN_MODULE)
        info["import_ok"] = True
        info["has_datafeed"] = hasattr(module, "Datafeed")
    except Exception as exc:  # 导入失败要留证据，不能静默
        info["import_ok"] = False
        info["import_error"] = f"{type(exc).__name__}: {exc}"
    return info


def collect() -> dict:
    return {
        "captured_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "python": {
            "version": ".".join(str(v) for v in sys.version_info[:3]),
            "executable": sys.executable,
            "implementation": sys.implementation.name,
        },
        "venv_prefix": sys.prefix,
        "pip": {"version": pip_version(), "check": pipeline_check()},
        "packages": collect_packages(),
        "plugin": collect_plugin(),
    }


def write_freeze(path: Path) -> bool:
    proc = subprocess.run(
        [sys.executable, "-m", "pip", "freeze"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        sys.stderr.write(f"[WARN] pip freeze 失败，跳过文本快照：{proc.stderr.strip()}\n")
        return False
    path.write_text(proc.stdout, encoding="utf-8")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="生成环境基线快照")
    parser.add_argument("--out", default="env-baseline.json", help="JSON 文件名（相对 docs/）")
    parser.add_argument("--freeze-out", default="env-freeze-baseline.txt", help="freeze 文件名（相对 docs/）")
    parser.add_argument("--tag", required=True, help="时间点标记，必填：T0/T1/T2/T3…（防止快照被误标成默认的 T0）")
    parser.add_argument("--no-freeze", action="store_true", help="跳过 freeze 文本")
    parser.add_argument("--force-freeze", action="store_true", help="允许覆盖已存在的 freeze 文本")
    args = parser.parse_args()

    guard_interpreter()

    # 二次采集（T1/T2/…）最容易犯的错就是复用一个固定文件名，把上一个时点的
    # 证据覆盖掉。freeze 是纯文本、无版本可回溯（docs/ 亦未纳入 git），所以
    # 覆盖前必须显式确认。
    freeze_path = DOCS / args.freeze_out
    if not args.no_freeze and freeze_path.exists() and not args.force_freeze:
        sys.stderr.write(
            f"[FAIL] freeze 目标已存在：{freeze_path.name}\n"
            "  该文件是历史时点的人读证据，覆盖即丢失。请改用 --freeze-out 指定新的文件名；\n"
            "  确需覆盖时加 --force-freeze。\n"
        )
        return 2

    payload = collect()
    payload["tag"] = args.tag

    DOCS.mkdir(parents=True, exist_ok=True)
    out_path = DOCS / args.out
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[OK] 基线写入 {out_path}")

    if not args.no_freeze:
        if write_freeze(freeze_path):
            print(f"[OK] freeze 写入 {freeze_path}")

    print(
        f"[INFO] python={payload['python']['version']} "
        f"packages={len(payload['packages'])} "
        f"pip_check={payload['pip']['check']['ok']} "
        f"plugin.installed={payload['plugin']['installed']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
