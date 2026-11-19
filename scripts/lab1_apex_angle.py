#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把 lab1 README.md 中的棱脊分束法数据表转成 CSV，并计算三棱镜顶角。

数据表（棱脊分束法测三棱镜顶角）：
    | 序号 | L1 | L2 | R1 | R2 | phi |

其中 L1 需要做周角补偿（theta_L1 + 360 度），顶角按
    angle_A = (|theta_R1 - theta_L1| + |theta_R2 - theta_L2|) / 4
计算（分母 4 来自两游标窗读数取平均消偏心差）。

角度按整数秒运算，避免度分秒换算带来的浮点误差；最终结果按度分秒进位
到分（与实验报告"合成不确定度进位保留至分"的要求一致）。

用法（在仓库根目录）:
    .venv/Scripts/python scripts/lab1_apex_angle.py
    .venv/Scripts/python scripts/lab1_apex_angle.py --input data/raw/lab1/README.md
"""

from __future__ import annotations

import argparse
import csv
import math
import re
from pathlib import Path

# ---------------------------------------------------------------- 路径默认值
REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = REPO_ROOT / "data" / "raw" / "lab1" / "README.md"
DEFAULT_OUTPUT = "lab1_apex_angle.csv"  # 相对输入文件所在目录

# ---------------------------------------------------------------- 单位与正则
ARCSEC_PER_DEG = 3600
FULL_CIRCLE = 360 * ARCSEC_PER_DEG  # 周角补偿用
INSTRUMENT_TOLERANCE = 60  # 仪器允差 1′（分光计角游标最小分度 1′）

# 容忍各种引号：ASCII 撇号/双引号、Unicode prime、角分符号等
_MINUTE_CHARS = "'\u2032\u2035\u02b9`\u00b4"
_SECOND_CHARS = "\"\u2033\u2036\u02ba\u02ee"

_ANGLE_RE = re.compile(
    r"(?P<deg>\d+(?:\.\d+)?)\s*(?:\u00b0|deg)?"
    r"(?:\s*(?P<min>\d+(?:\.\d+)?)\s*[" + re.escape(_MINUTE_CHARS) + r"])?"
    r"(?:\s*(?P<sec>\d+(?:\.\d+)?)\s*[" + re.escape(_SECOND_CHARS) + r"])?"
)

# 数据行：序号 + 四个角度单元格
_ROW_RE = re.compile(
    r"^\|\s*(?P<idx>\d+)\s*\|(?P<c1>[^|]*)\|(?P<c2>[^|]*)\|"
    r"(?P<c3>[^|]*)\|(?P<c4>[^|]*)\|"
)


def parse_angle(text: str) -> int:
    """把 '81°17′' / '142°9′' / '22.5°' / '30′' 解析为整数角秒。"""
    s = text.strip()
    # 去掉零宽字符等不可见字符
    s = s.replace("\u200b", "").replace("\ufeff", "").strip()
    if not s:
        raise ValueError("空的角度值")

    m = _ANGLE_RE.search(s)
    if not m or m.group("deg") is None:
        raise ValueError(f"无法解析角度: {text!r}")

    deg = float(m.group("deg"))
    minutes = float(m.group("min")) if m.group("min") else 0.0
    seconds = float(m.group("sec")) if m.group("sec") else 0.0
    # 全部按角秒处理，四舍五入到整数角秒
    return int(round((deg * 60 + minutes) * 60 + seconds))


def format_dms(arcsec: int) -> str:
    """整数角秒 -> '60°3′30″'；整分时省略秒。"""
    sign = "-" if arcsec < 0 else ""
    arcsec = abs(int(arcsec))
    deg, rest = divmod(arcsec, ARCSEC_PER_DEG)
    minute, second = divmod(rest, 60)
    if second:
        return f"{sign}{deg}°{minute}′{second:02d}″"
    return f"{sign}{deg}°{minute}′"


def acos_deg(x: float) -> float:
    """度制的 arccos，输入先做数值裁剪避免越界。"""
    return math.degrees(math.acos(max(-1.0, min(1.0, x))))


def round_half_up_half_arcmin(arcsec: float) -> int:
    """按"四舍五入进位到分"取整：只要余数 >= 30 秒就进位。"""
    return int(math.floor(arcsec / 60.0 + 0.5)) * 60


def read_table(path: Path) -> list[dict]:
    """从 Markdown 里抓出数据表行。"""
    text = path.read_text(encoding="utf-8-sig")
    rows: list[dict] = []
    for line in text.splitlines():
        m = _ROW_RE.match(line)
        if not m:
            continue
        rows.append(
            {
                "idx": int(m.group("idx")),
                "L1": parse_angle(m.group("c1")),
                "L2": parse_angle(m.group("c2")),
                "R1": parse_angle(m.group("c3")),
                "R2": parse_angle(m.group("c4")),
            }
        )
    if not rows:
        raise SystemExit(f"未在 {path} 中找到数据表行")
    return rows


def compute(rows: list[dict]) -> list[dict]:
    """逐行计算顶角；L1 做周角补偿，phi = (|R1-L1| + |R2-L2|) / 4。"""
    results = []
    for r in rows:
        l1_comp = r["L1"] + FULL_CIRCLE  # 周角补偿
        d1 = abs(r["R1"] - l1_comp)  # |theta_R1 - theta_L1|
        d2 = abs(r["R2"] - r["L2"])  # |theta_R2 - theta_L2|
        phi_arcsec = (d1 + d2) / 4.0
        results.append(
            {
                **r,
                "L1_comp": l1_comp,
                "d1": d1,
                "d2": d2,
                "phi_arcsec": phi_arcsec,
                "phi_exact": format_dms(round(phi_arcsec)),
                "phi_rounded": format_dms(round_half_up_half_arcmin(phi_arcsec)),
            }
        )
    return results


def write_csv(results: list[dict], out_path: Path) -> None:
    """写出 CSV（utf-8-sig，Excel 直接打开不乱码）。"""
    header = [
        "序号",
        "L1",
        "L2",
        "R1",
        "R2",
        "L1_周角补偿",
        "|R1-L1|",
        "|R2-L2|",
        "φ_原始值",
        "φ_精确到秒",
        "φ_进位到分",
        "φ_度",
    ]
    with out_path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        for r in results:
            w.writerow(
                [
                    r["idx"],
                    format_dms(r["L1"]),
                    format_dms(r["L2"]),
                    format_dms(r["R1"]),
                    format_dms(r["R2"]),
                    format_dms(r["L1_comp"]),
                    format_dms(r["d1"]),
                    format_dms(r["d2"]),
                    f"{r['phi_arcsec']:.4f}",
                    r["phi_exact"],
                    r["phi_rounded"],
                    f"{r['phi_arcsec'] / ARCSEC_PER_DEG:.6f}",
                ]
            )


def round_to_step(value: float, step: float) -> float:
    """按给定步长做"四舍五入到半格进位"的取整（避免 Python 银行家舍入）。"""
    return math.floor(value / step + 0.5) * step


def sig_fig_1(arcsec: float) -> int:
    """保留 1 位有效数字（常规四舍五入），返回角秒数。

    注意量级判断：322.28″ 应为 3x10^2″，而不是 10^2″。
    """
    if arcsec <= 0:
        return 0
    unit = 10 ** (int(math.floor(math.log10(arcsec))) - 1)  # 有效数字所在的位
    return max(1, int(math.floor(arcsec / unit + 0.5))) * unit


def fmt_stat(mean_arcsec: float, unc_arcsec: float) -> str:
    """把 均值 ± 不确定度 写成 '59°46′ ± 5′'。

    按实验报告惯例，不确定度进位保留至分——即取 1 位有效数字后归到整分；
    测量值的末位与不确定度对齐。
    """
    unit = sig_fig_1(unc_arcsec)                 # 角秒，例如 321.89 -> 300
    minute = max(1, round(unit / 60))            # 归到整分，例如 300" -> 5'
    unc = minute * 60
    mean_minutes = round_to_step(mean_arcsec / 60.0, 1)   # 先化成分再取整
    return f"{format_dms(int(mean_minutes * 60))} ± {minute}′"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="把 lab1 README.md 的顶角数据表转成 CSV 并计算顶角"
    )
    ap.add_argument("--input", "-i", type=Path, default=DEFAULT_INPUT,
                    help=f"输入的 Markdown 文件（默认 {DEFAULT_INPUT}）")
    ap.add_argument("--output", "-o", type=Path, default=None,
                    help=f"输出的 CSV 文件名或路径（默认与输入同目录的 {DEFAULT_OUTPUT}）")
    args = ap.parse_args(argv)

    in_path: Path = args.input
    if not in_path.is_file():
        raise SystemExit(f"输入文件不存在: {in_path}")

    if args.output is None:
        out_path = in_path.parent / DEFAULT_OUTPUT
    else:
        out_path = args.output
        if not out_path.is_absolute():
            out_path = in_path.parent / out_path
        if out_path.parent and not out_path.parent.exists():
            out_path.parent.mkdir(parents=True, exist_ok=True)

    rows = read_table(in_path)
    results = compute(rows)
    write_csv(results, out_path)

    # ------------------------------------------------------------ 终端输出
    print(f"输入: {in_path}")
    print(f"输出: {out_path}")
    print()
    print(f"{'序号':<4}{'L1(补偿)':>14}{'R1':>11}{'|R1-L1|':>11}"
          f"{'R2':>11}{'|R2-L2|':>11}{'φ':>11}{'进位到分':>12}")
    print("-" * 86)
    for r in results:
        print(
            f"{r['idx']:<4}{format_dms(r['L1_comp']):>14}{format_dms(r['R1']):>11}"
            f"{format_dms(r['d1']):>11}{format_dms(r['R2']):>11}"
            f"{format_dms(r['d2']):>11}{r['phi_exact']:>11}{r['phi_rounded']:>12}"
        )

    # ------------------------------------------------------------ 统计量
    n = len(results)
    vals = [r["phi_arcsec"] for r in results]
    mean = sum(vals) / n
    if n > 1:
        # 贝塞尔标准差 / sqrt(n)
        var = sum((v - mean) ** 2 for v in vals) / (n - 1)
        std = math.sqrt(var)
        ua = std / math.sqrt(n)
    else:
        std = ua = 0.0

    # B 类：四个方位读数各含仪器允差 Δ=1′（均匀分布），按
    #   A = (|R1-L1| + |R2-L2|) / 4
    # 各偏导绝对值均为 1/4，故单组 u_B(phi) = sqrt(4)*(1/4)*Δ/sqrt(3) = Δ/(2√3)
    u_b_single = INSTRUMENT_TOLERANCE / (2 * math.sqrt(3))
    # 逐组按偏导传播合成 B 类，再对 n 组平均
    u_b_groups = []
    for _r in results:
        # A 对 L1、R1、L2、R2 的偏导绝对值均为 1/4；|x| 只改变符号，不影响不确定度
        var_b = 4 * ((1 / 4) * INSTRUMENT_TOLERANCE / math.sqrt(3)) ** 2
        u_b_groups.append(math.sqrt(var_b))
    u_b_bar = math.hypot(*u_b_groups) / n if u_b_groups else 0.0

    # 合成：单组 u_C（两种 B 类估计一致）；n 次平均后 A、B 类都按 1/√n 缩小
    uc_single = math.hypot(ua, u_b_single)
    u_c_bar = math.hypot(ua, u_b_bar)

    print()
    print(f"组数 n              = {n}")
    print(f"φ 平均值            = {mean:.2f}″ = {format_dms(round(mean))} "
          f"= {mean / ARCSEC_PER_DEG:.6f}°")
    print(f"实验标准差 s        = {std:.2f}″")
    print(f"A 类不确定度 u_A    = {ua:.2f}″  (s/√n)")
    print(f"B 类(单组)  u_B     = {u_b_single:.2f}″  (仪器允差 1′，u_B=Δ/(2√3))")
    print(f"B 类(n组平均) u_B̄   = {u_b_bar:.2f}″")
    print(f"合成(单组)  u_C     = {uc_single:.2f}″")
    print(f"合成(平均)  u_C̄     = {u_c_bar:.2f}″   <-- 报告用于 A 的结果")
    print()
    print(f"单次测量结果        = {fmt_stat(mean, uc_single)}")
    print(f"最终结果 (n 次平均) = {fmt_stat(mean, u_c_bar)}")
    print()
    print(f"三棱镜顶角 A = (|R1-L1| + |R2-L2|) / 4 = {format_dms(round(mean))}"
          f" = {mean / ARCSEC_PER_DEG:.4f}°")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
