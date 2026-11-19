#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""动态法测杨氏模量：零点修正、顶点式二次拟合和不确定度传播。

运行：.venv/Scripts/python.exe scripts/lab6_young_modulus.py
六次长度、直径读数；35 mm频率留空，其余九点最小二乘拟合。
通过等价线性二次模型求解，再变换为f=a(x-b)^2+c；参数标准误差
来自残差方差和参数协方差，包含顶点变换中的协方差项。
频率B类分量按已确认的0.1/sqrt(3) Hz保留，视为共同频率偏差。
按课件以3*s_c估计拟合频率误差，合入B类后用于课程规定的传播公式。
另存常规合成标准不确定度，二者在结果文件中分别标明。
原始CSV和预习报告不修改。
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
import shutil

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data/raw/lab6/lab6_raw_data.csv"
OUT = ROOT / "data/processed/lab6"
REPORT = ROOT / "docs/2026-11-19_动态法测量材料杨氏模量"
TOLERANCES = {"L": 0.2, "d": 0.004, "m": 0.001, "f1": 0.1}


def read_raw(path: Path) -> dict:
    grouped = {kind: [] for kind in ("length", "diameter", "zero", "mass", "resonance")}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            kind = row.get("record_type")
            if kind not in grouped:
                raise ValueError(f"未知记录类型：{kind}")
            grouped[kind].append(row)
    fields = {"length": "length_mm", "diameter": "diameter_reading_mm",
              "zero": "zero_reading_mm", "mass": "mass_g"}
    result = {}
    for kind, field in fields.items():
        rows = sorted(grouped[kind], key=lambda row: int(row["index"]))
        count = 6 if kind in ("length", "diameter") else 1
        if [int(row["index"]) for row in rows] != list(range(1, count + 1)):
            raise ValueError(f"{kind}应有{count}个连续编号的记录")
        values = np.array([float(row[field]) for row in rows])
        if not np.all(np.isfinite(values)) or (kind != "zero" and np.any(values <= 0)):
            raise ValueError(f"{kind}读数无效")
        result[kind] = values if count > 1 else float(values[0])
    records = sorted(grouped["resonance"], key=lambda row: int(row["index"]))
    if [int(row["index"]) for row in records] != list(range(1, 11)):
        raise ValueError("应保留编号1至10的全部悬挂位置记录")
    result["positions"] = np.array([float(row["position_mm"]) for row in records])
    result["frequencies"] = [None if not row["frequency_Hz"].strip() else float(row["frequency_Hz"])
                             for row in records]
    if not np.array_equal(result["positions"], np.arange(5, 51, 5)):
        raise ValueError("本次悬挂位置应为5至50 mm，间隔5 mm")
    if any(f is not None and (not math.isfinite(f) or f <= 0) for f in result["frequencies"]):
        raise ValueError("频率应为正数或空值")
    if [i for i, f in enumerate(result["frequencies"]) if f is None] != [6]:
        raise ValueError("本次仅35 mm处频率缺测，应留空")
    result["corrected_diameters"] = result["diameter"] - result["zero"]
    if np.any(result["corrected_diameters"] <= 0):
        raise ValueError("零点修正后直径应为正数")
    return result


