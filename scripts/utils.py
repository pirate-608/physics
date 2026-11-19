#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""utils —— 兼容入口。

真正的实现在 ``utils/`` 包里（io / table / formulas / uncertainty / physics）。
保留这个文件是为了支持 ``import utils`` 和 ``from utils import ...`` 两种写法，
即使把 utils/ 目录整体拷贝到 notebook 下也能直接用。
"""

from __future__ import annotations

import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
# 包内做相对导入时要求 utils/ 的父目录在 sys.path 上
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from utils import *  # noqa: E402,F401,F403
from utils import (  # noqa: E402,F401
    __version__,
    formulas,
    io,
    physics,
    table,
    uncertainty,
)

__all__ = [
    "io", "table", "formulas", "uncertainty", "physics",
    "load_csv", "save_csv", "as_float",
    "compute_column", "compute", "apply_formula",
    "register_formula",
    "std_dev", "std_error", "type_a", "type_b", "combine",
    "round_sig", "UncertaintyResult", "analyze",
    "format_uncertainty", "relative_uncertainty", "arcsec_result",
]
