#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""示波器实验（第一周）：补全三张数据表，计算频率均值及其A类不确定度。

运行：python scripts/lab4_oscilloscope.py
输入：data/raw/lab4/lab4_raw_data1.csv（不修改）。
输出：data/processed/lab4 下的 Markdown、三份 CSV、完整精度 JSON；
      报告目录下的数值、表格和预习正文。

频率比保留原记录的 fy:fx 顺序。二极管与RC各一组，不计算A类不确定度。
未提供仪器允差，不假设B类不确定度、合成不确定度或理论参考值。
脚本不覆盖 experiment_report.tex 和用户编辑的 prelab_report.tex。
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
import shutil
import statistics
from fractions import Fraction

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = ROOT / "data/raw/lab4/lab4_raw_data1.csv"
DEFAULT_OUTPUT = ROOT / "data/processed/lab4"
DEFAULT_REPORT = ROOT / "docs/2026-10-29_示波器的使用+声速测定"


def number(row: dict, key: str) -> float:
    try:
        value = float(row[key])
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(f"{row.get('experiment')}第{row.get('trial')}组：{key}无有效读数") from error
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{key}应为正的有限数")
    return value


def read_data(path: Path) -> dict[str, list[dict]]:
    groups: dict[str, list[dict]] = {"a": [], "b": [], "c": []}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            kind = row.get("experiment")
            if kind not in groups:
                raise ValueError(f"未知实验部分：{kind}")
            trial = number(row, "trial")
            if not trial.is_integer():
                raise ValueError("组次必须为正整数")
            row["trial"] = int(trial)
            groups[kind].append(row)
    for kind, count in (("a", 6), ("b", 1), ("c", 1)):
        groups[kind].sort(key=lambda row: row["trial"])
        if [r["trial"] for r in groups[kind]] != list(range(1, count + 1)):
            raise ValueError(f"{kind}部分应有连续且不重复的{count}组记录")
    return groups


def calculate(groups: dict[str, list[dict]]) -> dict:
    frequency_rows = []
    for row in groups["a"]:
        ny, nx = number(row, "n_y"), number(row, "n_x")
        if not ny.is_integer() or not nx.is_integer():
            raise ValueError("交点数必须为正整数")
        ny, nx = int(ny), int(nx)
        if Fraction(row["fy_fx_ratio"].replace(":", "/")) != Fraction(nx, ny):
            raise ValueError(f"第{row['trial']}组频率比与交点数不一致，请核对fy:fx顺序")
        fx = number(row, "fx_Hz")
        frequency_rows.append({
            "record_type": "measurement", "trial": row["trial"],
            "fy_fx_ratio": row["fy_fx_ratio"], "n_y": ny, "n_x": nx,
            "fx_Hz": fx, "fy_Hz": fx * nx / ny,
        })
    fy = [r["fy_Hz"] for r in frequency_rows]
    mean = statistics.mean(fy)
    ua = statistics.stdev(fy) / math.sqrt(len(fy))
    frequency_rows.append({"record_type": "mean", "fy_Hz": mean, "u_A_Hz": ua})

    diode = groups["b"][0]
    u1, u2 = number(diode, "u1_pp_V"), number(diode, "u2_peak_V")
    if u1 / 2 <= u2:
        raise ValueError("输出峰值不应大于输入峰值，请核对电压的峰值与峰峰值定义")
    diode_rows = [{"trial": diode["trial"], "u1_pp_V": u1,
                   "u2_peak_V": u2, "diode_voltage_V": u1 / 2 - u2}]

    rc = groups["c"][0]
    dt, period = number(rc, "delta_t_us"), number(rc, "T_us")
    if dt >= period:
        raise ValueError("本实验时间差应小于一个周期，请核对同相位点")
    phase_rows = [{"trial": rc["trial"], "delta_t_us": dt,
                   "T_us": period, "phase_difference_deg": 360 * dt / period}]
    return {
        "summary": {
            "frequency_count": len(fy), "frequency_mean_Hz": mean,
            "frequency_u_A_Hz": ua, "frequency_min_Hz": min(fy),
            "frequency_max_Hz": max(fy),
            "diode_voltage_V": diode_rows[0]["diode_voltage_V"],
            "phase_difference_deg": phase_rows[0]["phase_difference_deg"],
        },
        "tables": [
            {"filename": "lissajous_results.csv", "name": "Lissajous",
             "fields": ["record_type", "trial", "fy_fx_ratio", "n_y", "n_x", "fx_Hz", "fy_Hz", "u_A_Hz"],
             "rows": frequency_rows},
            {"filename": "diode_results.csv", "name": "Diode",
             "fields": ["trial", "u1_pp_V", "u2_peak_V", "diode_voltage_V"], "rows": diode_rows},
            {"filename": "rc_phase_results.csv", "name": "RC",
             "fields": ["trial", "delta_t_us", "T_us", "phase_difference_deg"], "rows": phase_rows},
        ],
    }


