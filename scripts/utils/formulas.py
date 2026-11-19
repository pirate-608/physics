#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""utils.formulas —— 公式工具与公式注册表。

两类内容：
  1. 通用换算/解析工具（度分秒、三角函数、线性拟合），与具体实验无关。
  2. 公式注册表 ``@register_formula``：把实验公式登记成可复用的具名对象，
     供 ``utils.table.compute_column`` 批量套用。

角度约定：内部一律用**角秒(int)**做精确整数运算，只在需要时才转成度。
"""

from __future__ import annotations

import math
import re
from typing import Any, Callable, Iterable, Mapping, Sequence

import numpy as np

__all__ = [
    "ARCSEC_PER_DEG",
    "ARCSEC_PER_MIN",
    "FULL_CIRCLE_ARCSEC",
    "parse_dms",
    "dms_to_arcsec",
    "dms_to_deg",
    "deg_to_arcsec",
    "arcsec_to_deg",
    "format_dms",
    "format_deg",
    "sin_deg",
    "cos_deg",
    "acos_deg",
    "linear_fit",
    "FORMULAS",
    "register_formula",
    "get_formula",
    "list_formulas",
]

ARCSEC_PER_MIN = 60
ARCSEC_PER_DEG = 3600
FULL_CIRCLE_ARCSEC = 360 * ARCSEC_PER_DEG

# --------------------------------------------------------------------------- #
# 度分秒
# --------------------------------------------------------------------------- #
# 容忍各类引号：ASCII 撇号/双引号、Unicode prime、角分符号
_MINUTE_CHARS = "'\u2032\u2035\u02b9`\u00b4"
_SECOND_CHARS = "\"\u2033\u2036\u02ba\u02ee"
_ZERO_WIDTH = "\u200b\u200c\u200d\ufeff"

_ANGLE_RE = re.compile(
    r"(?P<deg>-?\d+(?:\.\d+)?)\s*(?:\u00b0|deg)?"
    r"(?:\s*(?P<min>\d+(?:\.\d+)?)\s*[" + re.escape(_MINUTE_CHARS) + r"])?"
    r"(?:\s*(?P<sec>\d+(?:\.\d+)?)\s*[" + re.escape(_SECOND_CHARS) + r"])?"
)


def parse_dms(text: str | float | int) -> tuple[float, float, float]:
    """解析各种写法的角度，返回 ``(度, 分, 秒)``。

    支持 ``81°17′``、``142°9′``、``22.5°``、``30′``、``12°3′4″``、纯数字 ``81.5``。
    """
    if isinstance(text, (int, float)) and not isinstance(text, bool):
        return float(text), 0.0, 0.0

    s = str(text)
    for ch in _ZERO_WIDTH:
        s = s.replace(ch, "")
    s = s.strip()
    if not s:
        raise ValueError("空的角度值")

    m = _ANGLE_RE.search(s)
    if not m or m.group("deg") is None:
        raise ValueError(f"无法解析角度: {text!r}")

    deg = float(m.group("deg"))
    minute = float(m.group("min")) if m.group("min") else 0.0
    sec = float(m.group("sec")) if m.group("sec") else 0.0
    return deg, minute, sec


def dms_to_arcsec(text: str | float | int) -> int:
    """角度字面量 -> 整数角秒（四舍五入）。"""
    deg, minute, sec = parse_dms(text)
    return int(round((deg * 60 + minute) * 60 + sec))


def dms_to_deg(text: str | float | int) -> float:
    """角度字面量 -> 十进制度。"""
    deg, minute, sec = parse_dms(text)
    sign = -1.0 if (deg < 0 or minute < 0 or sec < 0) else 1.0
    return sign * (abs(deg) + abs(minute) / 60 + abs(sec) / 3600)


def deg_to_arcsec(deg: float) -> float:
    """度 -> 角秒。"""
    return deg * ARCSEC_PER_DEG


def arcsec_to_deg(arcsec: float) -> float:
    """角秒 -> 度。"""
    return arcsec / ARCSEC_PER_DEG


def format_dms(arcsec: float, *, always_seconds: bool = False) -> str:
    """角秒 -> ``60°3′30″``；整分时省略秒（除非 always_seconds）。"""
    v = int(round(arcsec))
    sign = "-" if v < 0 else ""
    v = abs(v)
    deg, rest = divmod(v, ARCSEC_PER_DEG)
    minute, sec = divmod(rest, ARCSEC_PER_MIN)
    if sec or always_seconds:
        return f"{sign}{deg}°{minute}′{sec:02d}″"
    return f"{sign}{deg}°{minute}′"


def format_deg(deg: float, digits: int = 4) -> str:
    """度 -> 带单位的字符串。"""
    return f"{deg:.{digits}f}°"


# --------------------------------------------------------------------------- #
# 度制三角函数（写公式时不用手动 math.radians）
# --------------------------------------------------------------------------- #
def sin_deg(x: float) -> float:
    return math.sin(math.radians(x))


def cos_deg(x: float) -> float:
    return math.cos(math.radians(x))


def acos_deg(x: float) -> float:
    """度制 arccos；输入先裁剪到 [-1, 1] 以免浮点越界报错。"""
    return math.degrees(math.acos(max(-1.0, min(1.0, x))))


# --------------------------------------------------------------------------- #
# 线性拟合（色散曲线之类会用到）
# --------------------------------------------------------------------------- #
def linear_fit(x: Iterable[float], y: Iterable[float]) -> dict:
    """最小二乘拟合 y = kx + b。

    返回 ``{"k","b","r","u_k","u_b","n"}``；自由度不足时不确定度为 nan。
    """
    xa = np.asarray(list(x), dtype=float)
    ya = np.asarray(list(y), dtype=float)
    n = xa.size
    if n < 2:
        raise ValueError("线性拟合至少需要 2 个点")

    k, b = np.polyfit(xa, ya, 1)
    yhat = k * xa + b
    ss_res = float(np.sum((ya - yhat) ** 2))
    ss_tot = float(np.sum((ya - np.mean(ya)) ** 2))
    r = math.sqrt(max(0.0, 1 - ss_res / ss_tot)) if ss_tot > 0 else float("nan")

    if n > 2:
        s = math.sqrt(ss_res / (n - 2))          # 残差标准差
        sxx = float(np.sum((xa - np.mean(xa)) ** 2))
        u_k = s / math.sqrt(sxx) if sxx > 0 else float("nan")
        u_b = s * math.sqrt(1 / n + np.mean(xa) ** 2 / sxx) if sxx > 0 else float("nan")
    else:
        u_k = u_b = float("nan")

    return {"k": float(k), "b": float(b), "r": r,
            "u_k": u_k, "u_b": u_b, "n": n}


# --------------------------------------------------------------------------- #
# 公式注册表
# --------------------------------------------------------------------------- #
FORMULAS: dict[str, Callable[..., Any]] = {}


def register_formula(name: str) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """把函数登记进公式表，之后可用名字取用。

        @register_formula("apex_angle")
        def apex_angle(L1, L2, R1, R2): ...
    """

    def deco(fn: Callable[..., Any]) -> Callable[..., Any]:
        if name in FORMULAS:
            raise KeyError(f"公式名重复: {name!r}")
        FORMULAS[name] = fn
        return fn

    return deco


def get_formula(name: str) -> Callable[..., Any]:
    """按名字取公式；不存在时给出可用名字列表。"""
    if name not in FORMULAS:
        raise KeyError(f"未知公式 {name!r}；已注册: {sorted(FORMULAS)}")
    return FORMULAS[name]


def list_formulas() -> list[str]:
    """列出所有已注册的公式名。"""
    return sorted(FORMULAS)
