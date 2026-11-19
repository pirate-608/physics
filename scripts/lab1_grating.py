#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""由已确认的长表生成正式Markdown、三个宽表CSV和LaTeX报告数据。

运行：python scripts/lab1_grating.py（仅使用标准库）
公式来源：报告目录1.png至4.png；绿光定标546.07 nm。
按图片原式计算衍射角，仅计算一级绿光d、D的标准不确定度。
"""
from __future__ import annotations

import argparse
import csv
import math
import statistics
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data/raw/lab1"
DOCS = ROOT / "docs/2026-09-24_分光计的调整和使用+光栅衍射"
FULL = 360 * 3600
RAD = math.pi / (180 * 3600)
COLORS = {"purple": "紫", "blue": "蓝", "yellow": "黄", "green": "绿"}
PARTS = ("first_order", "green_second_order", "yellow_doublet_second_order")
FILES = ("lab1_grating_first_order.csv", "lab1_grating_green_second_order.csv",
         "lab1_grating_yellow_doublet.csv")
ANGLES = ("phi_1", "phi_2", "phi_1_prime", "phi_2_prime")
FIELDS = ("row_type", "color", "line", "trial", *ANGLES, "theta_arcsec",
          "theta_dms", "lambda_nm", "d_nm", "D_rad_per_nm", "u_d_nm", "u_D_rad_per_nm")


def diffraction_angle(readings: tuple[int, int, int, int]) -> float:
    """先按原始记录对phi_1_prime补360°，再使用图片中的绝对差公式。"""
    p1, p2, m1, m2 = readings
    m1 += FULL
    return (abs(p1 - m1) + abs(p2 - m2)) / 4


def dms(seconds: float, raw: bool = False) -> str:
    sign = "−" if seconds < 0 else ""
    degree, rest = divmod(round(abs(seconds), 6), 3600)
    minute, second = divmod(rest, 60)
    prefix = f"{sign}{int(degree)}°{int(minute):02d}′"
    if raw and second == 0:
        return prefix
    return prefix + f"{second:05.2f}".rstrip("0").rstrip(".") + "″"


@dataclass(frozen=True)
class Measurement:
    part: str
    color: str
    line: str
    trial: int
    readings: tuple[int, int, int, int]

    @property
    def theta(self) -> float:
        return diffraction_angle(self.readings)


def read_measurements(path: Path) -> list[Measurement]:
    groups: dict[tuple, dict] = defaultdict(dict)
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            if row["review_status"] != "confirmed":
                raise ValueError("输入含未确认读数，请先核对原始长表。")
            part, color, line = row["experiment_part"], row["color"], row["line_label"]
            if part not in PARTS or color not in COLORS:
                raise ValueError("未知实验部分或颜色。")
            k = 1 if part == PARTS[0] else 2
            trial, order, window = map(int, (row["trial"], row["diffraction_order"],
                                             row["reading_window"]))
            degree, minute = map(int, (row["angle_degree"], row["angle_minute"]))
            if not 0 <= degree < 360 or not 0 <= minute < 60:
                raise ValueError("角度或角分超出范围。")
            angle = degree * 3600 + minute * 60
            if row["angle_text"] != dms(angle, raw=True):
                raise ValueError("角度文本与数值不一致。")
            if trial < 1 or order not in (k, -k) or window not in (1, 2):
                raise ValueError("次数、级次或读数窗错误。")
            key = (part, color, line, trial)
            if (order, window) in groups[key]:
                raise ValueError(f"重复的级次/读数窗：{key}/{order}/{window}")
            groups[key][order, window] = angle
    expected = {(PARTS[0], c, "", 1) for c in COLORS if c != "green"}
    expected.update((PARTS[0], "green", "", i) for i in range(1, 7))
    expected.add((PARTS[1], "green", "", 1))
    expected.update((PARTS[2], "yellow", c, 1) for c in ("a", "b"))
    if set(groups) != expected:
        raise ValueError("需要一级紫蓝黄各1组、一级绿6组、二级绿1组及双黄线a/b各1组。")
    measurements = []
    for (part, color, line, trial), values in groups.items():
        k = 1 if part == PARTS[0] else 2
        keys = ((k, 1), (k, 2), (-k, 1), (-k, 2))
        if set(values) != set(keys):
            raise ValueError("测量记录缺少读数窗。")
        measurements.append(Measurement(part, color, line, trial,
                                        tuple(values[key] for key in keys)))
    colors = list(COLORS)
    return sorted(measurements, key=lambda r: (PARTS.index(r.part),
                  colors.index(r.color), r.line, r.trial))


def calibrate(theta: float, u_theta: float, k: int, green: float) -> tuple:
    d = k * green / math.sin(theta)
    ud = abs(d / math.tan(theta)) * u_theta
    D = k / (d * math.cos(theta))
    # 定标量d、D均由同一theta计算，按theta传播。
    uD = D / (math.sin(theta) * math.cos(theta)) * u_theta
    return d, ud, D, uD


def wavelength(theta: float, d: float, k: int) -> float:
    return d * math.sin(theta) / k


def doublet(a: float, b: float, d: float) -> dict:
    if b <= a:
        raise ValueError("本实验b线衍射角应大于a线，请核对谱线标记。")
    m = (a + b) / 2
    gap = wavelength(b, d, 2) - wavelength(a, d, 2)
    theory = 2 / (d * math.cos(m))
    secant = (b - a) / gap
    return dict(mean=m / RAD, gap_angle=(b - a) / RAD, gap_lambda=gap,
                theory=theory, secant=secant)


def empty_row(**values) -> dict:
    row = dict.fromkeys(FIELDS, "")
    row.update(values)
    return row


def analyze(data: list[Measurement], green: float = 546.07, tolerance: float = 1) -> dict:
    if not all(math.isfinite(v) and v > 0 for v in (green, tolerance)):
        raise ValueError("定标波长和角度允差必须为正的有限数。")
    angles = [r.theta for r in data if r.part == PARTS[0] and r.color == "green"]
    mean, s = statistics.mean(angles), statistics.stdev(angles)
    ua, ub = s / math.sqrt(len(angles)), tolerance * 60 / (2 * math.sqrt(3))
    uc = math.hypot(ua, ub)
    d, ud, D, uD = calibrate(mean * RAD, uc * RAD, 1, green)
    tables = {part: [] for part in PARTS}
    for r in data:
        row = empty_row(row_type="measurement", color=r.color, line=r.line,
                        trial=r.trial, theta_arcsec=r.theta, theta_dms=dms(r.theta))
        row.update({key: dms(value, raw=True) for key, value in zip(ANGLES, r.readings)})
        if r.part == PARTS[0] and r.color == "green":
            row["lambda_nm"] = green
        elif r.part == PARTS[1]:
            row["lambda_nm"] = green
            row["d_nm"] = 2 * green / math.sin(r.theta * RAD)
            row["D_rad_per_nm"] = 2 / (row["d_nm"] * math.cos(r.theta * RAD))
        else:
            row["lambda_nm"] = wavelength(r.theta * RAD, d, 1 if r.part == PARTS[0] else 2)
        tables[r.part].append(row)
    tables[PARTS[0]].append(empty_row(row_type="mean", color="green",
        theta_arcsec=mean, theta_dms=dms(mean), lambda_nm=green,
        d_nm=d, u_d_nm=ud, D_rad_per_nm=D, u_D_rad_per_nm=uD))
    a, b = tables[PARTS[2]]
    dt = doublet(a["theta_arcsec"] * RAD, b["theta_arcsec"] * RAD, d)
    tables[PARTS[2]].append(empty_row(row_type="difference", color="yellow", line="b-a",
        theta_arcsec=dt["gap_angle"], theta_dms=dms(dt["gap_angle"]),
        lambda_nm=dt["gap_lambda"], D_rad_per_nm=dt["secant"]))
    tables[PARTS[2]].append(empty_row(row_type="theory", color="yellow", line="mean(a,b)",
        theta_arcsec=dt["mean"], theta_dms=dms(dt["mean"]),
        d_nm=d, D_rad_per_nm=dt["theory"]))
    second = tables[PARTS[1]][0]
    return dict(tables=tables, green=green, tolerance=tolerance, mean=mean,
                s=s, ua=ua, ub=ub, uc=uc, d=d, ud=ud, D=D, uD=uD, doublet=dt,
                d_difference=(second["d_nm"] / d - 1) * 100,
                D_ratio=second["D_rad_per_nm"] / D)


def pm(v: float, u: float) -> str:
    return f"{v:.2f} ± {u:.2f}"


def dispersion(v: float, u: float) -> str:
    return f"({v * 1e4:.4f} ± {u * 1e4:.4f})×10⁻⁴"


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows({k: f"{v:.12g}" if isinstance(v, float) else v
                          for k, v in row.items()} for row in rows)


def write_markdown(path: Path, r: dict) -> None:
    first, second, doubles = (r["tables"][part] for part in PARTS)
    r2, dt = second[0], r["doublet"]
    lines = [
        "# 光栅衍射实验数据与结果", "",
        "下标1、2表示读数窗；无撇号为正级次，带撇号为负级次；a、b表示同侧双黄线。",
        r"本组数据的$\varphi_1'$先加$360^\circ$作周角补偿，再代入", "",
        r"$$\theta=\frac{|\varphi_1-\varphi_1'|+|\varphi_2-\varphi_2'|}{4}.$$", "",
        "## 1. 一级光谱", "",
        "| 颜色 | 次数 | +1：φ₁ | +1：φ₂ | −1：φ′₁ | −1：φ′₂ | 衍射角θ | λ / nm |",
        "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for row in first:
        color = "绿（平均）" if row["row_type"] == "mean" else COLORS[row["color"]]
        lines.append("| " + " | ".join((color, str(row["trial"] or "—"),
            *(row[k] or "—" for k in ANGLES), row["theta_dms"],
            f"{row['lambda_nm']:.2f}")) + " |")
    lines += ["",
        f"绿光λ={r['green']:.2f} nm，平均衍射角θ={dms(r['mean'])}。",
        r"由$d\sin\theta=k\lambda$及$D=k/(d\cos\theta)$（$k=1$）：",
        f"d₁=({r['d']:.1f} ± {r['ud']:.1f}) nm，D₁={dispersion(r['D'], r['uD'])} rad/nm。",
        f"不确定度：uA={r['ua']:.2f}″，uB={r['ub']:.2f}″，uθ={r['uc']:.2f}″；"
        f"u(d₁)={r['ud']:.2f} nm，u(D₁)={r['uD']*1e7:.2f}×10⁻⁷ rad/nm。",
        r"紫、蓝、黄光按$\lambda=d_1\sin\theta$计算，结果见表。", "",
        "## 2. 二级绿光", "",
        "| 次数 | +2：φ₁ | +2：φ₂ | −2：φ′₁ | −2：φ′₂ | 衍射角θ |",
        "|---:|---:|---:|---:|---:|---:|",
        "| " + " | ".join((str(r2["trial"]), *(r2[k] for k in ANGLES), r2["theta_dms"])) + " |", "",
        r"取$k=2$，由$d\sin\theta=k\lambda$及$D=k/(d\cos\theta)$：",
        f"d₂={r2['d_nm']:.2f} nm，D₂={r2['D_rad_per_nm']*1e4:.4f}×10⁻⁴ rad/nm。",
        f"(d₂−d₁)/d₁={r['d_difference']:+.4f}%，D₂/D₁={r['D_ratio']:.4f}。", "",
        "## 3. 二级双黄线", "",
        "| 谱线 | +2：φ₁ | +2：φ₂ | −2：φ′₁ | −2：φ′₂ | 衍射角θ | λ / nm |",
        "|---|---:|---:|---:|---:|---:|---:|"]
    for row in doubles[:3]:
        lines.append("| " + " | ".join((row["line"], *(row[k] or "—" for k in ANGLES),
            row["theta_dms"], f"{row['lambda_nm']:.2f}")) + " |")
    lines += ["",
        r"按$\lambda=d_1\sin\theta/2$计算两条谱线的波长。",
        f"Δθ=θb−θa={dms(dt['gap_angle'])}，Δλ=λb−λa={dt['gap_lambda']:.2f} nm。",
        f"取θ=(θa+θb)/2={dms(dt['mean'])}：",
        f"DΔ=Δθ/Δλ={dt['secant']*1e4:.4f}×10⁻⁴ rad/nm；"
        f"D=k/(d₁ cosθ)={dt['theory']*1e4:.4f}×10⁻⁴ rad/nm。",
        "公式法不涉及双线小角间隔的差值运算，较可靠。", "",
        "CSV：phi_1、phi_2、phi_1_prime、phi_2_prime为原始读数；theta_arcsec为角秒，"
        "lambda_nm、d_nm、D_rad_per_nm为计算结果。u_d_nm、u_D_rad_per_nm仅用于一级绿光平均结果。"
        "difference行为b−a差值，theory行为公式法结果。", "",
        "复算：python scripts/lab1_grating.py。", ""]
    path.write_text("\n".join(lines), encoding="utf-8")

def tex_angle(text: str) -> str:
    return text.replace("°", r"^\circ").replace("′", "'").replace("″", "''")


def write_latex(directory: Path, r: dict) -> None:
    r2, dt = r["tables"][PARTS[1]][0], r["doublet"]
    values = dict(
        GreenWavelength=f"{r['green']:.2f}", Tolerance=f"{r['tolerance']:g}",
        GreenMean=tex_angle(dms(r["mean"])), UA=f"{r['ua']:.2f}",
        UB=f"{r['ub']:.2f}", UC=f"{r['uc']:.2f}",
        UCInRadians=rf"{r['uc']*RAD*1e4:.4f}\times10^{{-4}}",
        SpacingOne=f"{r['d']:.2f}", USpacingOne=f"{r['ud']:.2f}",
        SpacingOneReport=f"{r['d']:.1f}", USpacingOneReport=f"{r['ud']:.1f}",
        DispersionOne=rf"{r['D']*1e4:.4f}\times10^{{-4}}",
        UDispersionOne=rf"{r['uD']*1e7:.2f}\times10^{{-7}}",
        DispersionOneReport=rf"({r['D']*1e4:.4f}\pm{r['uD']*1e4:.4f})\times10^{{-4}}",
        SpacingTwo=f"{r2['d_nm']:.2f}",
        DispersionTwo=rf"{r2['D_rad_per_nm']*1e4:.4f}\times10^{{-4}}",
        SecondAngle=tex_angle(r2["theta_dms"]),
        SpacingDifference=f"{r['d_difference']:+.4f}",
        DispersionRatio=f"{r['D_ratio']:.4f}",
        DoubleMean=tex_angle(dms(dt["mean"])), GapAngle=tex_angle(dms(dt["gap_angle"])),
        GapAngleRadians=rf"{dt['gap_angle']*RAD*1e3:.4f}\times10^{{-3}}",
        GapLambda=f"{dt['gap_lambda']:.2f}",
        DispersionSecant=rf"{dt['secant']*1e4:.4f}\times10^{{-4}}",
        DispersionTheory=rf"{dt['theory']*1e4:.4f}\times10^{{-4}}")
    (directory / "grating_values.tex").write_text(
        "% 自动生成：python scripts/lab1_grating.py\n" +
        "\n".join(r"\newcommand{\Grating" + name + "}{" + value + "}"
                  for name, value in values.items()) + "\n", encoding="utf-8")
    tables = []
    captions = ("一级光谱读数、衍射角及波长", "二级绿光读数及衍射角",
                "二级双黄线读数、衍射角、波长及差值")
    math_symbol = chr(36)
    for part, caption, label in zip(PARTS, captions, ("first", "second", "doublet")):
        first, second = part == PARTS[0], part == PARTS[1]
        heads = (["颜色", "次数"] if first else ["次数"] if second else ["谱线"])
        heads += [r"$\varphi_1$", r"$\varphi_2$", r"$\varphi_1'$", r"$\varphi_2'$", r"$\theta$"]
        if not second:
            heads += [r"$\lambda/\mathrm{nm}$"]
        lines = [r"\begin{table}[htbp]", r"\centering\small",
                 r"\setlength{\tabcolsep}{3pt}", r"\caption{" + caption + "}",
                 r"\label{tab:grating-" + label + "}",
                 r"\begin{tabular}{" + "c" * len(heads) + "}", r"\toprule",
                 " & ".join(heads) + r"\\", r"\midrule"]
        rows = r["tables"][part][:3] if part == PARTS[2] else r["tables"][part]
        for row in rows:
            if first:
                name = "绿平均" if row["row_type"] == "mean" else COLORS[row["color"]]
                cells = [name, str(row["trial"] or "--")]
            else:
                cells = [str(row["trial"])] if second else [row["line"]]
            cells += [math_symbol + tex_angle(row[key]) + math_symbol if row[key] else "--"
                      for key in ANGLES]
            cells += [math_symbol + tex_angle(row["theta_dms"]) + math_symbol]
            if not second:
                cells += [math_symbol + f"{row['lambda_nm']:.2f}" + math_symbol]
            lines += [" & ".join(cells) + r"\\"]
        lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
        tables.append("\n".join(lines))
    (directory / "grating_tables.tex").write_text(
        "% 自动生成：python scripts/lab1_grating.py\n" + "\n\n".join(tables) + "\n",
        encoding="utf-8")

def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=RAW / "lab1_grating_data.csv")
    parser.add_argument("--output-dir", type=Path, default=RAW)
    parser.add_argument("--report-dir", type=Path, default=DOCS)
    parser.add_argument("--green-wavelength-nm", type=float, default=546.07)
    parser.add_argument("--tolerance-arcmin", type=float, default=1)
    args = parser.parse_args()
    result = analyze(read_measurements(args.input), args.green_wavelength_nm,
                     args.tolerance_arcmin)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    args.report_dir.mkdir(parents=True, exist_ok=True)
    for part, name in zip(PARTS, FILES):
        write_csv(args.output_dir / name, result["tables"][part])
    write_markdown(args.output_dir / "lab1_grating_data.md", result)
    write_latex(args.report_dir, result)
    print(f"一级绿光平均角：{dms(result['mean'])}")
    print(f"d1 = {pm(result['d'], result['ud'])} nm")
    print(f"D1 = {dispersion(result['D'], result['uD'])} rad/nm")
    print("已生成正式Markdown、三份CSV及报告数值/表格片段。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
