#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""声速测定：驻波法、相位比较法各作逐差和最小二乘处理。

运行：.venv/Scripts/python scripts/lab4_sound.py
本次已由实验者确认，相位法记录同一斜率直线，默认--phase-step full。
--phase-step full：相邻相位记录是同斜率直线，间距为一个波长。
--phase-step half：相邻相位记录正负斜率交替，间距为半波长。
参数必须与实际取点方式一致，不能按声速是否接近理论值选择。

原始CSV不修改；结果写入data/processed/lab4，报告组件写入实验目录。
仅由位置数据评定A类不确定度。实际频率不确定度若另有依据，可用
--frequency-uncertainty-hz指定；不借用思考题的10 Hz作为本实验参数。
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
import shutil
import statistics

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data/raw/lab4/lab4_sound_raw_data.csv"
OUT = ROOT / "data/processed/lab4"
REPORT = ROOT / "docs/2026-10-29_示波器的使用+声速测定"
LABELS = {"standing": "驻波法", "phase": "相位比较法"}
SOLVERS = {"difference": "逐差法", "least_squares": "最小二乘法"}


def rounded_pair(value: float, uncertainty: float) -> tuple[str, str]:
    """标准不确定度保留两位有效数字，结果保留到相同小数位。"""
    if uncertainty <= 0:
        return f"{value:.3f}", "0"
    digits = max(0, 1 - math.floor(math.log10(uncertainty)))
    return f"{value:.{digits}f}", f"{uncertainty:.{digits}f}"


def finite(row: dict, field: str) -> float:
    try:
        value = float(row[field])
    except (KeyError, ValueError, TypeError) as error:
        raise ValueError(f"缺少有效的{field}：{row}") from error
    if not math.isfinite(value):
        raise ValueError(f"{field}必须为有限数")
    return value


def read_raw(path: Path) -> dict:
    frequency, temperatures = [], []
    positions: dict[str, list[tuple[int, float]]] = {"standing": [], "phase": []}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            index = finite(row, "index")
            if index < 1 or not index.is_integer():
                raise ValueError("序号必须为正整数")
            kind = row.get("record_type")
            if kind == "frequency":
                frequency.append(finite(row, "frequency_Hz"))
            elif kind == "temperature":
                temperatures.append((int(index), finite(row, "temperature_C")))
            elif kind == "position" and row.get("method") in positions:
                positions[row["method"]].append((int(index), finite(row, "position_mm")))
            else:
                raise ValueError(f"未知记录类型或测量方法：{row}")
    if len(frequency) != 1 or frequency[0] <= 0:
        raise ValueError("应有一个正的谐振频率")
    temperatures.sort()
    if [i for i, _ in temperatures] != [1, 2, 3]:
        raise ValueError("应有编号1至3的三个温度读数")
    if any(t <= -273.15 for _, t in temperatures):
        raise ValueError("摄氏温度必须高于绝对零度")
    values = {}
    for method, rows in positions.items():
        rows.sort()
        if [i for i, _ in rows] != list(range(1, 13)):
            raise ValueError(f"{method}应有编号1至12的十二个位置，且不得重复")
        values[method] = [x for _, x in rows]
    return {"frequency_Hz": frequency[0], "temperatures_C": [t for _, t in temperatures], "positions": values}


