from importlib.metadata import PackageNotFoundError, version

from .datafeed import Datafeed as Datafeed


__all__ = ["Datafeed"]


# 版本号的唯一事实源是 pyproject.toml 的 [project].version。
# 已安装（含 editable）时从发行版元数据回读，避免"两处手写、两边漂移"
# ——这正是 O-01 的根因：pyproject 与这里曾写着两个不同的值（见 TC-02-11）。
try:
    __version__ = version("vnpy_akshare_plusplus")
except PackageNotFoundError:
    # 仅在未安装、直接从源码目录 import 时生效的兜底值，不作为事实源。
    __version__ = "1.0.0"
