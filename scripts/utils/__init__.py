#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""utils —— 物理实验数据处理的通用工具包。

四个模块各管一件事，可单独引用：

===============  ====================================================
``utils.io``     CSV 数据表格加载与保存（pandas）
``utils.table``  按公式批量计算并写回数据行
``utils.formulas`` 公式工具函数 + 公式注册表（度分秒/三角/拟合）
``utils.uncertainty`` 标准差与不确定度（A 类/B 类/合成/报告取整）
``utils.physics`` 本次实验的具体公式（登记进注册表）
===============  ====================================================

典型用法::

    from utils import load_csv, compute, formulas, uncertainty, physics

    df = load_csv("data/raw/lab1/lab1_apex_angle.csv")
    df = compute(df, "apex_angle", physics.APEX_INPUT_COLS,
                 result_col="A", outputs=("A", "d1", "d2", "L1_comp"))
    print(uncertainty.arcsec_result(
        uncertainty.analyze(df["A"], tolerance=60, unit="″", scale=60, step=1)))
"""

from __future__ import annotations

from . import formulas, io, physics, table, uncertainty
from .formulas import register_formula
from .io import as_float, load_csv, save_csv
from .table import apply_formula, compute, compute_column
from .uncertainty import (
    UncertaintyResult,
    analyze,
    arcsec_result,
    combine,
    format_uncertainty,
    relative_uncertainty,
    round_sig,
    std_dev,
    std_error,
    type_a,
    type_b,
)

__all__ = [
    # 子模块
    "io", "table", "formulas", "uncertainty", "physics",
    # io
    "load_csv", "save_csv", "as_float",
    # table
    "compute_column", "compute", "apply_formula",
    # formulas
    "register_formula",
    # uncertainty
    "std_dev", "std_error", "type_a", "type_b", "combine",
    "round_sig", "UncertaintyResult", "analyze",
    "format_uncertainty", "relative_uncertainty", "arcsec_result",
]

__version__ = "0.1.0"