def process_method(method: str, x: list[float], fraction: float) -> dict:
    """fraction为每次位置间隔占一个波长的比例。"""
    factor = 1 / fraction
    pairs = [{"method": method, "pair": i + 1, "x_i_mm": x[i],
              "x_i_plus_6_mm": x[i + 6], "distance_mm": x[i + 6] - x[i],
              "wavelength_mm": factor * (x[i + 6] - x[i]) / 6} for i in range(6)]
    wavelengths = [p["wavelength_mm"] for p in pairs]
    mean_wavelength = statistics.mean(wavelengths)
    u_difference = statistics.stdev(wavelengths) / math.sqrt(6)

    orders = list(range(1, 13))
    mean_i, mean_x = statistics.mean(orders), statistics.mean(x)
    sxx = sum((i - mean_i)**2 for i in orders)
    slope = sum((i - mean_i) * (xi - mean_x) for i, xi in zip(orders, x)) / sxx
    intercept = mean_x - slope * mean_i
    fitted = [intercept + slope * i for i in orders]
    residuals = [xi - fit for xi, fit in zip(x, fitted)]
    sse = sum(e**2 for e in residuals)
    sst = sum((xi - mean_x)**2 for xi in x)
    if slope <= 0 or sst == 0:
        raise ValueError("本次位置应按同向递增顺序记录；请检查输入与取点方式")
    u_slope = math.sqrt(sse / ((12 - 2) * sxx))
    return {
        "method": method, "spacing_wavelengths": fraction, "pairs": pairs,
        "difference": {"wavelength_mm": mean_wavelength, "u_A_wavelength_mm": u_difference},
        "least_squares": {"wavelength_mm": factor * slope, "u_A_wavelength_mm": factor * u_slope,
                          "slope_mm": slope, "intercept_mm": intercept, "u_A_slope_mm": u_slope,
                          "r_squared": 1 - sse / sst, "sse_mm2": sse},
        "fit_rows": [{"method": method, "index": i, "position_mm": xi,
                      "fit_position_mm": fit, "residual_mm": e}
                     for i, xi, fit, e in zip(orders, x, fitted, residuals)],
    }


def calculate(raw: dict, phase_step: str, frequency_uncertainty: float | None = None) -> dict:
    if frequency_uncertainty is not None and (not math.isfinite(frequency_uncertainty) or frequency_uncertainty < 0):
        raise ValueError("频率标准不确定度必须为非负有限数")
    if phase_step not in {"full", "half"}:
        raise ValueError("必须根据实际操作明确相位法取点间距")
    frequency = raw["frequency_Hz"]
    temperature = statistics.mean(raw["temperatures_C"])
    theory = 331.45 * math.sqrt(1 + temperature / 273.15)
    methods = [process_method(name, raw["positions"][name], 0.5 if name == "standing" or phase_step == "half" else 1.0)
               for name in ("standing", "phase")]
    summary = []
    for method in methods:
        for pair in method["pairs"]:
            pair["speed_m_s"] = frequency * pair["wavelength_mm"] / 1000
        for solver in ("difference", "least_squares"):
            result = method[solver]
            speed = frequency * result["wavelength_mm"] / 1000
            u_speed_a = frequency * result["u_A_wavelength_mm"] / 1000
            row = {"method": method["method"], "processing": solver,
                   "wavelength_mm": result["wavelength_mm"], "u_A_wavelength_mm": result["u_A_wavelength_mm"],
                   "speed_m_s": speed, "u_A_speed_m_s": u_speed_a,
                   "relative_error_percent": abs(speed - theory) / theory * 100,
                   "r_squared": result.get("r_squared")}
            if frequency_uncertainty is not None:
                row["u_speed_m_s"] = math.hypot(u_speed_a, result["wavelength_mm"] / 1000 * frequency_uncertainty)
            summary.append(row)
    result = {"frequency_Hz": frequency, "frequency_uncertainty_Hz": frequency_uncertainty,
              "temperatures_C": raw["temperatures_C"], "mean_temperature_C": temperature,
              "theoretical_speed_m_s": theory, "phase_step": phase_step,
              "methods": methods, "summary": summary,
              "qa_relative_uncertainty_percent": 100 * math.hypot(10 / 40000, 0.03 / 8.560)}
    fields = ["method", "processing", "wavelength_mm", "u_A_wavelength_mm", "speed_m_s", "u_A_speed_m_s", "relative_error_percent", "r_squared"]
    if frequency_uncertainty is not None:
        fields.append("u_speed_m_s")
    result["csv_tables"] = [
        {"name": "Summary", "filename": "sound_summary.csv", "fields": fields, "rows": summary},
        {"name": "Differences", "filename": "sound_successive_differences.csv",
         "fields": ["method", "pair", "x_i_mm", "x_i_plus_6_mm", "distance_mm", "wavelength_mm", "speed_m_s"],
         "rows": [p for m in methods for p in m["pairs"]]},
        {"name": "LinearFit", "filename": "sound_linear_fit.csv",
         "fields": ["method", "index", "position_mm", "fit_position_mm", "residual_mm"],
         "rows": [r for m in methods for r in m["fit_rows"]]},
    ]
    return result


