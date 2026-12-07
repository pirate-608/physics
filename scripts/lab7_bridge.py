#!/usr/bin/env python3
"""直流电桥：交换法测电阻及课件不确定度，非平衡电桥测Cu50温度系数。

运行：python scripts/lab7_bridge.py
原始CSV保持不变；结果写入data/processed/lab7及报告的数值、表格片段。
非平衡电桥按课件完整传递关系换算，初始0.4 mV保留为近似平衡记录；
电阻箱读数54.8 Ω是桥臂基准，后续8点的实测输出电压直接代入公式。
按实验者指定，第6、7组（60.2 ℃、64.5 ℃）作粗大误差剔除，默认用6点拟合。
--exclude-temperature 后不写序号可恢复8点拟合。初始温度点不参加拟合。
未知电阻的不确定度直接采用课件给定公式。
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
import shutil

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/lab7/lab7_raw_data.csv"
OUT = ROOT / "data/processed/lab7"
REPORT = ROOT / "docs/2026-11-26_直流电桥的应用"
ALPHA_REFERENCE = 0.00428
REFERENCE_URL = "https://www.guilcor.com/cu50"
DEFAULT_EXCLUDED_TEMPERATURE = (6, 7)


def read_raw(path: Path) -> dict:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    def one(experiment: str, record: str) -> dict:
        matches = [row for row in rows if row["experiment"] == experiment and row["record"] == record]
        if len(matches) != 1:
            raise ValueError(f"需有且仅有一条{experiment}/{record}记录")
        return matches[0]
    before, after = one("balance", "before_swap"), one("balance", "after_swap")
    ref = one("temperature", "reference")
    measurements = sorted((row for row in rows if row["experiment"] == "temperature"
                           and row["record"] == "measurement"), key=lambda r: int(r["index"]))
    if [int(row["index"]) for row in measurements] != list(range(1, 9)) or len(rows) != 11:
        raise ValueError("本次记录应包含交换前后各一行、一个基准点及8个升温测量点")
    return {
        "balance": {"r1_before_ohm": float(before["r1_ohm"]), "r2_before_ohm": float(before["r2_ohm"]),
                    "r1_after_ohm": float(after["r1_ohm"]), "r2_after_ohm": float(after["r2_ohm"]),
                    "rs_ohm": float(before["rs_ohm"]), "rs_swapped_ohm": float(after["rs_swapped_ohm"]),
                    "delta_d_div": float(after["delta_d_div"]), "delta_rs_ohm": float(after["delta_rs_ohm"])},
        "reference": {"temperature_C": float(ref["temperature_C"]), "voltage_mV": float(ref["voltage_mV"]),
                      "resistance_ohm": float(ref["reference_resistance_ohm"])},
        "measurements": [{"index": int(row["index"]), "temperature_C": float(row["temperature_C"]),
                          "voltage_mV": float(row["voltage_mV"])} for row in measurements],
    }


def balance_result(raw: dict, knob_count: int = 6) -> dict:
    r = raw.copy()
    if (r["r1_before_ohm"], r["r2_before_ohm"]) != (r["r1_after_ohm"], r["r2_after_ohm"]):
        raise ValueError("交换法的两次测量须保持同一比率臂")
    if min(r["rs_ohm"], r["rs_swapped_ohm"], r["delta_rs_ohm"], r["delta_d_div"], knob_count) <= 0:
        raise ValueError("电阻、灵敏度测量量和旋钮数须为正")
    resistance = math.sqrt(r["rs_ohm"] * r["rs_swapped_ohm"])
    # 灵敏度在交换后测量，因此以交换后的比较臂读数为分母。
    sensitivity = r["delta_d_div"] / (r["delta_rs_ohm"] / r["rs_swapped_ohm"])
    relative = math.hypot(0.001 + 0.002 * knob_count / r["rs_swapped_ohm"], 0.2 / sensitivity)
    r.update(knob_count=knob_count, resistance_ohm=resistance, sensitivity_div=sensitivity,
             relative_uncertainty=relative, relative_uncertainty_percent=relative*100,
             uncertainty_ohm=resistance*relative)
    return r


def resistance_from_voltage(voltage_mV: float, reference_ohm: float, supply_V: float) -> tuple[float, float]:
    voltage_V = voltage_mV / 1000
    if reference_ohm <= 0 or supply_V <= 0 or supply_V - 2*voltage_V <= 0:
        raise ValueError("桥臂、电源须为正，且换算分母E-2U须大于零")
    delta = 4 * reference_ohm * voltage_V / (supply_V - 2*voltage_V)
    return delta, reference_ohm + delta


def calculate(raw: dict, supply_V: float = 3.0, knob_count: int = 6,
              alpha_reference: float = ALPHA_REFERENCE,
              exclude_temperature: tuple[int, ...] | list[int] = DEFAULT_EXCLUDED_TEMPERATURE) -> dict:
    if alpha_reference <= 0:
        raise ValueError("标称温度系数须为正")
    excluded = set(exclude_temperature)
    indices = {r["index"] for r in raw["measurements"]}
    if excluded - indices:
        raise ValueError("排除序号须来自已有升温测量点")
    rows = []
    for item in raw["measurements"]:
        delta, resistance = resistance_from_voltage(item["voltage_mV"], raw["reference"]["resistance_ohm"], supply_V)
        rows.append({**item, "delta_resistance_ohm": delta, "resistance_ohm": resistance,
                     "included_in_fit": item["index"] not in excluded})
    selected = [r for r in rows if r["included_in_fit"]]
    if len(selected) < 3:
        raise ValueError("最小二乘拟合至少保留3个升温测量点")
    t = np.array([r["temperature_C"] for r in selected], dtype=float)
    resistance = np.array([r["resistance_ohm"] for r in selected], dtype=float)
    slope = float(np.sum((t-t.mean())*(resistance-resistance.mean())) / np.sum((t-t.mean())**2))
    intercept = float(resistance.mean() - slope*t.mean())
    predicted = slope*t + intercept
    residuals = resistance - predicted
    alpha = slope/intercept
    for row in rows:
        fit_value = slope*row["temperature_C"] + intercept
        row.update(fitted_resistance_ohm=float(fit_value), residual_ohm=float(row["resistance_ohm"]-fit_value))
    fit = {"n": len(selected), "total_n": len(rows), "slope_ohm_per_C": slope, "intercept_ohm": intercept,
           "alpha_per_C": alpha, "alpha_reference_per_C": alpha_reference,
           "relative_error_percent": abs(alpha-alpha_reference)/alpha_reference*100,
           "r_squared": float(1 - np.sum(residuals**2)/np.sum((resistance-resistance.mean())**2)),
           "reference_url": REFERENCE_URL}
    return {"supply_voltage_V": supply_V, "balance": balance_result(raw["balance"], knob_count),
            "reference": raw["reference"].copy(), "excluded_temperature_indices": sorted(excluded),
            "temperature_rows": rows, "temperature_fit": fit}


def csv_file(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def rounded_balance(result: dict) -> tuple[str, str]:
    digits = -math.floor(math.log10(result["uncertainty_ohm"]))
    displayed_digits = max(0, digits)
    return (f"{round(result['resistance_ohm'], digits):.{displayed_digits}f}",
            f"{round(result['uncertainty_ohm'], digits):.{displayed_digits}f}")


def write_results(out: Path, result: dict) -> None:
    out.mkdir(parents=True, exist_ok=True)
    csv_file(out/"balance_results.csv", [result["balance"]])
    csv_file(out/"temperature_results.csv", result["temperature_rows"])
    csv_file(out/"temperature_fit.csv", [result["temperature_fit"]])
    (out/"lab7_results.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    b, ref, f = result["balance"], result["reference"], result["temperature_fit"]
    displayed_resistance, displayed_uncertainty = rounded_balance(b)
    lines = ["# 直流电桥实验结果", "", "## 1．平衡电桥", "",
             "| 量 | 结果 |", "|---|---:|",
             f"| 未知电阻 Rₓ / Ω | {b['resistance_ohm']:.4f} |",
             f"| 灵敏度 S / 格 | {b['sensitivity_div']:.6f} |",
             f"| 相对不确定度 / % | {b['relative_uncertainty_percent']:.6f} |",
             f"| 不确定度 ΔRₓ / Ω | {b['uncertainty_ohm']:.8f} |", "",
             "采用课件公式：`S=Δd/(ΔRₛ/Rₛ)`；",
             "`ΔRₓ/Rₓ=√[(0.001+0.002m/Rₛ)²+(0.2/S)²]`，电阻按Ω计，m=6。",
             f"最终记为 **Rₓ=({displayed_resistance}±{displayed_uncertainty}) Ω**。本次手算0.2363 Ω与重算一致。", "",
             "## 2．卧式电桥", "",
             f"初始基准：t={ref['temperature_C']:.1f} ℃，R={ref['resistance_ohm']:.1f} Ω，U={ref['voltage_mV']:.1f} mV。",
             f"初始电压为最接近零的实测读数，初始点单列作基准；8个升温记录保留，其中{f['n']}点参与拟合。",
             "按课件完整式 `U=δE/(4+2δ)`，`δ=ΔR/R`，得 `ΔR=4RU/(E−2U)`、`Rₜ=R+ΔR`。",
             "后续实测电压直接代入，U及E均按V计，E=3.0 V。", "",
             "| 序号 | t / ℃ | U / mV | ΔR / Ω | Rₜ / Ω | 参与拟合 | 拟合值 / Ω | 残差 / Ω |",
             "|---:|---:|---:|---:|---:|:---:|---:|---:|"]
    for row in result["temperature_rows"]:
        lines.append(f"| {row['index']} | {row['temperature_C']:.1f} | {row['voltage_mV']:.1f} | {row['delta_resistance_ohm']:.6f} | {row['resistance_ohm']:.6f} | {'是' if row['included_in_fit'] else '否'} | {row['fitted_resistance_ohm']:.6f} | {row['residual_ohm']:+.6f} |")
    omitted = [r for r in result["temperature_rows"] if not r["included_in_fit"]]
    if omitted:
        label = "、".join(f"第{r['index']}组（{r['temperature_C']:.1f} ℃）" for r in omitted)
        lines += ["", f"按实验者指定，{label}作粗大误差剔除。R²按保留的{f['n']}点计算。"]
    lines += ["", "最小二乘拟合 `Rₜ=kt+b`，由 `Rₜ=R₀(1+αt)`，得 `R₀=b`、`α=k/b`。", "",
              "| 量 | 结果 |", "|---|---:|",
              f"| 斜率 k / (Ω/℃) | {f['slope_ohm_per_C']:.9f} |",
              f"| 截距 R₀ / Ω | {f['intercept_ohm']:.9f} |",
              f"| 温度系数 α / ℃⁻¹ | {f['alpha_per_C']:.10f} |",
              f"| R² | {f['r_squared']:.8f} |",
              f"| 标称温度系数 / ℃⁻¹ | {f['alpha_reference_per_C']:.8f} |",
              f"| 相对误差 / % | {f['relative_error_percent']:.4f} |", "",
              f"比较值来源：[GUILCOR Cu50产品资料]({f['reference_url']})。", "",
              "![Cu50电阻—温度拟合](bridge_rt_fit_zh.png)", ""]
    (out/"lab7_results.md").write_text("\n".join(lines), encoding="utf-8")


def plot_fit(out: Path, result: dict) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.sans-serif": ["Microsoft YaHei", "SimHei", "DejaVu Sans"],
                         "axes.unicode_minus": False, "font.size": 11})
    rows, f = result["temperature_rows"], result["temperature_fit"]
    t = np.array([r["temperature_C"] for r in rows])
    r = np.array([row["resistance_ohm"] for row in rows])
    x = np.linspace(t.min()-1.5, t.max()+1.5, 200)
    fig, ax = plt.subplots(figsize=(7.8, 5.1), layout="constrained")
    mask = np.array([row["included_in_fit"] for row in rows], dtype=bool)
    ax.scatter(t[mask], r[mask], color="#245b80", s=40, label=f"参与拟合（{f['n']}组）", zorder=3)
    if (~mask).any():
        ax.scatter(t[~mask], r[~mask], color="#8b9299", marker="x", s=55, label="剔除点", zorder=3)
    ax.plot(x, f["slope_ohm_per_C"]*x + f["intercept_ohm"], color="#b45236", lw=1.8, label="最小二乘直线")
    equation = (rf"$R_t = {f['slope_ohm_per_C']:.6f} t + {f['intercept_ohm']:.6f}$" + "\n" +
                rf"$R^2 = {f['r_squared']:.6f}$" + "\n" + r"$R_t$以Ω计，t以℃计")
    ax.text(0.03, 0.97, equation, transform=ax.transAxes, va="top", ha="left", fontsize=10.5,
            bbox={"facecolor": "white", "edgecolor": "#d2d8dc", "boxstyle": "round,pad=0.45"})
    ax.set(xlabel="温度 t / ℃", ylabel=r"铜电阻 $R_t$ / Ω", title="Cu50电阻与温度的关系")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(alpha=0.22)
    ax.legend(loc="lower right", frameon=False)
    fig.savefig(out/"bridge_rt_fit_zh.png", dpi=240)
    fig.savefig(out/"bridge_rt_fit_zh.svg")
    plt.close(fig)


def tex_table(path: Path, alignment: str, headers: list[str], rows: list[list[str]]) -> None:
    lines = [r"\begin{tabular}{"+alignment+"}", r"\toprule", " & ".join(headers)+r" \\", r"\midrule"]
    lines += [" & ".join(row)+r" \\" for row in rows]
    lines += [r"\bottomrule", r"\end{tabular}"]
    path.write_text("\n".join(lines)+"\n", encoding="utf-8")


def write_report_parts(report: Path, out: Path, result: dict) -> None:
    report.mkdir(parents=True, exist_ok=True)
    (report/"figures").mkdir(exist_ok=True)
    b, ref, f = result["balance"], result["reference"], result["temperature_fit"]
    displayed_resistance, displayed_uncertainty = rounded_balance(b)
    macros = {"BridgeRx": f"{b['resistance_ohm']:.1f}", "BridgeRs": f"{b['rs_ohm']:.1f}",
              "BridgeRsPrime": f"{b['rs_swapped_ohm']:.1f}", "BridgeKnobs": str(b["knob_count"]),
              "BridgeSensitivity": f"{b['sensitivity_div']:.0f}",
              "BridgeDeltaD": f"{b['delta_d_div']:g}", "BridgeDeltaRs": f"{b['delta_rs_ohm']:g}",
              "BridgeRelativeUncertaintyPercent": f"{b['relative_uncertainty_percent']:.6f}",
              "BridgeUncertainty": f"{b['uncertainty_ohm']:.6f}",
              "BridgeRxRounded": displayed_resistance, "BridgeUncertaintyRounded": displayed_uncertainty,
              "BridgeInitialTemperature": f"{ref['temperature_C']:.1f}",
              "BridgeReferenceResistance": f"{ref['resistance_ohm']:.1f}",
              "BridgeInitialVoltage": f"{ref['voltage_mV']:.1f}",
              "BridgeSupplyVoltage": f"{result['supply_voltage_V']:.1f}",
              "BridgeSlope": f"{f['slope_ohm_per_C']:.8f}", "BridgeIntercept": f"{f['intercept_ohm']:.8f}",
              "BridgeAlphaMilli": f"{f['alpha_per_C']*1000:.5f}",
              "BridgeAlphaReferenceMilli": f"{f['alpha_reference_per_C']*1000:g}",
              "BridgeRSquared": f"{f['r_squared']:.6f}", "BridgeAlphaErrorPercent": f"{f['relative_error_percent']:.2f}",
              "BridgeFitCount": str(f["n"])}
    excluded_temperatures = [f"{r['temperature_C']:.1f}" for r in result["temperature_rows"] if not r["included_in_fit"]]
    macros["BridgeFitExclusionNote"] = ("；按实验者指定，剔除"+"、".join(excluded_temperatures)+" ℃测量点") if excluded_temperatures else ""
    (report/"bridge_values.tex").write_text("% 自动生成：python scripts/lab7_bridge.py\n"+
        "".join(f"\\newcommand{{\\{name}}}{{{value}}}\n" for name,value in macros.items()), encoding="utf-8")
    tex_table(report/"bridge_balance_table.tex", "lrrrrrr",
              ["状态", "$R_1$/Ω", "$R_2$/Ω", "$R_S$/Ω", "$R'_S$/Ω", "$\\Delta d$/格", "$\\Delta R_S$/Ω"],
              [["交换前", f"{b['r1_before_ohm']:.1f}", f"{b['r2_before_ohm']:.1f}", f"{b['rs_ohm']:.1f}", "---", "---", "---"],
               ["交换后", f"{b['r1_after_ohm']:.1f}", f"{b['r2_after_ohm']:.1f}", "---", f"{b['rs_swapped_ohm']:.1f}", f"{b['delta_d_div']:g}", f"{b['delta_rs_ohm']:g}"]])
    tex_table(report/"bridge_temperature_table.tex", "rrrrr",
              ["序号", "$t$/℃", "$U_g$/mV", "$\\Delta R$/Ω", "$R_t$/Ω"],
              [[str(r["index"])+(r"$^{\ast}$" if not r["included_in_fit"] else ""), f"{r['temperature_C']:.1f}", f"{r['voltage_mV']:.1f}",
                f"{r['delta_resistance_ohm']:.4f}", f"{r['resistance_ohm']:.4f}"] for r in result["temperature_rows"]])
    shutil.copy2(out/"bridge_rt_fit_zh.png", report/"figures/bridge_rt_fit_zh.png")
    prelab = report/"prelab_report.tex"
    if prelab.exists():
        content = prelab.read_text(encoding="utf-8").split(r"\section*{1. 实验综述}", 1)[1].split(r"\end{document}", 1)[0]
        content = r"\subsection*{实验综述}" + content
        content = content.replace(r"\section*{2. 实验重点}", r"\subsection*{实验重点}")
        content = content.replace(r"\section*{3. 实验难点}", r"\subsection*{实验难点}")
        content = content.replace(r"\subsection*{（1）", r"\subsubsection*{（1）")
        content = content.replace(r"\subsection*{（2）", r"\subsubsection*{（2）")
        (report/"prelab_content.tex").write_text(content.strip()+"\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input", type=Path, default=RAW)
    parser.add_argument("--output-dir", type=Path, default=OUT)
    parser.add_argument("--report-dir", type=Path, default=REPORT)
    parser.add_argument("--supply-voltage-v", type=float, default=3.0)
    parser.add_argument("--knobs", type=int, default=6)
    parser.add_argument("--alpha-reference", type=float, default=ALPHA_REFERENCE)
    parser.add_argument("--exclude-temperature", type=int, nargs="*", default=list(DEFAULT_EXCLUDED_TEMPERATURE), metavar="INDEX",
                        help="不参与拟合的升温测量序号，默认6、7；仅写该选项则保留全部8点")
    args = parser.parse_args()
    result = calculate(read_raw(args.input), args.supply_voltage_v, args.knobs, args.alpha_reference, args.exclude_temperature)
    write_results(args.output_dir, result)
    plot_fit(args.output_dir, result)
    write_report_parts(args.report_dir, args.output_dir, result)
    b, f = result["balance"], result["temperature_fit"]
    print(f"Rx={b['resistance_ohm']:.8f} ohm; S={b['sensitivity_div']:.8f}; Delta Rx={b['uncertainty_ohm']:.10f} ohm")
    print(f"R(t)={f['slope_ohm_per_C']:.10f} t + {f['intercept_ohm']:.10f}; R2={f['r_squared']:.10f}")
    print(f"alpha={f['alpha_per_C']:.10f} /C; relative error={f['relative_error_percent']:.6f}%")


if __name__ == "__main__":
    main()