def quadratic_fit(x: np.ndarray, y: np.ndarray) -> dict:
    center, scale = float(x.mean()), float(np.ptp(x) / 2)
    z = (x - center) / scale
    design = np.column_stack((z ** 2, z, np.ones_like(z)))
    coefficients, _, rank, singular = np.linalg.lstsq(design, y, rcond=None)
    if rank != 3 or len(x) <= 3:
        raise ValueError("有效点不足以拟合二次曲线并估计参数误差")
    A, B, C = coefficients
    if A <= 0:
        raise ValueError("拟合曲线应开口向上")
    predicted = design @ coefficients
    residual = y - predicted
    sse = float(residual @ residual)
    variance = sse / (len(y) - 3)
    _, _, vt = np.linalg.svd(design, full_matrices=False)
    covariance_scaled = variance * (vt.T @ np.diag(1 / singular ** 2) @ vt)
    a, b, c = A / scale ** 2, center - scale * B / (2 * A), C - B ** 2 / (4 * A)
    jacobian = np.array([[1 / scale ** 2, 0, 0],
                         [scale * B / (2 * A ** 2), -scale / (2 * A), 0],
                         [B ** 2 / (4 * A ** 2), -B / (2 * A), 1]])
    covariance = jacobian @ covariance_scaled @ jacobian.T
    if not x.min() < b < x.max():
        raise ValueError("拟合最低点不在测量范围内")
    sst = float(np.sum((y - y.mean()) ** 2))
    return {"a_Hz_per_mm2": float(a), "b_mm": float(b), "c_Hz": float(c),
            "standard_errors": np.sqrt(np.diag(covariance)).tolist(),
            "covariance_abc": covariance.tolist(), "r_squared": 1 - sse / sst,
            "sse_Hz2": sse, "degrees_of_freedom": len(y) - 3,
            "residual_standard_deviation_Hz": math.sqrt(variance), "used_points": len(y)}


def calculate(raw: dict, frequency_multiplier: float) -> dict:
    if not math.isfinite(frequency_multiplier) or frequency_multiplier <= 0:
        raise ValueError("频率误差倍率应为正数")
    selected = np.array([f is not None for f in raw["frequencies"]])
    fit = quadratic_fit(raw["positions"][selected], np.array([f for f in raw["frequencies"] if f is not None]))
    L = float(raw["length"].mean())
    d = float(raw["corrected_diameters"].mean())
    m, f1 = raw["mass"], fit["c_Hz"]
    means = {"L": L, "d": d, "m": m, "f1": f1}
    u_a = {"L": float(raw["length"].std(ddof=1) / math.sqrt(6)),
           "d": float(raw["corrected_diameters"].std(ddof=1) / math.sqrt(6)),
           "m": 0.0, "f1": fit["standard_errors"][2]}
    powers, units = {"L": 3, "d": 4, "m": 1, "f1": 2}, {"L": "mm", "d": "mm", "m": "g", "f1": "Hz"}
    uncertainty = []
    for name in ("L", "d", "m", "f1"):
        u_b = TOLERANCES[name] / math.sqrt(3)
        combined = math.hypot(u_a[name], u_b)
        multiplier = frequency_multiplier if name == "f1" else 1.0
        delta = math.hypot(multiplier * u_a[name], u_b)
        uncertainty.append({"quantity": name, "value": means[name], "unit": units[name],
                            "tolerance": TOLERANCES[name], "u_A": u_a[name], "u_B": u_b,
                            "u_combined": combined, "delta_for_propagation": delta,
                            "propagated_relative_contribution": powers[name] * delta / means[name]})
    E = 1.6067 * f1 ** 2 * (L / 1000) ** 3 * (m / 1000) / (d / 1000) ** 4
    relative = math.sqrt(sum(row["propagated_relative_contribution"] ** 2 for row in uncertainty))
    standard_relative = math.sqrt(sum((powers[row["quantity"]] * row["u_combined"] / row["value"]) ** 2
                                      for row in uncertainty))
    fit_rows = []
    for index, (x, measured) in enumerate(zip(raw["positions"], raw["frequencies"]), 1):
        predicted = fit["a_Hz_per_mm2"] * (float(x) - fit["b_mm"]) ** 2 + f1
        fit_rows.append({"index": index, "position_mm": float(x), "position_over_length": float(x / L),
                         "frequency_Hz": measured, "fit_frequency_Hz": predicted,
                         "residual_Hz": None if measured is None else measured - predicted,
                         "fit_used": int(measured is not None)})
    return {"length_mm": L, "diameter_reading_mean_mm": float(raw["diameter"].mean()),
            "zero_reading_mm": raw["zero"], "diameter_mm": d, "mass_g": m,
            "fit": fit, "fit_rows": fit_rows, "uncertainties": uncertainty,
            "frequency_error_multiplier": frequency_multiplier,
            "young_modulus_Pa": E, "delta_young_modulus_Pa": E * relative,
            "relative_uncertainty_percent": relative * 100,
            "standard_young_uncertainty_Pa": E * standard_relative,
            "standard_relative_uncertainty_percent": standard_relative * 100,
            "theoretical_node_mm": 0.224 * L, "aspect_ratio": L / d}