def write_csvs(result: dict, output: Path) -> None:
    for table in result["csv_tables"]:
        with (output / table["filename"]).open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=table["fields"])
            writer.writeheader()
            for row in table["rows"]:
                writer.writerow({k: (f"{v:.12g}" if isinstance(v, float) else v) for k, v in row.items()})


def draw_fits(result: dict, output: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.sans-serif": ["Microsoft YaHei", "SimHei", "DejaVu Sans"],
                         "axes.unicode_minus": False, "font.size": 10})
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 4.0), constrained_layout=True)
    for ax, method in zip(axes, result["methods"]):
        rows, fit = method["fit_rows"], method["least_squares"]
        order = [r["index"] for r in rows]
        ax.scatter(order, [r["position_mm"] for r in rows], s=27, color="#245D8C", label="测量值", zorder=3)
        ax.plot(order, [r["fit_position_mm"] for r in rows], color="#B45032", linewidth=1.5, label="最小二乘直线")
        ax.text(0.04, 0.96, f"x/mm = {fit['slope_mm']:.6f} i {fit['intercept_mm']:+.6f}\n" + rf"$R^2={fit['r_squared']:.6f}$",
                transform=ax.transAxes, va="top", fontsize=9.5,
                bbox={"facecolor": "white", "edgecolor": "#DDDDDD", "alpha": 0.95})
        ax.set(title=LABELS[method["method"]], xlabel="位置序号 i", ylabel="接收端位置 x / mm", xticks=[1, 3, 5, 7, 9, 12])
        ax.grid(alpha=0.18)
        ax.legend(loc="lower right", frameon=False)
    fig.savefig(output / "sound_linear_fit_zh.png", dpi=220)
    plt.close(fig)


