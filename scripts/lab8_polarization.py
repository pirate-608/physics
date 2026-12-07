#!/usr/bin/env python3
"""光的偏振应用研究：六组布儒斯特角、四个等效角及七点光电流拟合。

从项目根目录运行：.venv/Scripts/python.exe scripts/lab8_polarization.py
折射率只传播六组重复测量的A类标准不确定度，传播角度用弧度。
输出CSV、Markdown、JSON、中文拟合图及报告所用TeX表格和数值。
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import shutil

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/lab8/lab8_raw_data.csv"
OUT = ROOT / "data/processed/lab8"
REPORT = ROOT / "docs/2026-12-03_光的偏振应用研究"


def read_raw(path: Path) -> dict:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    groups = {}
    for experiment, count in [("background", 1), ("refractive_index", 6),
                              ("polarization_angle", 4), ("photocurrent", 7)]:
        group = sorted((r for r in rows if r["experiment"] == experiment), key=lambda r: int(r["index"]))
        if [int(r["index"]) for r in group] != list(range(1, count+1)):
            raise ValueError(f"{experiment}需有连续编号的{count}条记录")
        groups[experiment] = group
    if len(rows) != 18:
        raise ValueError("本次应有18条记录（含一条本底）")
    return groups


def number(row: dict, key: str) -> float:
    if not row[key].strip():
        raise ValueError(f"{row['experiment']}第{row['index']}条的{key}尚未确认")
    value = float(row[key])
    if not np.isfinite(value):
        raise ValueError(f"{key}必须为有限数")
    return value


def calculate(raw: dict) -> dict:
    refractive = []
    for row in raw["refractive_index"]:
        left, right = number(row, "theta1_deg"), number(row, "theta2_deg")
        # 严格采用指定截图中的 |theta1-theta2|/4，不作跨周替换。
        theta_deg = abs(left-right)/4
        if not 0 < theta_deg < 90:
            raise ValueError("本次布儒斯特角须处于0至90度")
        refractive.append({"trial": int(row["index"]), "theta1_deg": left, "theta2_deg": right,
                           "theta_deg": theta_deg, "refractive_index": float(np.tan(np.deg2rad(theta_deg)))})
    theta = np.deg2rad([r["theta_deg"] for r in refractive])
    mean_theta = float(theta.mean())
    u_theta = float(theta.std(ddof=1)/np.sqrt(len(theta)))
    refractive_summary = {"n_measurements": len(theta), "mean_theta_deg": float(np.rad2deg(mean_theta)),
                          "mean_theta_rad": mean_theta, "uA_theta_rad": u_theta,
                          "uA_theta_deg": float(np.rad2deg(u_theta)),
                          "refractive_index": float(np.tan(mean_theta)),
                          "uA_refractive_index": float(u_theta/np.cos(mean_theta)**2)}
    calibration = []
    for row in raw["polarization_angle"]:
        beta = number(row, "beta_deg")
        kind = row["extremum"]
        if kind not in {"maximum", "minimum"}:
            raise ValueError("极值类型须为maximum或minimum")
        equivalent = beta % 180 if kind == "maximum" else (beta-90) % 180
        if not 0 <= equivalent < 90:
            raise ValueError("等效角应按本次记录归算到0至90度")
        if not np.isclose(equivalent, number(row, "equivalent_beta_deg"), atol=1e-10):
            raise ValueError("计算等效角与原记录不一致")
        calibration.append({"index": int(row["index"]), "extremum": kind,
                            "beta_deg": beta, "equivalent_beta_deg": equivalent})
    offset = float(np.mean([r["equivalent_beta_deg"] for r in calibration]))
    background = number(raw["background"][0], "current_uA")
    current = []
    for row in raw["photocurrent"]:
        beta, measured = number(row, "beta_deg"), number(row, "current_uA")
        phi = beta-offset
        current.append({"index": int(row["index"]), "beta_deg": beta, "current_uA": measured,
                        "phi_deg": phi, "cos2_phi": float(np.cos(np.deg2rad(phi))**2),
                        "net_current_uA": measured-background})
    x = np.array([r["cos2_phi"] for r in current])
    y = np.array([r["net_current_uA"] for r in current])
    slope = float(np.sum((x-x.mean())*(y-y.mean()))/np.sum((x-x.mean())**2))
    intercept = float(y.mean()-slope*x.mean())
    predicted = slope*x+intercept
    residuals = y-predicted
    for row, prediction, residual in zip(current, predicted, residuals):
        row.update(fitted_current_uA=float(prediction), residual_uA=float(residual))
    fit = {"n_measurements": len(x), "slope_uA": slope, "intercept_uA": intercept,
           "r_squared": float(1-np.sum(residuals**2)/np.sum((y-y.mean())**2))}
    return {"background_current_uA": background, "refractive_rows": refractive,
            "refractive_summary": refractive_summary, "calibration_rows": calibration,
            "mean_offset_deg": offset, "photocurrent_rows": current, "photocurrent_fit": fit}


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_results(out: Path, result: dict) -> None:
    out.mkdir(parents=True, exist_ok=True)
    write_csv(out/"refractive_index_results.csv", result["refractive_rows"])
    write_csv(out/"refractive_index_summary.csv", [result["refractive_summary"]])
    write_csv(out/"polarization_angle_results.csv", result["calibration_rows"])
    write_csv(out/"photocurrent_results.csv", result["photocurrent_rows"])
    write_csv(out/"photocurrent_fit.csv", [result["photocurrent_fit"]])
    (out/"lab8_results.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    r, f = result["refractive_summary"], result["photocurrent_fit"]
    lines = ["# 光的偏振应用研究：处理结果", "", "## 1．黑色平板折射率", "",
             "| 次数 | θ₁ / ° | θ₂ / ° | θ / ° | n |", "|---:|---:|---:|---:|---:|"]
    for row in result["refractive_rows"]:
        lines.append(f"| {row['trial']} | {row['theta1_deg']:.1f} | {row['theta2_deg']:.1f} | {row['theta_deg']:.3f} | {row['refractive_index']:.6f} |")
    lines += ["", "`θ=|θ₁−θ₂|/4`，`n=tan(平均θ)`。θ₁、θ₂为两侧角坐标，θ为布儒斯特角，n为折射率。",
              f"平均θ={r['mean_theta_deg']:.6f}°={r['mean_theta_rad']:.9f} rad；n={r['refractive_index']:.8f}。",
              "", "`u_A(θ)=√[Σ(θᵢ−平均θ)²/(N(N−1))]`，`u_A(n)=u_A(θ)/cos²(平均θ)`。",
              "θᵢ为第i组角度（rad），N=6；u_A为均值的A类标准不确定度。",
              f"u_A(θ)={r['uA_theta_rad']:.9f} rad（{r['uA_theta_deg']:.6f}°），u_A(n)={r['uA_refractive_index']:.8f}。",
              f"结果：**n={r['refractive_index']:.4f}±{r['uA_refractive_index']:.4f}（A类标准不确定度）**。", "",
              "## 2．偏振片偏振化方向角", "", "| 顺序 | 极值 | β / ° | 等效角 Δβ / ° |", "|---:|:---:|---:|---:|"]
    for row in result["calibration_rows"]:
        lines.append(f"| {row['index']} | {'极大' if row['extremum']=='maximum' else '极小'} | {row['beta_deg']:.1f} | {row['equivalent_beta_deg']:.1f} |")
    lines += ["", f"平均等效角 **Δβ={result['mean_offset_deg']:.3f}°**。", "",
              "## 3．光电流与光强的关系", "",
              f"本底i₀={result['background_current_uA']:.3f} μA；φ=β−平均Δβ，j=i−i₀。",
              "β为指针角，φ为入射光矢量与透振轴的夹角（°），i为实测电流，j为去本底电流（μA）。", "",
              "| 顺序 | β / ° | i / μA | φ / ° | cos²φ | j / μA | 拟合值 / μA | 残差 / μA |",
              "|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for row in result["photocurrent_rows"]:
        lines.append(f"| {row['index']} | {row['beta_deg']:g} | {row['current_uA']:.1f} | {row['phi_deg']:.3f} | {row['cos2_phi']:.6f} | {row['net_current_uA']:.3f} | {row['fitted_current_uA']:.3f} | {row['residual_uA']:+.3f} |")
    lines += ["", "普通最小二乘拟合`j=a cos²φ+b`；a为斜率、b为截距，单位均为μA。",
              f"a={f['slope_uA']:.8f} μA，b={f['intercept_uA']:.8f} μA，**R²={f['r_squared']:.6f}**。",
              "光电流随相对光强增加，测量范围内近似呈线性关系。", "",
              "![光电流与相对光强拟合](photocurrent_fit_zh.png)", ""]
    (out/"lab8_results.md").write_text("\n".join(lines), encoding="utf-8")


def plot_fit(out: Path, result: dict) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.sans-serif": ["Microsoft YaHei", "SimHei", "DejaVu Sans"],
                         "axes.unicode_minus": False, "font.size": 11})
    rows, f = result["photocurrent_rows"], result["photocurrent_fit"]
    x = np.array([r["cos2_phi"] for r in rows])
    y = np.array([r["net_current_uA"] for r in rows])
    xx = np.linspace(x.min()-0.02, 1.015, 200)
    fig, ax = plt.subplots(figsize=(7.4, 4.7), layout="constrained")
    ax.scatter(x, y, s=40, color="#245b80", zorder=3, label="去本底测量值")
    ax.plot(xx, f["slope_uA"]*xx+f["intercept_uA"], color="#b45236", lw=1.8, label="最小二乘直线")
    text = (rf"$j={f['slope_uA']:.3f}\cos^2\varphi+{f['intercept_uA']:.3f}$"+"\n"+
            rf"$R^2={f['r_squared']:.6f}$"+"\n"+"j、斜率及截距均以μA计")
    ax.text(0.04, 0.96, text, transform=ax.transAxes, va="top", fontsize=10.5,
            bbox={"facecolor": "white", "edgecolor": "#d2d8dc", "boxstyle": "round,pad=0.45"})
    ax.set(xlabel=r"相对光强 $\cos^2\varphi$（无量纲）", ylabel="去本底光电流 j / μA", title="光电流与相对光强的关系")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(alpha=0.22)
    ax.legend(loc="lower right", frameon=False)
    fig.savefig(out/"photocurrent_fit_zh.png", dpi=240)
    fig.savefig(out/"photocurrent_fit_zh.pdf")
    plt.close(fig)


def tex_table(path: Path, alignment: str, headers: list[str], rows: list[list[str]]) -> None:
    lines = [r"\begin{tabular}{"+alignment+"}", r"\toprule", " & ".join(headers)+r" \\", r"\midrule"]
    lines += [" & ".join(row)+r" \\" for row in rows]
    lines += [r"\bottomrule", r"\end{tabular}"]
    path.write_text("\n".join(lines)+"\n", encoding="utf-8")


def write_report_parts(report: Path, out: Path, result: dict) -> None:
    report.mkdir(parents=True, exist_ok=True)
    (report/"figures").mkdir(exist_ok=True)
    r, f = result["refractive_summary"], result["photocurrent_fit"]
    values = {"PolTheta": f"{r['mean_theta_deg']:.4f}", "PolThetaRad": f"{r['mean_theta_rad']:.8f}",
              "PolIndex": f"{r['refractive_index']:.6f}", "PolIndexRounded": f"{r['refractive_index']:.4f}",
              "PolUThetaRad": f"{r['uA_theta_rad']:.8f}", "PolUThetaDeg": f"{r['uA_theta_deg']:.5f}",
              "PolUIndex": f"{r['uA_refractive_index']:.6f}", "PolUIndexRounded": f"{r['uA_refractive_index']:.4f}",
              "PolOffset": f"{result['mean_offset_deg']:.3f}", "PolBackground": f"{result['background_current_uA']:.3f}",
              "PolSlope": f"{f['slope_uA']:.4f}", "PolIntercept": f"{f['intercept_uA']:.4f}",
              "PolRSquared": f"{f['r_squared']:.6f}", "PolCurrentCount": str(f['n_measurements'])}
    (report/"polarization_values.tex").write_text("% 自动生成：scripts/lab8_polarization.py\n"+
        "".join(f"\\newcommand{{\\{name}}}{{{value}}}\n" for name,value in values.items()), encoding="utf-8")
    tex_table(report/"polarization_refractive_table.tex", "rrrrr",
              ["次数", r"$\theta_1$/°", r"$\theta_2$/°", r"$\theta$/°", "$n$"],
              [[str(row["trial"]), f"{row['theta1_deg']:.1f}", f"{row['theta2_deg']:.1f}",
                f"{row['theta_deg']:.3f}", f"{row['refractive_index']:.5f}"] for row in result["refractive_rows"]])
    tex_table(report/"polarization_angle_table.tex", "lrrrr",
              ["光电流", "极大", "极小", "极大", "极小"],
              [[r"角坐标$\beta$/°"]+[f"{row['beta_deg']:.1f}" for row in result["calibration_rows"]],
               [r"等效角$\Delta\beta$/°"]+[f"{row['equivalent_beta_deg']:.1f}" for row in result["calibration_rows"]]])
    tex_table(report/"polarization_current_table.tex", "rrrrrr",
              ["序号", r"$\beta$/°", "$i$/μA", r"$\phi$/°", r"$\cos^2\phi$", "$j$/μA"],
              [[str(row["index"]), f"{row['beta_deg']:g}", f"{row['current_uA']:.1f}", f"{row['phi_deg']:.3f}",
                f"{row['cos2_phi']:.6f}", f"{row['net_current_uA']:.3f}"] for row in result["photocurrent_rows"]])
    shutil.copy2(out/"photocurrent_fit_zh.pdf", report/"figures/photocurrent_fit_zh.pdf")
    # 仅同步预习正文，原有预习报告源文件及用户修改保持原样。
    prelab = (report/"prelab_report.tex").read_text(encoding="utf-8")
    content = prelab.split(r"\section*{1. 实验综述}", 1)[1].split(r"\end{document}", 1)[0]
    content = r"\subsection*{实验综述}"+content
    content = content.replace(r"\section*{2. 实验重点}", r"\subsection*{实验重点}")
    content = content.replace(r"\section*{3. 实验难点}", r"\subsection*{实验难点}")
    (report/"prelab_content.tex").write_text(content.strip()+"\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input", type=Path, default=RAW)
    parser.add_argument("--output-dir", type=Path, default=OUT)
    parser.add_argument("--report-dir", type=Path, default=REPORT)
    args = parser.parse_args()
    result = calculate(read_raw(args.input))
    write_results(args.output_dir, result)
    plot_fit(args.output_dir, result)
    write_report_parts(args.report_dir, args.output_dir, result)
    print(json.dumps({"refractive_index": result["refractive_summary"], "offset_deg": result["mean_offset_deg"],
                      "fit": result["photocurrent_fit"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
