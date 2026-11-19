#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""utils.table —— 按给定公式批量计算，并把结果写回数据行。

核心是 ``compute_column``：对 DataFrame 逐行套用公式，把返回值加到新列上。

规则：
  * 公式返回标量 -> 加到 ``result_col``；
  * 公式返回 tuple/dict -> 按 ``outputs`` 拆成多列（省略则在 ``<前缀>_0``
    ... 或字典的键名）。
  * 某个单元格公式报错时，默认置 NaN 并记录在 ``.attrs["compute_errors"]``，
    不会中断整批计算；``on_error="raise"`` 可改为直接抛出。

本模块只做计算与写列，不修改传入的原始列，也不判断数据好坏。
"""

from __future__ import annotations

from typing import Any, Callable, Iterable, Mapping, Sequence

import pandas as pd

__all__ = ["compute_column", "compute", "apply_formula"]


def _extract(
    df: pd.DataFrame, col: str, raw: bool
) -> pd.Series:
    """从 df 取一列；``raw=False`` 时优先取 ``<col>_deg`` 之类的派生列。

    这样 ``load_csv(..., dms_cols=[...])`` 之后可以直接用原始列名当数值列用。
    """
    if not raw:
        for cand in (f"{col}_deg", f"{col}_arcsec"):
            if cand in df.columns:
                return df[cand]
    if col not in df.columns:
        raise KeyError(f"列不存在: {col!r}；实际列: {list(df.columns)}")
    return df[col]


def compute_column(
    df: pd.DataFrame,
    formula: Callable[..., Any] | str,
    inputs: Sequence[str] | None = None,
    *,
    result_col: str = "result",
    outputs: Sequence[str] | None = None,
    raw: bool = False,
    na_action: str = "ignore",
    on_error: str = "nan",
    attach: bool = True,
) -> pd.Series | pd.DataFrame:
    """按公式批量计算一列（或多列）。

    参数
    ----
    df : 数据表。
    formula : 可调用对象，或 ``utils.formulas.FORMULAS`` 里注册的公式名。
    inputs : 参与计算的列名，按顺序作为公式的位置参数。为 None 时取 df 所有列。
    result_col : 单返回值时写入的列名。
    outputs : 多返回值时各列的名字。
    raw : True 表示忽略 ``*_deg`` / ``*_arcsec`` 派生列，直接用原始列。
    na_action : 对含 NaN 的行 ``"ignore"``（跳过，结果 NaN）或 ``"propagate"``
        （照样代入公式，适合公式自己能处理 NaN 的情况）。
    on_error : 单元格公式报错时 ``"nan"`` 或 ``"raise"``。
    attach : True 把结果列加到 ``df`` 上（原地）并返回 df；False 只返回结果。

    返回
    ----
    attach=True 时返回 df；否则返回结果列（或结果 DataFrame）。
    """
    if isinstance(formula, str):
        from .formulas import get_formula

        formula = get_formula(formula)

    cols = list(df.columns) if inputs is None else list(inputs)
    series = [_extract(df, c, raw) for c in cols]

    first = None
    for s in series:
        if len(s):
            first = s
            break
    index = first.index if first is not None else df.index

    values: list[Any] = []
    errors: list[tuple[Any, str]] = []
    for pos, idx in enumerate(index):
        args = [s.iloc[pos] for s in series]
        if na_action == "ignore" and any(pd.isna(a) for a in args):
            values.append(None)
            continue
        try:
            values.append(formula(*args))
        except Exception as exc:  # noqa: BLE001 - 记录后继续
            if on_error == "raise":
                raise
            errors.append((idx, f"{type(exc).__name__}: {exc}"))
            values.append(None)

    # 判断返回形态
    sample = next((v for v in values if v is not None), None)
    out_df = pd.DataFrame(index=index)
    if isinstance(sample, Mapping):
        keys = list(outputs) if outputs is not None else list(sample.keys())
        for k in keys:
            out_df[k] = [v.get(k) if isinstance(v, Mapping) else None for v in values]
    elif isinstance(sample, (tuple, list)):
        n = len(sample)
        names = list(outputs) if outputs is not None else [
            result_col if n == 1 else f"{result_col}_{i}" for i in range(n)
        ]
        if len(names) != n:
            raise ValueError(f"outputs 有 {len(names)} 个名字，但公式返回 {n} 个值")
        for i, name in enumerate(names):
            out_df[name] = [
                (v[i] if isinstance(v, (tuple, list)) and len(v) > i else None)
                for v in values
            ]
    else:
        name = outputs[0] if outputs else result_col
        out_df[name] = values

    if not attach:
        return out_df.iloc[:, 0] if out_df.shape[1] == 1 else out_df

    for c in out_df.columns:
        df[c] = out_df[c]
    df.attrs.setdefault("compute_errors", []).extend(errors)
    return df


def compute(
    df: pd.DataFrame,
    formula: Callable[..., Any] | str,
    inputs: Sequence[str] | None = None,
    **kwargs: Any,
) -> pd.DataFrame:
    """``compute_column`` 的语义化包装，固定返回 DataFrame。"""
    kwargs["attach"] = True
    res = compute_column(df, formula, inputs, **kwargs)
    assert isinstance(res, pd.DataFrame)
    return res


# 别名
apply_formula = compute_column