def write_markdown(result: dict, output: Path) -> None:
    rows, methods = result["summary"], result["methods"]
    phase_factor = "" if result["phase_step"] == "full" else "2"
    lines = ["# 声速测定：数据处理与误差分析", "",
             f"谐振频率：{result['frequency_Hz']/1000:.2f} kHz；温度读数：" + "、".join(f"{t:.2f}" for t in result["temperatures_C"]) + f" ℃；平均温度：{result['mean_temperature_C']:.2f} ℃。", "",
             r"理论声速：$v_{\mathrm{理论}}=331.45\sqrt{1+(t/{}^\circ\mathrm C)/273.15}$ m/s。", "",
             f"$t$为平均摄氏温度，计算得 **{result['theoretical_speed_m_s']:.3f} m/s**。", "",
             "## 逐差法", "",
             r"驻波法：$\lambda_i=2(x_{i+6}-x_i)/6$；相位比较法：$\lambda_i=" + phase_factor + r"(x_{i+6}-x_i)/6$。", "",
             r"$x_i$为第$i$个位置，$i=1,\ldots,6$；$\lambda_i$为对应逐差波长。驻波法相邻记录间距为半波长。", "",
             "相位法相邻记录间距为" + ("一个波长（同斜率直线）" if result["phase_step"] == "full" else "半波长（正负斜率交替）") + "。", "",
             r"$\bar\lambda=\frac16\sum_{i=1}^6\lambda_i$，$v=f\bar\lambda$；$\bar\lambda$为六个逐差波长的均值，$f$为谐振频率，$v$为声速。", "",
             "| 配对 | 驻波法位置差 / mm | 驻波法波长 / mm | 驻波法声速 / (m/s) | 相位法位置差 / mm | 相位法波长 / mm | 相位法声速 / (m/s) |",
             "|:---:|---:|---:|---:|---:|---:|---:|"]
    for a, b in zip(methods[0]["pairs"], methods[1]["pairs"]):
        lines.append(f"| {a['pair']}与{a['pair']+6} | {a['distance_mm']:.3f} | {a['wavelength_mm']:.6f} | {a['speed_m_s']:.3f} | {b['distance_mm']:.3f} | {b['wavelength_mm']:.6f} | {b['speed_m_s']:.3f} |")
    lines.append(f"| 平均 | | {rows[0]['wavelength_mm']:.6f} | {rows[0]['speed_m_s']:.3f} | | {rows[2]['wavelength_mm']:.6f} | {rows[2]['speed_m_s']:.3f} |")
    lines += ["", "## 最小二乘法", "",
              r"用全部12个位置拟合$x_i=a+bi$，保留截距：", "",
              r"$$b=\frac{\sum(i-\bar i)(x_i-\bar x)}{\sum(i-\bar i)^2},\qquad a=\bar x-b\bar i.$$", "",
              r"$a$为截距，$b$为相邻记录间距；$\bar i$、$\bar x$分别为序号和位置的均值。驻波法$\lambda=2b$，相位法$\lambda=" + phase_factor + r"b$。", ""]
    for method in methods:
        fit = method["least_squares"]
        lines.append(f"- {LABELS[method['method']]}：$x/\\mathrm{{mm}}={fit['slope_mm']:.6f}i{fit['intercept_mm']:+.6f}$，$R^2={fit['r_squared']:.8f}$。")
        lines.append(f"  波长 **{fit['wavelength_mm']:.6f} mm**，声速 **{result['frequency_Hz']*fit['wavelength_mm']/1000:.3f} m/s**。")
    lines += ["", "![位置与序号的最小二乘拟合](sound_linear_fit_zh.png)", "", "## 四种处理结果", "",
              r"相对误差：$E=|v-v_{\mathrm{理论}}|/v_{\mathrm{理论}}\times100\%$。$E$为相对理论声速的百分偏差。", "",
              "| 测量方法 | 处理方法 | 波长 / mm | 声速 / (m/s) | 声速A类不确定度 / (m/s) | 相对误差 / % |",
              "|:---|:---|---:|---:|---:|---:|"]
    for r in rows:
        speed, ua = rounded_pair(r["speed_m_s"], r["u_A_speed_m_s"])
        lines.append(f"| {LABELS[r['method']]} | {SOLVERS[r['processing']]} | {r['wavelength_mm']:.6f} | {speed} | {ua} | {r['relative_error_percent']:.3f} |")
    lines += ["", "## 不确定度与主要误差", "",
              r"逐差法：$u_A(\bar\lambda)=\sqrt{\sum(\lambda_i-\bar\lambda)^2/[6(6-1)]}$。", "",
              r"最小二乘法：$u_A(b)=\sqrt{\sum(x_i-a-bi)^2/[10\sum(i-\bar i)^2]}$。驻波法$u_A(\lambda)=2u_A(b)$，相位法$u_A(\lambda)=" + phase_factor + r"u_A(b)$。", "",
              r"$u_A$表示相应估计量的A类标准不确定度。声速统计项为$u_A(v)=f u_A(\lambda)$，计算时将mm换成m。", "",
              r"传播关系：$u_v/v=\sqrt{(u_f/f)^2+(u_\lambda/\lambda)^2}$；$u_v$、$u_f$、$u_\lambda$分别为声速、频率、波长的标准不确定度。", "",
              ("实际频率不确定度及位移仪器允差未给出，表中仅列位置数据产生的A类统计项。" if result["frequency_uncertainty_Hz"] is None else
               f"实际频率标准不确定度取{result['frequency_uncertainty_Hz']:.6g} Hz，含频率项的传播结果列于CSV的u_speed_m_s字段，仍未包含位移仪器的B类项。") + "思考题中的10 Hz只用于该题。", "",
              "反转时的空程差使转角与接收端位移失去同步，刻度盘与标尺的不匹配会使位置差失真。固定零点偏移可在位置差或拟合截距中消除，反向调节产生的位移失真则不能。", "",
              "接收信号极大值附近变化平缓，人眼难以精确判位；李萨如图形的直线状态也有判断误差。越过目标后回调，会将判位误差与空程差耦合。应退回足够距离后统一同向逼近，重复判位。", "",
              "逐差法和最小二乘法使用同一批位置，结果接近不能单独排除系统误差。", "",
              "## 思考题数值", "",
              f"第3题给定参数的声速相对标准不确定度为 **{result['qa_relative_uncertainty_percent']:.4f}%**。", "",
              "## 输出数据", "",
              "- [sound_summary.csv](sound_summary.csv)：四种处理的波长、声速、A类不确定度和相对误差。",
              "- [sound_successive_differences.csv](sound_successive_differences.csv)：两种测量方法各六个逐差配对。",
              "- [sound_linear_fit.csv](sound_linear_fit.csv)：全部位置、拟合位置与残差。", ""]
    lines += ["CSV中method为standing（驻波法）或phase（相位比较法）；processing为difference（逐差法）或least_squares（最小二乘法）。", ""]
    (output / "sound_results.md").write_text("\n".join(lines), encoding="utf-8")


