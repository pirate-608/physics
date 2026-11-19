#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""utils.uncertainty —— 标准差与不确定度工具。

约定（大学物理实验常用）：
  * A 类：由测量列的分散性估计，``u_A = s / sqrt(n)``，``s`` 为贝塞尔标准差；
  * B 类：由仪器允差 Δ 估计，均匀分布 ``u_B = Δ / sqrt(3)``；
    若公式含 m 个同类读数（各偏导绝对值相同），则 ``u_B = sqrt(m)·Δ/sqrt(3)``；
  * 合成：``u_C = sqrt(u_A² + u_B²)``；
  * 报告：不确定度取 1 位有效数字、进位保留至分，测量值末位与之对齐。

注意：``u_A`` 反映的是**测量的重复性**，它只能靠增加测量次数（∝ 1/sqrt(n)）
减小，不是"数据有错"。本模块只做计算与呈现，不判断数据好坏。
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Iterable, Sequence

import numpy as np

from .formulas import (
    ARCSEC_PER_DEG,
    ARCSEC_PER_MIN,
    format_dms,
)

__all__ = [
    "std_dev",
    "std_error",
    "type_a",
    "type_b",
    "combine",
    "round_sig",
    "round_half_up",
    "round_to_step",
    "UncertaintyResult",
    "analyze",
    "format_uncertainty",
    "relative_uncertainty",
]

# --------------------------------------------------------------------------- #
# 基础统计
# --------------------------------------------------------------------------- #
def std_dev(values: Iterable[float], *, ddof: int = 1) -> float:
    """样本标准差（贝塞尔，ddof=1）。数据不足 2 个时返回 0.0。"""
    a = np.asarray(list(values), dtype=float)
    a = a[~np.isnan(a)]
    if a.size < 2:
        return 0.0
    return float(np.std(a, ddof=ddof))


def std_error(values: Iterable[float], *, ddof: int = 1) -> float:
    """平均值的标准误差 ``s / sqrt(n)``，即 A 类不确定度。"""
    a = np.asarray(list(values), dtype=float)
    a = a[~np.isnan(a)]
    if a.size < 2:
        return 0.0
    return std_dev(a, ddof=ddof) / math.sqrt(a.size)


def type_a(values: Iterable[float], *, ddof: int = 1) -> float:
    """A 类不确定度（= 平均值的标准误差）。"""
    return std_error(values, ddof=ddof)


def type_b(tolerance: float, *, terms: int = 1, divisor: float = math.sqrt(3)) -> float:
    """B 类不确定度。

    参数
    ----
    tolerance : 仪器允差 Δ（与数据同单位）。
    terms : 公式中独立同类读数的个数 m。例如顶角公式
        ``(|R1-L1| + |R2-L2|)/4`` 中四个偏导绝对值均为 1/4，
        故 ``terms=1`` 时按 ``Δ/(2√3)`` 计——把偏导系数乘进来即可：
        ``type_b(1*60, terms=4)`` 需自行除以系数，故更推荐显式写
        ``type_b(delta/(2*3**0.5))``。此处 terms 仅用于"m 个同精度读数直接相加"
        的简单情形 ``sqrt(m)·Δ/sqrt(3)``。
    divisor : 分布因子，均匀分布为 sqrt(3)，正态分布取 3。
    """
    return math.sqrt(terms) * tolerance / divisor


def combine(*components: float) -> float:
    """合成不确定度：各分量平方和开根。"""
    return math.sqrt(sum(float(c) ** 2 for c in components))


# --------------------------------------------------------------------------- #
# 取整与呈现
# --------------------------------------------------------------------------- #
def round_half_up(value: float) -> int:
    """四舍五入到整数，避免 Python 的银行家舍入。"""
    if not math.isfinite(value):
        raise ValueError(f"无法取整: {value!r}")
    return int(math.floor(value + 0.5))


def round_to_step(value: float, step: float) -> float:
    """按步长四舍五入（例如 step=60 角秒即"进位到分"）。

    先做除法再取整最后乘回来，避免 ``v/step*step`` 的浮点毛刺。
    """
    if step <= 0:
        raise ValueError(f"step 必须为正: {step!r}")
    if not math.isfinite(value):
        return value
    return round_half_up(value / step) * step


def round_sig(value: float, digits: int = 1) -> float:
    """保留 digits 位有效数字。

    注意量级：``round_sig(322.28) -> 300.0``（3x10^2），
    而不是把 10^2 当成最低位。
    """
    if value == 0 or not math.isfinite(value):
        return 0.0
    exponent = math.floor(math.log10(abs(value))) - (digits - 1)
    return round_to_step(value, 10.0 ** exponent)