def write_csv(path: Path, fields: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: "" if row.get(key) is None else row.get(key, "") for key in fields})


def table_text(headers: list[str], rows: list[list[str]]) -> str:
    return "\n".join(["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
                     + ["| " + " | ".join(row) + " |" for row in rows])


def write_results(out: Path, raw: dict, result: dict) -> None:
    out.mkdir(parents=True, exist_ok=True)
    parameters = [{"index": i + 1, "length_mm": float(L), "diameter_reading_mm": float(dr),
                   "zero_reading_mm": raw["zero"], "diameter_mm": float(d)}
                  for i, (L, dr, d) in enumerate(zip(raw["length"], raw["diameter"], raw["corrected_diameters"]))]
    parameters.append({"index": "mean", "length_mm": result["length_mm"],
                       "diameter_reading_mm": result["diameter_reading_mean_mm"],
                       "zero_reading_mm": raw["zero"], "diameter_mm": result["diameter_mm"]})
    write_csv(out / "young_parameters.csv", ["index", "length_mm", "diameter_reading_mm", "zero_reading_mm", "diameter_mm"], parameters)
    write_csv(out / "young_resonance_fit.csv", list(result["fit_rows"][0]), result["fit_rows"])
    fit = result["fit"]
    fit_parameters = [{"parameter": key, "value": fit[field], "standard_error": error, "unit": unit}
                      for key, field, error, unit in zip(("a", "b", "c"), ("a_Hz_per_mm2", "b_mm", "c_Hz"),
                                                        fit["standard_errors"], ("Hz/mm^2", "mm", "Hz"))]
    write_csv(out / "young_fit_parameters.csv", ["parameter", "value", "standard_error", "unit"], fit_parameters)
    write_csv(out / "young_uncertainties.csv", list(result["uncertainties"][0]), result["uncertainties"])
    (out / "young_results.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    rows = [[str(row["index"]), f"{row['length_mm']:.3f}", f"{row['diameter_reading_mm']:.5f}", f"{row['diameter_mm']:.5f}"]
            for row in parameters]
    lines = ["# 动态法测量材料杨氏模量：处理结果", "", "## 铜棒参数", "",
             table_text(["次数", "L/mm", "直径读数/mm", "修正直径d/mm"], rows), "",
             f"零点读数 d₀={raw['zero']:.3f} mm；质量 m={raw['mass']:.3f} g。", "",
             "## 顶点式二次拟合", "", "35 mm处频率留空，其余9点拟合 f=a(x−b)²+c；x以mm计，f以Hz计。", "",
             table_text(["参数", "拟合值", "参数标准误差", "单位"],
                        [[row["parameter"], f"{row['value']:.9g}", f"{row['standard_error']:.9g}", row["unit"]] for row in fit_parameters]), "",
             f"基频 f₁=c={fit['c_Hz']:.6f} Hz；R²={fit['r_squared']:.6f}。",
             "参数标准误差由最小二乘协方差计算。", "", "## 不确定度", "",
             table_text(["量", "A类标准不确定度", "B类标准不确定度", "合成标准不确定度", "传播使用的Δ", "单位"],
                        [[row["quantity"], "—" if row["quantity"] == "m" else f"{row['u_A']:.6g}",
                          f"{row['u_B']:.6g}", f"{row['u_combined']:.6g}", f"{row['delta_for_propagation']:.6g}", row["unit"]]
                         for row in result["uncertainties"]]), "",
             "长度和直径由六次测量计算均值的A类分量；仪器允差均按均匀分布换算B类分量。",
             f"按课件，频率拟合误差取{result['frequency_error_multiplier']:g}倍c的标准误差，再与频率B类分量合成。",
             "长度、直径和质量的Δ取各自合成标准不确定度；频率Δ采用上述课件估计值。", "",
             r"$E=1.6067 f_1^2 L^3m/d^4$，代入SI单位。", "",
             r"$\Delta E/E=\sqrt{(3\Delta L/L)^2+(4\Delta d/d)^2+(\Delta m/m)^2+(2\Delta f_1/f_1)^2}$。", "",
             f"**E=({result['young_modulus_Pa']/1e9:.2f} ± {result['delta_young_modulus_Pa']/1e9:.2f}) GPa**（按课件估计的不确定度）；",
             f"相对不确定度 **{result['relative_uncertainty_percent']:.2f}%**。", "",
             "复现：`.venv/Scripts/python.exe scripts/lab6_young_modulus.py`。"]
    (out / "young_results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def plot_fit(out: Path, raw: dict, result: dict) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.sans-serif": ["Microsoft YaHei", "SimHei", "DejaVu Sans"],
                         "axes.unicode_minus": False, "font.size": 11})
    fit = result["fit"]
    a, b, c = fit["a_Hz_per_mm2"], fit["b_mm"], fit["c_Hz"]
    x = np.linspace(3, 52, 500)
    selected = [row for row in result["fit_rows"] if row["fit_used"]]
    fig, ax = plt.subplots(figsize=(7.2, 4.6), constrained_layout=True)
    ax.plot(x, a * (x - b) ** 2 + c, color="#245781", lw=1.8, label="二次拟合")
    ax.scatter([r["position_mm"] for r in selected], [r["frequency_Hz"] for r in selected],
               s=34, facecolors="white", edgecolors="#245781", linewidths=1.5, zorder=3, label="实测点")
    ax.scatter([b], [c], s=65, marker="*", color="#b54b38", zorder=4, label="拟合最低点")
    ax.annotate(f"最低点（{b:.2f} mm，{c:.2f} Hz）", (b, c), xytext=(23, 746.5),
                fontsize=10, color="#8c3528", arrowprops={"arrowstyle": "-", "color": "#b54b38"})
    ax.text(0.98, 0.96, f"f = {a:.6f}(x − {b:.3f})² + {c:.3f}\nR² = {fit['r_squared']:.4f}\nx以mm计，f以Hz计",
            transform=ax.transAxes, va="top", ha="right", fontsize=10,
            bbox={"facecolor": "white", "edgecolor": "#d5dce1", "boxstyle": "round,pad=0.5"})
    ax.set(xlabel="悬点距棒端的位置 x / mm", ylabel="共振频率 f / Hz", xlim=(0, 55), ylim=(741, 754.5))
    ax.grid(alpha=0.22)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(loc="lower left", frameon=False, fontsize=10)
    fig.savefig(out / "young_resonance_fit.png", dpi=240)
    plt.close(fig)