def csv_value(value, field: str) -> str:
    if value is None:
        return ""
    if isinstance(value, (int, float)):
        if field in {"fx_Hz", "u1_pp_V", "u2_peak_V"}:
            return f"{value:.3f}"
        if field in {"delta_t_us", "T_us"}:
            return f"{value:.1f}"
        return f"{value:.12g}"
    return str(value)


def write_csvs(result: dict, output: Path) -> None:
    for table in result["tables"]:
        fields = table["fields"]
        with (output / table["filename"]).open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            for row in table["rows"]:
                writer.writerow({key: csv_value(row.get(key), key) for key in fields})


def write_markdown(result: dict, output: Path) -> None:
    freq, diode, phase = (table["rows"] for table in result["tables"])
    b, c, s = diode[0], phase[0], result["summary"]
    lines = [
        "# 示波器调整和使用：数据处理与误差分析", "",
        "a采用X-Y模式，b、c采用光标法。", "",
        "## a．李萨如图形测未知频率", "",
        r"计算：$f_{yi}=(n_{xi}/n_{yi})f_{xi}$，$\bar f_y=\frac16\sum_{i=1}^6 f_{yi}$。", "",
        r"$f_{xi}$为第$i$组已知频率，$f_{yi}$为对应待测频率，$\bar f_y$为六组平均值；$n_{yi}$、$n_{xi}$分别为竖直、水平辅助线的最大交点数。", "",
        r"| 组次 | $f_y:f_x$ | $n_y$ | $n_x$ | $f_x$ / Hz | $f_y$ / Hz |",
        "|---:|:---:|---:|---:|---:|---:|",
    ]
    for row in freq[:-1]:
        lines.append(f"| {row['trial']} | {row['fy_fx_ratio']} | {row['n_y']} | {row['n_x']} | {row['fx_Hz']:.3f} | {row['fy_Hz']:.6f} |")
    lines += [
        f"| 平均 | | | | | **{s['frequency_mean_Hz']:.6f}** |", "",
        "## b．二极管正向导通电压", "",
        r"计算：$U_{\mathrm{导通}}=\frac12 U_{1p-p}-U_{2p}$。", "",
        r"$U_{\mathrm{导通}}$为正向导通电压；$U_{1p-p}$为CH1输入峰峰值，$U_{2p}$为CH2输出相对零电平的正峰值。", "",
        r"| 组次 | $U_{1p-p}$ / V | $U_{2p}$ / V | $U_{\mathrm{导通}}$ / V |",
        "|---:|---:|---:|---:|",
        f"| {b['trial']} | {b['u1_pp_V']:.3f} | {b['u2_peak_V']:.3f} | **{b['diode_voltage_V']:.4f}** |", "",
        "## c．R-C电路输入、输出相位差", "",
        r"计算：$\Delta\varphi=360^\circ\,\Delta t/T$。", "",
        r"$\Delta\varphi$为相位差；$\Delta t$为两波形对应同相位点的时间差；$T$为周期。", "",
        r"| 组次 | $\Delta t$ / μs | $T$ / μs | $\Delta\varphi$ / ° |",
        "|---:|---:|---:|---:|",
        f"| {c['trial']} | {c['delta_t_us']:.1f} | {c['T_us']:.1f} | **{c['phase_difference_deg']:.2f}** |", "",
        "## 误差分析", "",
        r"频率平均值的A类标准不确定度：", "",
        r"$$u_A(\bar f_y)=\sqrt{\frac{\sum_{i=1}^6(f_{yi}-\bar f_y)^2}{6(6-1)}}$$", "",
        r"$u_A(\bar f_y)$为六组频率平均值的A类标准不确定度。", "",
        f"计算得 $u_A(\\bar f_y)={s['frequency_u_A_Hz']:.8f}$ Hz。按不确定度位数整理为 $({s['frequency_mean_Hz']:.5f}\\pm{s['frequency_u_A_Hz']:.5f})$ Hz（仅A类标准不确定度）。", "",
        "六组结果离散很小。图形稳定程度的判断和参照频率漂移会影响结果，以上A类评定不包含参照频率的标定误差。", "",
        "二极管测量受电压标定、零电平与波峰光标定位影响；导通电压还随电流和温度变化。应适当放大波形并保持测量条件稳定。", "",
        "RC相位差受时间光标定位与波形噪声影响。宜选择同向过零点并适当展开波形；同一时基的共同比例误差可在时间比值中抵消。", "",
        "二极管与RC各测1组，不评定A类不确定度。仪器允差未记录，不给出数值B类及合成不确定度。", "",
        "## CSV字段", "",
        "- [lissajous_results.csv](lissajous_results.csv)：六组频率及平均结果。`record_type`区分`measurement`与`mean`，`u_A_Hz`仅在均值行给出。",
        "- [diode_results.csv](diode_results.csv)：输入峰峰值、输出正峰值及导通电压，单位V。",
        "- [rc_phase_results.csv](rc_phase_results.csv)：时间差与周期单位μs，相位差单位°。", "",
        "CSV保留计算精度；表格仅在显示时舍入。", "",
    ]
    (output / "oscilloscope_results.md").write_text("\n".join(lines), encoding="utf-8")