def write_report_parts(result: dict, raw: dict, report: Path, source: Path, output: Path) -> None:
    report.mkdir(parents=True, exist_ok=True)
    values = {"SoundFrequencyKHz": f"{result['frequency_Hz']/1000:.2f}",
              "SoundMeanTemperature": f"{result['mean_temperature_C']:.2f}",
              "SoundTheorySpeed": f"{result['theoretical_speed_m_s']:.3f}",
              "SoundQaRelative": f"{result['qa_relative_uncertainty_percent']:.4f}",
              "SoundMinSpeed": f"{min(r['speed_m_s'] for r in result['summary']):.2f}",
              "SoundMaxSpeed": f"{max(r['speed_m_s'] for r in result['summary']):.2f}",
              "SoundMinError": f"{min(r['relative_error_percent'] for r in result['summary']):.2f}",
              "SoundMaxError": f"{max(r['relative_error_percent'] for r in result['summary']):.2f}",
              "SoundPhaseFactor": "" if result["phase_step"] == "full" else "2",
              "SoundPhaseStepText": "相位法同斜率直线的相邻记录间距为一个波长。" if result["phase_step"] == "full" else "相位法正、负斜率直线交替记录，间距为半波长。"}
    for i, t in enumerate(result["temperatures_C"], 1):
        values[f"SoundTemperature{['One','Two','Three'][i-1]}"] = f"{t:.2f}"
    for method in result["methods"]:
        prefix = "Standing" if method["method"] == "standing" else "Phase"
        fit = method["least_squares"]
        values[f"Sound{prefix}Slope"] = f"{fit['slope_mm']:.6f}"
        values[f"Sound{prefix}Intercept"] = f"{fit['intercept_mm']:.6f}"
        values[f"Sound{prefix}RSquared"] = f"{fit['r_squared']:.8f}"
        values[f"Sound{prefix}FitWavelength"] = f"{fit['wavelength_mm']:.6f}"
        values[f"Sound{prefix}FitSpeed"] = f"{result['frequency_Hz']*fit['wavelength_mm']/1000:.3f}"
    (report / "sound_values.tex").write_text("% 自动生成：scripts/lab4_sound.py\n" +
        "".join(f"\\newcommand{{\\{k}}}{{{v}}}\n" for k, v in values.items()), encoding="utf-8")

    position_lines = [r"\begin{tabular}{rrr}", r"\toprule", r"序号 & 驻波法位置/mm & 相位比较法位置/mm \\", r"\midrule"]
    for i, (x, y) in enumerate(zip(raw["positions"]["standing"], raw["positions"]["phase"]), 1):
        position_lines.append(f"{i} & {x:.3f} & {y:.3f} " + r"\\")
    position_lines += [r"\bottomrule", r"\end{tabular}"]
    (report / "sound_positions_table.tex").write_text("\n".join(position_lines) + "\n", encoding="utf-8")

    diff_lines = [r"\begin{tabular}{crrrrrr}", r"\toprule",
                  r"配对 & \multicolumn{3}{c}{驻波法} & \multicolumn{3}{c}{相位比较法} \\",
                  r" & 位置差/mm & $\lambda_i$/mm & $v_i$/(m/s) & 位置差/mm & $\lambda_i$/mm & $v_i$/(m/s) \\", r"\midrule"]
    for a, b in zip(result["methods"][0]["pairs"], result["methods"][1]["pairs"]):
        diff_lines.append(f"{a['pair']}与{a['pair']+6} & {a['distance_mm']:.3f} & {a['wavelength_mm']:.6f} & {a['speed_m_s']:.3f} & {b['distance_mm']:.3f} & {b['wavelength_mm']:.6f} & {b['speed_m_s']:.3f} " + r"\\")
    diff_lines += [r"\midrule", r"平均 & & " + f"{result['summary'][0]['wavelength_mm']:.6f} & {result['summary'][0]['speed_m_s']:.3f} & & {result['summary'][2]['wavelength_mm']:.6f} & {result['summary'][2]['speed_m_s']:.3f} " + r"\\",
                   r"\bottomrule", r"\end{tabular}"]
    (report / "sound_difference_table.tex").write_text("\n".join(diff_lines) + "\n", encoding="utf-8")

    summary_lines = [r"\begin{tabular}{llrrrr}", r"\toprule",
                     r"测量方法 & 处理方法 & $\lambda$/mm & $v$/(m/s) & $u_A(v)$/(m/s) & $E$/\% \\", r"\midrule"]
    for row in result["summary"]:
        speed, ua = rounded_pair(row["speed_m_s"], row["u_A_speed_m_s"])
        summary_lines.append(f"{LABELS[row['method']]} & {SOLVERS[row['processing']]} & {row['wavelength_mm']:.6f} & {speed} & {ua} & {row['relative_error_percent']:.3f} " + r"\\")
    summary_lines += [r"\bottomrule", r"\end{tabular}"]
    (report / "sound_summary_table.tex").write_text("\n".join(summary_lines) + "\n", encoding="utf-8")
    (report / "figures").mkdir(exist_ok=True)
    shutil.copy2(output / "sound_linear_fit_zh.png", report / "figures/sound_linear_fit_zh.png")
    # Public version: raw photographs are not required or copied.


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input", type=Path, default=RAW)
    parser.add_argument("--output", type=Path, default=OUT)
    parser.add_argument("--report-dir", type=Path, default=REPORT)
    parser.add_argument("--phase-step", choices=("full", "half"), default="full")
    parser.add_argument("--frequency-uncertainty-hz", type=float)
    args = parser.parse_args()
    raw = read_raw(args.input)
    result = calculate(raw, args.phase_step, args.frequency_uncertainty_hz)
    args.output.mkdir(parents=True, exist_ok=True)
    write_csvs(result, args.output)
    write_markdown(result, args.output)
    draw_fits(result, args.output)
    write_report_parts(result, raw, args.report_dir, args.input, args.output)
    (args.output / "sound_results.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"temperature_C={result['mean_temperature_C']:.4f}; theoretical_speed_m_s={result['theoretical_speed_m_s']:.9f}")
    for row in result["summary"]:
        print(f"{row['method']} {row['processing']}: v={row['speed_m_s']:.9f}; u_A={row['u_A_speed_m_s']:.9f}; E={row['relative_error_percent']:.6f}%")


if __name__ == "__main__":
    main()
