#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""弗兰克赫兹自动法：五次、每次七峰，逐差求激发能与不确定度。

运行：python scripts/lab5_franck_hertz.py
七峰取1↔5、2↔6、3↔7三对，每对跨四个峰间隔；原始七峰全部保留。
A类分量由五次独立测量的均值计算；指导书加速电压精度为±1%，
按电压标度的相对允差、均匀分布换算B类分量，不随重复次数缩小。
理论比较值按用户指定取11.64 eV，不使用未舍入的11.635 eV。
原始文件不修改；导出CSV、Markdown、JSON及报告数值和表格。
"""
from __future__ import annotations

import argparse
import csv
from decimal import Decimal, localcontext
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data/raw/lab5/lab5_raw_data.csv"
OUTPUT = ROOT / "data/processed/lab5"
REPORT = ROOT / "docs/2026-11-12_弗兰克赫兹实验"
D = Decimal
PAIRS = ((1, 5), (2, 6), (3, 7))


def positive_decimal(value: str) -> Decimal:
    result = D(value)
    if not result.is_finite() or result <= 0:
        raise ValueError(f"数值应为有限正数：{value}")
    return result


def read_raw(path: Path) -> dict[int, list[Decimal]]:
    records: dict[tuple[int, int], Decimal] = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != ["trial", "peak", "acceleration_voltage_V"]:
            raise ValueError("CSV字段应为trial,peak,acceleration_voltage_V")
        for row in reader:
            trial, peak = int(row["trial"]), int(row["peak"])
            key = trial, peak
            if key in records:
                raise ValueError(f"重复峰位：{key}")
            records[key] = positive_decimal(row["acceleration_voltage_V"])
    expected = {(trial, peak) for trial in range(1, 6) for peak in range(1, 8)}
    if records.keys() != expected:
        raise ValueError("本次实验应有五次测量，每次峰序号为1至7")
    trials = {trial: [records[trial, peak] for peak in range(1, 8)] for trial in range(1, 6)}
    if any(any(a >= b for a, b in zip(values, values[1:])) for values in trials.values()):
        raise ValueError("同次测量的峰电压应按峰序号递增")
    return trials


def calculate(trials: dict[int, list[Decimal]], reference: Decimal, tolerance: Decimal) -> dict:
    if not reference.is_finite() or reference <= 0 or not tolerance.is_finite() or tolerance < 0:
        raise ValueError("理论比较值应为正数，相对允差应为非负数")
    with localcontext() as context:
        context.prec = 40
        pairs, repeats = [], []
        for trial, voltages in sorted(trials.items()):
            estimates = []
            for pair, (low, high) in enumerate(PAIRS, 1):
                difference = voltages[high - 1] - voltages[low - 1]
                estimate = difference / (high - low)
                estimates.append(estimate)
                pairs.append({"trial": trial, "pair": pair, "peak_low": low, "peak_high": high,
                              "voltage_low_V": voltages[low - 1], "voltage_high_V": voltages[high - 1],
                              "voltage_difference_V": difference, "intervals": high - low,
                              "excitation_potential_V": estimate, "excitation_energy_eV": estimate})
            mean = sum(estimates) / len(estimates)
            repeats.append({"trial": trial, "estimates_V": estimates,
                            "excitation_potential_V": mean, "excitation_energy_eV": mean})
        count = len(repeats)
        mean = sum(row["excitation_energy_eV"] for row in repeats) / count
        squared = sum((row["excitation_energy_eV"] - mean) ** 2 for row in repeats)
        standard_deviation = (squared / (count - 1)).sqrt()
        u_a = (squared / (count * (count - 1))).sqrt()
        u_b = tolerance * mean / D(3).sqrt()
        combined = (u_a ** 2 + u_b ** 2).sqrt()
        return {"pairs": pairs, "repeats": repeats, "trial_count": count,
                "mean_potential_V": mean, "mean_energy_eV": mean,
                "standard_deviation_eV": standard_deviation,
                "u_A_energy_eV": u_a, "u_B_energy_eV": u_b, "u_energy_eV": combined,
                "reference_energy_eV": reference, "relative_voltage_tolerance": tolerance,
                "energy_difference_eV": mean - reference,
                "relative_error_percent": abs(mean - reference) / reference * 100}


def csv_table(path: Path, fields: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: format(row[field], ".9f") if isinstance(row.get(field), Decimal)
                             else row.get(field, "") for field in fields})


def json_ready(value):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, dict):
        return {str(key): json_ready(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_ready(item) for item in value]
    return value


def write_results(out: Path, result: dict) -> None:
    out.mkdir(parents=True, exist_ok=True)
    pair_fields = ["trial", "pair", "peak_low", "peak_high", "voltage_low_V", "voltage_high_V",
                   "voltage_difference_V", "intervals", "excitation_potential_V", "excitation_energy_eV"]
    csv_table(out / "franck_hertz_differences.csv", pair_fields, result["pairs"])
    rows = [{"record_type": "trial", **row} for row in result["repeats"]]
    rows.append({"record_type": "mean", "excitation_potential_V": result["mean_potential_V"],
                 "excitation_energy_eV": result["mean_energy_eV"],
                 **{field: result[field] for field in ["u_A_energy_eV", "u_B_energy_eV", "u_energy_eV",
                                                       "reference_energy_eV", "relative_error_percent"]}})
    csv_table(out / "franck_hertz_summary.csv",
              ["record_type", "trial", "excitation_potential_V", "excitation_energy_eV",
               "u_A_energy_eV", "u_B_energy_eV", "u_energy_eV", "reference_energy_eV", "relative_error_percent"], rows)
    (out / "franck_hertz_results.json").write_text(
        json.dumps(json_ready(result), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = ["# 弗兰克赫兹实验数据处理", "", "自动法测量5次，每次7个峰位。",
             "逐差配对为1↔5、2↔6、3↔7，每对电压差除以4，再取三对结果的平均值。", "",
             r"$d_{r,i}=(U_{r,i+4}-U_{r,i})/4,\quad U_r=\frac13\sum_{i=1}^3d_{r,i}$。", "",
             "其中，r为测量次数，i为配对序号，U为峰位电压（V），d为逐差得到的激发电势（V）。",
             "激发能以eV表示时，其数值等于激发电势以V表示时的数值。", "",
             "| 测量次数 | 第1、5峰逐差/V | 第2、6峰逐差/V | 第3、7峰逐差/V | 激发能/eV |",
             "| --- | --- | --- | --- | --- |"]
    for row in result["repeats"]:
        lines.append(f"| {row['trial']} | " + " | ".join(f"{x:.3f}" for x in row["estimates_V"])
                     + f" | {row['excitation_energy_eV']:.4f} |")
    lines += [f"| 平均值 | | | | **{result['mean_energy_eV']:.4f}** |", "",
              r"$u_A=\sqrt{\sum_{r=1}^5(E_r-\bar E)^2/[5(5-1)]}$：五次测量平均激发能的A类标准不确定度。",
              f"$u_A={result['u_A_energy_eV']:.6f}$ eV。", "",
              f"指导书加速电压精度为±{result['relative_voltage_tolerance']*100:g}%，按均匀分布换算：",
              r"$u_B=\delta\bar E/\sqrt3,\quad u=\sqrt{u_A^2+u_B^2}$。", "",
              "δ为相对允差，u_B为B类标准不确定度，u为合成标准不确定度。",
              f"$u_B={result['u_B_energy_eV']:.6f}$ eV，$u={result['u_energy_eV']:.6f}$ eV。", "",
              f"结果：**({result['mean_energy_eV']:.3f} ± {result['u_energy_eV']:.3f}) eV**（合成标准不确定度）。", "",
              f"理论比较值采用 **{result['reference_energy_eV']:.2f} eV**；相对误差为 **{result['relative_error_percent']:.2f}%**。", "",
              "复现：`python scripts/lab5_franck_hertz.py`。"]
    (out / "franck_hertz_results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_report_parts(report: Path, trials: dict[int, list[Decimal]], result: dict, image: Path | None = None) -> None:
    report.mkdir(parents=True, exist_ok=True)
    macros = {"FHMean": (result["mean_energy_eV"], 4), "FHMeanRounded": (result["mean_energy_eV"], 3),
              "FHStandardDeviation": (result["standard_deviation_eV"], 6),
              "FHUncertaintyA": (result["u_A_energy_eV"], 5),
              "FHUncertaintyB": (result["u_B_energy_eV"], 5),
              "FHUncertainty": (result["u_energy_eV"], 5),
              "FHUncertaintyRounded": (result["u_energy_eV"], 3),
              "FHReference": (result["reference_energy_eV"], 2),
              "FHErrorPercent": (result["relative_error_percent"], 2),
              "FHTolerancePercent": (result["relative_voltage_tolerance"] * 100, 2),
              "FHTolerance": (result["relative_voltage_tolerance"], 4)}
    values = ["% 自动生成：python scripts/lab5_franck_hertz.py"]
    for name, (value, digits) in macros.items():
        displayed = format(value, "g") if name == "FHTolerance" else f"{value:.{digits}f}"
        values.append(f"\\newcommand{{\\{name}}}{{{displayed}}}")
    (report / "franck_hertz_values.tex").write_text("\n".join(values) + "\n", encoding="utf-8")
    raw = [r"\begin{tabular}{c*{7}{r}}", r"\toprule",
           r"测量次数 & 第1峰 & 第2峰 & 第3峰 & 第4峰 & 第5峰 & 第6峰 & 第7峰 \\", r"\midrule"]
    raw += [str(trial) + " & " + " & ".join(f"{v:.1f}" for v in voltages) + r" \\"
            for trial, voltages in sorted(trials.items())]
    raw += [r"\bottomrule", r"\end{tabular}"]
    (report / "franck_hertz_raw_table.tex").write_text("\n".join(raw) + "\n", encoding="utf-8")
    differences = [r"\begin{tabular}{crrrr}", r"\toprule",
                   r"测量次数 & $d_{r,1}$/V & $d_{r,2}$/V & $d_{r,3}$/V & $E_r$/eV \\", r"\midrule"]
    differences += [str(row["trial"]) + " & " + " & ".join(f"{x:.3f}" for x in row["estimates_V"])
                    + f" & {row['excitation_energy_eV']:.4f}" + r" \\" for row in result["repeats"]]
    differences += [r"\midrule", r"平均值 & & & & \FHMean \\", r"\bottomrule", r"\end{tabular}"]
    (report / "franck_hertz_difference_table.tex").write_text("\n".join(differences) + "\n", encoding="utf-8")
    (report / "figures").mkdir(exist_ok=True)
    # Public version: raw photographs are not copied.


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=RAW)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT)
    parser.add_argument("--report-dir", type=Path, default=REPORT)
    parser.add_argument("--raw-image", type=Path, help="兼容参数；公开版本不读取原始照片")
    parser.add_argument("--reference-energy-ev", type=positive_decimal, default=D("11.64"))
    parser.add_argument("--relative-tolerance", type=D, default=D("0.01"))
    args = parser.parse_args()
    trials = read_raw(args.input)
    result = calculate(trials, args.reference_energy_ev, args.relative_tolerance)
    write_results(args.output_dir, result)
    write_report_parts(args.report_dir, trials, result, args.raw_image)
    print(f"平均激发能：{result['mean_energy_eV']:.8f} eV")
    print(f"A类：{result['u_A_energy_eV']:.8f} eV；B类：{result['u_B_energy_eV']:.8f} eV")
    print(f"合成：{result['u_energy_eV']:.8f} eV；相对误差：{result['relative_error_percent']:.6f}%")


if __name__ == "__main__":
    main()
