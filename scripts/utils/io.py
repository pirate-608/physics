#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""utils.io —— 数据表格读写。

约定：
  * CSV 一律用 utf-8-sig 读写（Excel 双击打开不乱码）。
  * 读取时不擅自改数值：``load_csv`` 默认只做类型推断，
    如果要保留角度字面量（如 ``81°17′``），用 ``dms_cols`` 显式声明。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

import pandas as pd

__all__ = ["load_csv", "save_csv", "as_float", "REPO_ROOT", "DEFAULT_ENCODING"]

DEFAULT_ENCODING = "utf-8-sig"
REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def _resolve(path: str | Path) -> Path:
    """相对路径按仓库根目录解析；绝对路径原样返回。"""
    p = Path(path)
    return p if p.is_absolute() else (REPO_ROOT / p)


def load_csv(
    path: str | Path,
    *,
    columns: Sequence[str] | None = None,
    dms_cols: Iterable[str] | None = None,
    numeric_cols: Iterable[str] | None = None,
    index_col: str | None = None,
    **read_csv_kwargs: Any,
) -> pd.DataFrame:
    """加载指定路径的 CSV 数据表格。

    参数
    ----
    path : CSV 路径；相对路径按仓库根目录解析。
    columns : 只保留这些列（同时决定列顺序）。
    dms_cols : 需要按度分秒解析的列名，解析为浮点**度**（保留原始列，
        另加 ``<列名>_deg``）。要角秒就用 ``utils.formulas.dms_to_arcsec``。
    numeric_cols : 强制转成数值的列（无法转换的置 NaN）。
    index_col : 设为索引的列名。
    其余关键字参数直接透传给 ``pandas.read_csv``。

    返回
    ----
    pandas.DataFrame
    """
    p = _resolve(path)
    if not p.is_file():
        raise FileNotFoundError(f"CSV 不存在: {p}")

    df = pd.read_csv(p, encoding=DEFAULT_ENCODING, **read_csv_kwargs)

    if numeric_cols:
        for col in numeric_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")

    if dms_cols:
        # 延迟导入，避免 io <-> formulas 循环依赖
        from .formulas import dms_to_deg

        for col in dms_cols:
            if col not in df.columns:
                raise KeyError(f"dms_cols 指定的列不存在: {col!r}")
            df[f"{col}_deg"] = df[col].map(
                lambda v: dms_to_deg(v) if pd.notna(v) else float("nan")
            )

    if columns is not None:
        missing = [c for c in columns if c not in df.columns]
        if missing:
            raise KeyError(f"缺失列 {missing}；实际列: {list(df.columns)}")
        df = df.loc[:, list(columns)]

    if index_col is not None:
        df = df.set_index(index_col)

    return df


def save_csv(
    df: pd.DataFrame,
    path: str | Path,
    *,
    float_format: str | None = None,
    index: bool = False,
) -> Path:
    """把 DataFrame 写到 CSV（utf-8-sig），返回实际写入的路径。

    默认不写索引——序号列一般在数据里已经有了。
    """
    p = _resolve(path)
    if p.parent and not p.parent.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(p, encoding=DEFAULT_ENCODING, index=index, float_format=float_format)
    return p


def as_float(series: pd.Series) -> pd.Series:
    """把一列转成 float，无法转换的置 NaN（不抛异常）。"""
    return pd.to_numeric(series, errors="coerce")


# 兼容别名：直接 to_dataframe / read_table 之类的习惯叫法
read_csv = load_csv
write_csv = save_csv
