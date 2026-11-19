#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""utils.physics —— 本次实验的公式，登记进注册表供批量计算复用。

内含：
  * ``apex_angle``      棱脊分束法测三棱镜顶角（含周角补偿）
  * ``apex_angle_auto`` 同上，但按"取小角"自动判断是否需要补偿
  * ``apex_angle_uB``   该公式的 B 类不确定度（由仪器允差传播）

公式（讲义）::

    ∠A = (|θ_R1 - θ_L1| + |θ_R2 - θ_L2|) / 4

分母 4 来自两次平均：两游标窗取平均消除偏心差，两方位转角取平均。
θ_L1 小于 θ_R1 时需作周角补偿（+360°），即按 θ_L1 + 2π 参与运算。
"""

from __future__ import annotations

import math

from .formulas import (
    ARCSEC_PER_DEG,
    FULL_CIRCLE_ARCSEC,
    ARCSEC_PER_MIN,
    register_formula,
    dms_to_arcsec,
    format_dms,
)

__all__ = [
    "apex_angle",
    "apex_angle_auto",
    "apex_angle_uB",
    "parse_apex_inputs",
    "APEX_INPUT_COLS",
]

#: 该实验数据表里参与计算的列（顺序即公式位置参数顺序）
APEX_INPUT_COLS = ("L1", "L2", "R1", "R2")


@register_formula("apex_angle")
def apex_angle(L1, L2, R1, R2, compensate: bool = True):
    """棱脊分束法三棱镜顶角。

    参数均为同一单位的**角度读数**（推荐整数角秒），
    ``compensate=True`` 时给 θ_L1 加一个周角。

    返回
    ----
    (apex, d1, d2, compensated_L1)  —— 顶角与两个方位差、补偿后的 θ_L1。
    """
    l1 = float(L1) + (FULL_CIRCLE_ARCSEC if compensate else 0.0)
    d1 = abs(float(R1) - l1)
    d2 = abs(float(R2) - float(L2))
    return (d1 + d2) / 4.0, d1, d2, l1


@register_formula("apex_angle_auto")
def apex_angle_auto(L1, L2, R1, R2):
    """同 ``apex_angle``，但自动判断是否需要周角补偿。

    取"补偿 / 不补偿"两种算法中顶角较小的那个（顶角必然 < 180°，
    另一分支会得到 360° 减去它的结果）。
    """
    a_yes, *_ = apex_angle(L1, L2, R1, R2, compensate=True)
    a_no, *_ = apex_angle(L1, L2, R1, R2, compensate=False)
    return a_yes if a_yes <= a_no else a_no


@register_formula("apex_angle_uB")
def apex_angle_uB(tolerance: float = 60.0) -> float:
    """顶角公式的 B 类不确定度（单组），与 ``apex_angle`` 同单位。

    由 ∠A = (|R1-L1| + |R2-L2|)/4 对四个读数求偏导，偏导绝对值均为 1/4，
    读数各含仪器允差 Δ（均匀分布），故::

        u_B = sqrt(4) * (1/4) * Δ/sqrt(3) = Δ / (2*sqrt(3))

    默认 Δ = 1′ = 60″。
    """
    return tolerance / (2 * math.sqrt(3))


def parse_apex_inputs(row, *, cols=APEX_INPUT_COLS) -> tuple[int, int, int, int]:
    """把一行的 ``L1/L2/R1/R2`` 角度字面量解析成整数角秒元组。

    配合 ``utils.table.compute_column(..., inputs=cols, raw=True)`` 使用，
    可直接吃 ``81°17′`` 这类字符串。
    """
    return tuple(dms_to_arcsec(row[c]) for c in cols)  # type: ignore[return-value]


# 便于在脚本里直接引用单位常量
ARCSEC_PER_MIN_ = ARCSEC_PER_MIN
ARCSEC_PER_DEG_ = ARCSEC_PER_DEG