def write_report_parts(result: dict, report: Path, source: Path) -> None:
    report.mkdir(parents=True, exist_ok=True)
    s = result["summary"]
    values = {
        "MeanFrequency": f"{s['frequency_mean_Hz']:.6f}",
        "MeanFrequencyApprox": f"{s['frequency_mean_Hz']:.3f}",
        "MeanFrequencyRounded": f"{s['frequency_mean_Hz']:.5f}",
        "FrequencyA": f"{s['frequency_u_A_Hz']:.8f}",
        "FrequencyARounded": f"{s['frequency_u_A_Hz']:.5f}",
        "FrequencyMin": f"{s['frequency_min_Hz']:.3f}",
        "FrequencyMax": f"{s['frequency_max_Hz']:.3f}",
        "DiodeVoltage": f"{s['diode_voltage_V']:.4f}",
        "DiodeVoltageApprox": f"{s['diode_voltage_V']:.3f}",
        "PhaseDifference": f"{s['phase_difference_deg']:.2f}",
    }
    (report / "oscilloscope_values.tex").write_text(
        "% 自动生成：scripts/lab4_oscilloscope.py\n" +
        "".join(f"\\newcommand{{\\{name}}}{{{value}}}\n" for name, value in values.items()), encoding="utf-8")

    freq, diode, phase = (table["rows"] for table in result["tables"])
    a_lines = [r"\begin{tabular}{rcrrrr}", r"\toprule",
               r"组次 & $f_y:f_x$ & $n_y$ & $n_x$ & $f_x$/Hz & $f_y$/Hz \\", r"\midrule"]
    for row in freq[:-1]:
        a_lines.append(f"{row['trial']} & {row['fy_fx_ratio']} & {row['n_y']} & {row['n_x']} & {row['fx_Hz']:.3f} & {row['fy_Hz']:.6f} " + r"\\")
    a_lines += [r"\midrule", r"\multicolumn{5}{r}{平均值 $\bar f_y$/Hz} & \MeanFrequency \\",
                r"\bottomrule", r"\end{tabular}"]
    (report / "lissajous_table.tex").write_text("\n".join(a_lines) + "\n", encoding="utf-8")

    b = diode[0]
    b_lines = [r"\begin{tabular}{rrrr}", r"\toprule",
               r"组次 & $U_{1p-p}$/V & $U_{2p}$/V & $U_{\text{导通}}$/V \\", r"\midrule",
               f"{b['trial']} & {b['u1_pp_V']:.3f} & {b['u2_peak_V']:.3f} & {b['diode_voltage_V']:.4f} " + r"\\",
               r"\bottomrule", r"\end{tabular}"]
    (report / "diode_table.tex").write_text("\n".join(b_lines) + "\n", encoding="utf-8")

    c = phase[0]
    c_lines = [r"\begin{tabular}{rrrr}", r"\toprule",
               r"组次 & $\Delta t$/\textmu s & $T$/\textmu s & $\Delta\varphi$/$^\circ$ \\", r"\midrule",
               f"{c['trial']} & {c['delta_t_us']:.1f} & {c['T_us']:.1f} & {c['phase_difference_deg']:.2f} " + r"\\",
               r"\bottomrule", r"\end{tabular}"]
    (report / "rc_phase_table.tex").write_text("\n".join(c_lines) + "\n", encoding="utf-8")

    prelab_path = report / "prelab_report.tex"
    if prelab_path.exists():
        prelab = prelab_path.read_text(encoding="utf-8")
        content = prelab.split(r"\section*{1. 实验综述}", 1)[1].split(r"\end{document}", 1)[0]
        content = r"\subsection*{实验综述}" + content
        content = content.replace(r"\section*{2. 实验重点}", r"\subsection*{实验重点}")
        content = content.replace(r"\section*{3. 实验难点}", r"\subsection*{实验难点}")
        (report / "prelab_content.tex").write_text(content.strip() + "\n", encoding="utf-8")

    # Public version: raw photographs are not copied.


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--report-dir", type=Path, default=DEFAULT_REPORT)
    args = parser.parse_args()
    result = calculate(read_data(args.input))
    args.output.mkdir(parents=True, exist_ok=True)
    write_csvs(result, args.output)
    write_markdown(result, args.output)
    write_report_parts(result, args.report_dir, args.input)
    result["source"] = str(args.input.resolve())
    (args.output / "oscilloscope_results.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    for label, value in result["summary"].items():
        print(f"{label}: {value:.12g}")


if __name__ == "__main__":
    main()