def tex_table(path: Path, alignment: str, headers: list[str], rows: list[list[str]]) -> None:
    content = [r"\begin{tabular}{" + alignment + "}", r"\toprule", " & ".join(headers) + r" \\", r"\midrule"]
    content += [" & ".join(row) + r" \\" for row in rows]
    content += [r"\bottomrule", r"\end{tabular}"]
    path.write_text("\n".join(content) + "\n", encoding="utf-8")


def report_parts(report: Path, out: Path, raw: dict, result: dict, image: Path | None = None) -> None:
    report.mkdir(parents=True, exist_ok=True)
    (report / "figures").mkdir(exist_ok=True)
    # Public version: raw photographs are not copied.
    shutil.copy2(out / "young_resonance_fit.png", report / "figures/young_resonance_fit.png")
    fit = result["fit"]
    macros = {"YoungLength": f"{result['length_mm']:.3f}", "YoungDiameter": f"{result['diameter_mm']:.5f}",
              "YoungDiameterReading": f"{result['diameter_reading_mean_mm']:.5f}", "YoungZero": f"{raw['zero']:.3f}",
              "YoungMass": f"{raw['mass']:.3f}", "YoungFOne": f"{fit['c_Hz']:.4f}", "YoungBFit": f"{fit['b_mm']:.4f}",
              "YoungBFitRounded": f"{fit['b_mm']:.2f}",
              "YoungAFit": f"{fit['a_Hz_per_mm2']:.7f}", "YoungRSquared": f"{fit['r_squared']:.4f}",
              "YoungFStandardError": f"{fit['standard_errors'][2]:.5f}",
              "YoungFrequencyMultiplier": f"{result['frequency_error_multiplier']:g}",
              "YoungDeltaFrequency": f"{result['uncertainties'][3]['delta_for_propagation']:.5f}",
              "YoungE": f"{result['young_modulus_Pa']/1e9:.5f}",
              "YoungERounded": f"{result['young_modulus_Pa']/1e9:.2f}",
              "YoungDeltaE": f"{result['delta_young_modulus_Pa']/1e9:.5f}",
              "YoungDeltaERounded": f"{result['delta_young_modulus_Pa']/1e9:.2f}",
              "YoungRelativeUncertainty": f"{result['relative_uncertainty_percent']:.2f}",
              "YoungNode": f"{result['theoretical_node_mm']:.2f}", "YoungAspect": f"{result['aspect_ratio']:.1f}"}
    lines = ["% 自动生成：.venv/Scripts/python.exe scripts/lab6_young_modulus.py"]
    lines += [f"\\newcommand{{\\{name}}}{{{value}}}" for name, value in macros.items()]
    (report / "young_values.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
    rows = [[str(i+1), f"{L:.1f}", f"{dr:.3f}", f"{d:.3f}"]
            for i, (L, dr, d) in enumerate(zip(raw["length"], raw["diameter"], raw["corrected_diameters"]))]
    rows.append(["平均值", macros["YoungLength"], macros["YoungDiameterReading"], macros["YoungDiameter"]])
    tex_table(report / "young_parameters_table.tex", "crrr", ["次数", "$L$/mm", "直径读数/mm", "修正直径$d$/mm"], rows)
    rows = [[f"{r['position_mm']:.0f}", f"{r['position_over_length']:.4f}",
             "---" if r["frequency_Hz"] is None else f"{r['frequency_Hz']:.1f}"] for r in result["fit_rows"]]
    tex_table(report / "young_frequency_table.tex", "rrr", ["$x$/mm", "$x/\\bar L$", "$f$/Hz"], rows)
    rows = [["$a$", f"{fit['a_Hz_per_mm2']:.7f}", f"{fit['standard_errors'][0]:.7f}", r"Hz/mm$^2$"],
            ["$b$", f"{fit['b_mm']:.4f}", f"{fit['standard_errors'][1]:.4f}", "mm"],
            ["$c$", f"{fit['c_Hz']:.4f}", f"{fit['standard_errors'][2]:.4f}", "Hz"]]
    tex_table(report / "young_fit_parameters_table.tex", "crrl", ["参数", "拟合值", "参数标准误差", "单位"], rows)
    rows = [[f"${row['quantity'] if row['quantity'] != 'f1' else 'f_1'}$", row["unit"],
             "---" if row["quantity"] == "m" else f"{row['u_A']:.5f}",
             f"{row['u_B']:.5f}", f"{row['u_combined']:.5f}"] for row in result["uncertainties"]]
    tex_table(report / "young_uncertainty_table.tex", "ccrrr", ["量", "单位", "$u_A$", "$u_B$", "$u$"], rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=RAW)
    parser.add_argument("--output-dir", type=Path, default=OUT)
    parser.add_argument("--report-dir", type=Path, default=REPORT)
    parser.add_argument("--raw-image", type=Path, help="兼容参数；公开版本不读取原始照片")
    parser.add_argument("--frequency-error-multiplier", type=float, default=3.0,
                        help="课件频率拟合误差倍率，默认3；取1时使用常规合成标准不确定度")
    args = parser.parse_args()
    raw = read_raw(args.input)
    result = calculate(raw, args.frequency_error_multiplier)
    write_results(args.output_dir, raw, result)
    plot_fit(args.output_dir, raw, result)
    report_parts(args.report_dir, args.output_dir, raw, result, args.raw_image)
    print(f"f1 = {result['fit']['c_Hz']:.6f} Hz, R2 = {result['fit']['r_squared']:.6f}")
    print(f"E = ({result['young_modulus_Pa']/1e9:.5f} +/- {result['delta_young_modulus_Pa']/1e9:.5f}) GPa")
    print(f"relative uncertainty = {result['relative_uncertainty_percent']:.6f}%")


if __name__ == "__main__":
    main()
