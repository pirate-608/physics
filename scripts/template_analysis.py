#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""实验数据处理脚本模板。

复制这个文件改成自己的实验即可。四个板块对应四个 utils 模块：

  ① 加载数据      -> utils.io.load_csv
  ② 批量计算并写回 -> utils.table.compute_column（公式来自 utils.formulas 注册表）
  ③ 公式工具      -> utils.formulas（度分秒、三角、拟合）
  ④ 标准差/不确定度 -> utils.uncertainty.analyze

运行（在仓库根目录）::

    .venv/Scripts/python scripts/template_analysis.py
    .venv/Scripts/python scripts/template_analysis.py -i <你的.csv> -o <输出.csv>
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

# 允许直接以脚本方式运行（把 scripts/ 加进 sys.path）
sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils import compute_column, formulas as F, load_csv, save_csv, uncertainty as U
#: 本次实验的具体公式；换实验时改成对应模块
from utils import physics as PHY

# --------------------------------------------------------------------------- #
# 配置区：换实验时主要改这里
# --------------------------------------------------------------------------- #
DEFAULT_INPUT = "data/raw/lab1/lab1_apex_angle.csv"

#: 参与公式的列（顺序 = 公式的位置参数顺序）
INPUT_COLS = PHY.APEX_INPUT_COLS            # ("L1", "L2", "R1", "R2")

#: 注册表里的公式名
FORMULA_NAME = "apex_angle"

#: 公式返回值的列名
OUTPUT_COLS = ("A", "d1", "d2", "L1_comp")

#: 结果列（用于统计的那一列）
RESULT_COL = "A"

#: 原始表格里这些列是 '81°17′' 这种字面量，需要解析成角秒参与运算
#: （若 CSV 里已经是数值列，把这里设为空 tuple 即可）
DMS_COLS = INPUT_COLS

#: 仪器允差（角秒）：分光计角游标最小分度 1′
TOLERANCE_ARCSEC = 60.0

#: 该公式的 B 类不确定度（由仪器允差传播，见 utils.physics.apex_angle_uB）
U_B = PHY.apex_angle_uB(TOLERANCE_ARCSEC)

#: 报告单位换算：内部用角秒，报告用角分
REPORT_SCALE = 60.0
REPORT_UNIT = "′"


def load_data(path: str | Path) -> pd.DataFrame:
    """① 加载 CSV 数据表格。"""
    df = load_csv(path)
    print(f"[①] 载入 {path}")
    print(f"    形状 {df.shape}，列：{list(df.columns)}")
    return df


def enrich(df: pd.DataFrame) -> pd.DataFrame:
    """把度分秒字面量解析成角秒列（列名 ``<原列>_arcsec``）。"""
    if not DMS_COLS:
        return df
    for col in DMS_COLS:
        df[f"{col}_arcsec"] = df[col].map(F.dms_to_arcsec)
    print(f"[①] 解析度分秒 -> 新增列 {[f'{c}_arcsec' for c in DMS_COLS]}")
    return df


def batch_compute(df: pd.DataFrame) -> pd.DataFrame:
    """② 按公式批量计算，结果写回数据行。"""
    inputs = [f"{c}_arcsec" for c in DMS_COLS] if DMS_COLS else list(INPUT_COLS)
    df = compute_column(
        df,
        FORMULA_NAME,
        inputs,
        result_col=RESULT_COL,
        outputs=OUTPUT_COLS,
    )
    errors = df.attrs.get("compute_errors") or []
    print(f"[②] 套用公式 {FORMULA_NAME!r} -> 新增列 {list(OUTPUT_COLS)}")
    if errors:
        print(f"    ! {len(errors)} 行计算出错：{errors}")
    show = ["序号"] if "序号" in df.columns else []
    show += [RESULT_COL, *[c for c in OUTPUT_COLS if c != RESULT_COL]]
    print(df[show].to_string(index=False))
    return df


def report(df: pd.DataFrame) -> None:
    """④ 标准差与不确定度分析，打印结果。"""
    values = df[RESULT_COL].dropna().astype(float).tolist()

    res = U.analyze(
        values,
        b_override=U_B,          # B 类：由仪器允差传播而来
        unit="″",
        scale=REPORT_SCALE,      # 角秒 -> 角分
        step=1.0,                # 不确定度进位到 1′
    )

    print()
    print(f"[④] n = {res.n}")
    print(f"    平均值       = {res.mean:.2f}″ = {F.format_dms(res.mean)}")
    print(f"    实验标准差 s = {res.std:.2f}″")
    print(f"    A 类 u_A     = {res.u_a:.2f}″   (s/√n)")
    print(f"    B 类 u_B     = {res.u_b:.2f}″   (仪器允差 {TOLERANCE_ARCSEC:.0f}″ 传播)")
    print(f"    合成 u_C     = {res.u_c:.2f}″")
    print(f"    相对不确定度 = {res.relative * 100:.3f}%")
    print()
    print(f"    测量结果     = {U.arcsec_result(res)}"
          f"  (= {res.mean_report:.4f}{REPORT_UNIT})")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="实验数据处理脚本模板")
    ap.add_argument("-i", "--input", default=DEFAULT_INPUT, help="输入 CSV")
    ap.add_argument("-o", "--output", default=None, help="处理后另存 CSV（可选）")
    args = ap.parse_args(argv)

    df = load_data(args.input)
    df = enrich(df)
    df = batch_compute(df)
    report(df)

    if args.output:
        p = save_csv(df, args.output)
        print(f"\n[输出] 已写入 {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