# --------------------------------------------------------------------------- #
# 结果对象
# --------------------------------------------------------------------------- #
@dataclass
class UncertaintyResult:
    """一次测量结果的完整不确定度信息。"""

    mean: float
    u_a: float = 0.0
    u_b: float = 0.0
    n: int = 1
    unit: str = ""
    scale: float = 1.0                      # 报告单位换算（角秒→分 用 60）
    step: float = 1.0                       # 报告时不确定度进位到该步长
    values: Sequence[float] = field(default_factory=tuple)

    @property
    def u_c(self) -> float:
        """合成不确定度（原始单位）。"""
        return combine(self.u_a, self.u_b)

    @property
    def std(self) -> float:
        """样本标准差（原始单位）。"""
        return std_dev(self.values) if self.values else 0.0

    @property
    def u_report(self) -> float:
        """报告用的不确定度：1 位有效数字后进位到 step（单位 = 原单位/scale）。"""
        u = round_sig(self.u_c, 1) / self.scale
        return max(self.step, math.ceil(u / self.step) * self.step)

    @property
    def report_step(self) -> float:
        """测量值应修约到的步长（报告单位）= 不确定度末位所在的位。

        例如 u=5′（1 位有效数字）时步长为 1′；u=0.08° 时步长为 0.01°。
        注意不能用 u 本身当步长——那样会把均值修约到 5′ 的整数倍，
        末位对不齐。
        """
        u = self.u_report
        if u <= 0:
            return self.step
        places = math.floor(math.log10(u))          # 5 -> 0, 0.08 -> -2
        return 10.0 ** places

    @property
    def mean_report(self) -> float:
        """报告用的测量值：末位与不确定度对齐（按 report_step 修约）。"""
        step = self.report_step * self.scale        # 换算回原始单位
        return round_to_step(self.mean, step) / self.scale

    @property
    def relative(self) -> float:
        """相对不确定度 u_C / |mean|。"""
        return self.u_c / abs(self.mean) if self.mean else float("nan")

    def __str__(self) -> str:
        return format_uncertainty(self.mean_report, self.u_report, self.unit)


def analyze(
    values: Iterable[float],
    *,
    tolerance: float | None = None,
    terms: int = 1,
    udivisor: float = math.sqrt(3),
    unit: str = "",
    scale: float = 1.0,
    step: float = 1.0,
    b_override: float | None = None,
) -> UncertaintyResult:
    """对一列重复测量值做完整的 A/B 类与合成不确定度分析。

    参数
    ----
    values : 重复测量值（原始单位，如角秒）。
    tolerance : 仪器允差 Δ（原始单位）；为 None 且未给 b_override 时 u_B=0。
    terms : B 类的同类读数个数（见 ``type_b``）。
    b_override : 直接指定 u_B，忽略 tolerance/terms。
    unit : 报告单位字符串，如 ``"′"``。
    scale : 报告单位 = 原始单位 / scale（角秒→分：scale=60）。
    step : 报告时不确定度进位到的步长（以报告单位计）。

    返回
    ----
    UncertaintyResult
    """
    vals = [float(v) for v in values]
    if not vals:
        raise ValueError("values 为空")

    u_b = b_override if b_override is not None else (
        type_b(tolerance, terms=terms, divisor=udivisor) if tolerance is not None else 0.0
    )
    return UncertaintyResult(
        mean=float(np.mean(vals)),
        u_a=type_a(vals),
        u_b=u_b,
        n=len(vals),
        unit=unit,
        scale=scale,
        step=step,
        values=tuple(vals),
    )


def format_uncertainty(value: float, uncertainty: float, unit: str = "") -> str:
    """``format_uncertainty(59.76, 0.09, "°") -> '59.76° ± 0.09°'``。"""
    return f"{value:g}{unit} ± {uncertainty:g}{unit}"


def relative_uncertainty(uncertainty: float, value: float) -> float:
    """相对不确定度（比值，非百分数）。"""
    return uncertainty / abs(value) if value else float("nan")


def arcsec_result(result: UncertaintyResult) -> str:
    """把以角秒为单位的结果写成 ``59°46′ ± 5′``。"""
    return format_dms(result.mean_report * ARCSEC_PER_MIN) + " ± " \
        + f"{result.u_report:g}′"


# 常用别名
ustd = std_dev
ua = type_a
ub = type_b
uc = combine
