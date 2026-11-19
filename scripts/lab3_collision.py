#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""碰撞实验：补全三张数据表，并对空气阻力数据作最小二乘拟合。

在仓库根目录运行：
    .venv/Scripts/python scripts/lab3_collision.py
    .venv/Scripts/python scripts/lab3_collision.py --exclude-air 5
    .venv/Scripts/python scripts/lab3_collision.py --exclude-air  # 对照：全部六组

输入：data/raw/lab3/lab3_raw_data.csv（不修改）。
输出：data/processed/lab3 下的 Markdown、三份 CSV 和中文拟合图；
      实验报告目录下的数值、表格、预习正文和图片。

速度、加速度由 cm/s、cm/s² 换算到 SI；CSV 全部采用 SI 单位。
空气阻力 f=ma 保留方向，a 采用原始记录，每组速度取两门读数均值。
按实验者指定，第5组按粗大误差处理，默认不参与拟合；原始记录和数据表仍保留该组。
以每组均速为横坐标，仅对参与拟合的数据求均值、斜率和R²。
完全非弹性碰撞按已粘连条件共速处理；e=0 并非两次独立测速的验证。
"""
from __future__ import annotations

import argparse
import csv
import math
import os
from pathlib import Path
import shutil

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = ROOT / "data/raw/lab3/lab3_raw_data.csv"
DEFAULT_OUTPUT = ROOT / "data/processed/lab3"
DEFAULT_REPORT = ROOT / "docs/2026-10-22_碰撞实验"
DEFAULT_EXCLUDED_AIR_TRIALS = (5,)


def number(row: dict, key: str) -> float:
    """必需数值不允许留空、NaN 或无穷。"""
    try:
        value = float(row[key])
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(f"{row.get('experiment')} 第{row.get('trial')}组：缺少有效的 {key}") from error
    if not math.isfinite(value):
        raise ValueError(f"{key} 必须为有限数。")
    return value


def read_data(path: Path) -> dict[str, list[dict]]:
    groups: dict[str, list[dict]] = {"air": [], "a": [], "b": []}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            kind = row.get("experiment")
            if kind not in groups:
                raise ValueError(f"未知实验类型：{kind}")
            trial = number(row, "trial")
            if trial < 1 or not trial.is_integer():
                raise ValueError("组号必须为正整数。")
            row["trial"] = int(trial)
            groups[kind].append(row)
    for kind, rows in groups.items():
        rows.sort(key=lambda row: row["trial"])
        if [r["trial"] for r in rows] != list(range(1, 7)):
            raise ValueError(f"{kind} 应有组号1至6，且不重复。")
    return groups


def process_air(rows: list[dict]) -> list[dict]:
    results = []
    for row in rows:
        mass = number(row, "m1_g") / 1000
        if mass <= 0:
            raise ValueError("滑块质量应为正。")
        u1 = number(row, "u1_cm_s") / 100
        u2 = number(row, "u2_cm_s") / 100
        acceleration = number(row, "a_cm_s2") / 100
        results.append({
            "trial": row["trial"], "m1_kg": mass,
            "u1_m_s": u1, "u2_m_s": u2, "v_mean_m_s": (u1 + u2) / 2,
            "a_m_s2": acceleration, "f_N": mass * acceleration,
        })
    return results


def process_collision(rows: list[dict], kind: str) -> list[dict]:
    if kind not in ("a", "b"):
        raise ValueError("碰撞类型必须为a或b。")
    results = []
    for row in rows:
        m1, m2 = (number(row, key) / 1000 for key in ("m1_g", "m2_g"))
        if min(m1, m2) <= 0:
            raise ValueError("滑块质量应为正。")
        v10, v20 = (number(row, key) / 100 for key in ("v10_cm_s", "v20_cm_s"))
        if kind == "b":
            recorded = [number(row, key) / 100 for key in ("v11_cm_s", "v21_cm_s") if row.get(key)]
            if not recorded:
                raise ValueError("完全非弹性碰撞缺少共同速度。")
            if len(recorded) == 2 and not math.isclose(*recorded, abs_tol=1e-12):
                raise ValueError("完全非弹性碰撞的两项碰后速度不一致，不能按共速处理。")
            v11 = v21 = recorded[0]
        else:
            v11, v21 = (number(row, key) / 100 for key in ("v11_cm_s", "v21_cm_s"))
        p1, p2 = m1 * v10 + m2 * v20, m1 * v11 + m2 * v21
        e1 = (m1 * v10**2 + m2 * v20**2) / 2
        e2 = (m1 * v11**2 + m2 * v21**2) / 2
        if e1 == 0 or v10 == v20:
            raise ValueError("初始动能或接近速度为0，无法按本实验公式计算。")
        results.append({
            "trial": row["trial"], "m1_kg": m1, "m2_kg": m2,
            "v10_m_s": v10, "v20_m_s": v20, "v11_m_s": v11, "v21_m_s": v21,
            "P1_kg_m_s": p1, "P2_kg_m_s": p2, "E1_J": e1, "E2_J": e2,
            "delta_P_kg_m_s": p2 - p1, "delta_E_J": e2 - e1,
            "delta_P_over_P1_percent": 100 * (p2 - p1) / p1 if p1 != 0 else None,
            "delta_E_over_E1_percent": 100 * (e2 - e1) / e1,
            "e": (v21 - v11) / (v10 - v20),
        })
    return results


def least_squares(x, y) -> dict:
    """带截距的普通最小二乘：最小化 sum((y-K*x-b)**2)。"""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    if x.ndim != 1 or y.shape != x.shape or len(x) < 3:
        raise ValueError("拟合需至少3组配对的一维数据。")
    if not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError("拟合输入必须为有限数。")
    x_mean, y_mean = float(x.mean()), float(y.mean())
    centered_x = x - x_mean
    denominator = float(centered_x @ centered_x)
    if denominator == 0:
        raise ValueError("自变量没有变化，无法拟合。")
    slope = float(centered_x @ (y - y_mean) / denominator)
    intercept = y_mean - slope * x_mean
    prediction = slope * x + intercept
    residual = y - prediction
    total = float((y - y_mean) @ (y - y_mean))
    return {"slope": slope, "intercept": intercept, "x_mean": x_mean, "y_mean": y_mean,
            "r_squared": 1 - float(residual @ residual) / total if total > 0 else None,
            "prediction": prediction, "residual": residual}


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow({key: "" if value is None else format(value, ".12g")
                             for key, value in row.items()})


def fit_air(air: list[dict], exclude_trials=DEFAULT_EXCLUDED_AIR_TRIALS) -> dict:
    """按指定组号排除；不执行自动粗大误差检验，也不删除测量记录。"""
    excluded = set(exclude_trials)
    if unknown := excluded - {row["trial"] for row in air}:
        raise ValueError(f"空气阻力实验不存在组号：{sorted(unknown)}")
    selected = [row for row in air if row["trial"] not in excluded]
    fit = least_squares([r["v_mean_m_s"] for r in selected], [r["f_N"] for r in selected])
    fit.update(included_trials=[r["trial"] for r in selected], excluded_trials=sorted(excluded),
               n=len(selected), a_mean=float(np.mean([r["a_m_s2"] for r in selected])))
    for row in air:
        row["fit_used"] = int(row["trial"] not in excluded)
        row["f_fit_N"] = fit["slope"] * row["v_mean_m_s"] + fit["intercept"] if row["fit_used"] else None
        row["residual_f_N"] = row["f_N"] - row["f_fit_N"] if row["fit_used"] else None
    return fit


def b3_alternative_momentum(inelastic: list[dict]) -> tuple[float, float]:
    """仅作附注：假设b第3组共速为1.33 cm/s，不修改正式数据。"""
    recorded = next(row for row in inelastic if row["trial"] == 3)
    p2 = (recorded["m1_kg"] + recorded["m2_kg"]) * 0.0133
    delta_p = p2 - recorded["P1_kg_m_s"]
    return delta_p, 100 * delta_p / recorded["P1_kg_m_s"]


def collision_cells(row: dict) -> list[str]:
    """报告显示：速度cm/s，动量10^-3 kg·m/s，动能mJ，百分比保留符号。"""
    return ([str(row["trial"])]
            + [f"{row[k] * 100:.2f}" for k in ("v10_m_s", "v20_m_s", "v11_m_s", "v21_m_s")]
            + [f"{row[k] * 1000:.3f}" for k in ("P1_kg_m_s", "P2_kg_m_s", "E1_J", "E2_J",
                                                "delta_P_kg_m_s", "delta_E_J")]
            + ["—" if row[k] is None else f"{row[k]:.2f}"
               for k in ("delta_P_over_P1_percent", "delta_E_over_E1_percent")]
            + [f"{row['e']:.4f}"])


def air_cells(row: dict) -> list[str]:
    return [str(row["trial"]), f"{row['u1_m_s'] * 100:.2f}", f"{row['u2_m_s'] * 100:.2f}",
            f"{row['v_mean_m_s'] * 100:.3f}", f"{row['a_m_s2'] * 100:.2f}", f"{row['f_N'] * 1000:.3f}"]


def md_table(headers: list[str], rows: list[list[str]]) -> str:
    return "\n".join(["| " + " | ".join(headers) + " |", "|" + "---:|" * len(headers)]
                     + ["| " + " | ".join(row) + " |" for row in rows])


def write_markdown(path: Path, air: list[dict], elastic: list[dict], inelastic: list[dict], fit: dict) -> None:
    headers = ["组号", "v₁₀", "v₂₀", "v₁₁", "v₂₁", "P₁", "P₂", "E₁", "E₂", "ΔP", "ΔE",
               "ΔP/P₁ (%)", "ΔE/E₁ (%)", "e"]
    text = """# 碰撞实验处理结果

来源：`data/raw/lab3/lab3_raw_data.csv`；脚本：`scripts/lab3_collision.py`。

- m₁ = 0.2573 kg，m₂ = 0.2578 kg；从实验者看，向右为正。
- 速度及动量保留方向；ΔP = P₂ − P₁，ΔE = E₂ − E₁，相对差值也保留符号。
- P₁、E₁为碰前总动量、总动能；P₂、E₂为碰后值；e为恢复系数。
- 以下表格仅显示时舍入，CSV采用SI单位并保留更多位数，计算不使用舍入值。

## 1. 空气阻力

u₁、u₂为两门速度；每组 v = (u₁ + u₂)/2；a采用原始记录；f = m₁a为有符号阻力。
速度单位cm/s，a单位cm/s²，f单位mN。

"""
    text += md_table(["组号", "u₁", "u₂", "v", "a", "f"], [air_cells(r) for r in air])
    excluded = "、".join(str(i) for i in fit["excluded_trials"])
    selection = f"第{excluded}组按粗大误差处理，不参与拟合；" if excluded else ""
    text += (f"\n\n{selection}其余参与拟合的{fit['n']}组均值：v̄ = {fit['x_mean']:.5f} m/s，ā = {fit['a_mean']:.5f} m/s²，"
             f"f̄ = {fit['y_mean']:.8f} N。\n\n"
             f"对上述{fit['n']}组作带截距的最小二乘拟合（v采用m/s，f采用N）：\n\n"
             f"**f = ({fit['slope']:.10f} kg/s) v {fit['intercept']:+.10f} N，R² = {fit['r_squared']:.6f}。**\n\n"
             "拟合表明，阻力大小随速度增大，所用数据近似呈线性关系。\n\n"
             "![空气阻力与速度的线性拟合](air_resistance_fit_zh.png)\n\n")
    for name, rows in [("2. a：完全弹性对碰", elastic), ("3. b：完全非弹性对碰", inelastic)]:
        text += f"## {name}\n\n速度单位cm/s；P、ΔP单位10⁻³ kg·m/s；E、ΔE单位mJ。\n\n"
        text += md_table(headers, [collision_cells(r) for r in rows]) + "\n\n"
        if rows is inelastic:
            text += "碰后按粘连条件，将每行唯一记录的速度用于两个滑块，故e = 0；并非两次独立测速结果。\n\n"
            delta_p, relative = b3_alternative_momentum(inelastic)
            text += ("注：b第3组的共速可能为1.33 cm/s；若按此值计算，"
                     f"ΔP = {delta_p:.8f} kg·m/s，ΔP/P₁ = {relative:.2f}%；"
                     "原表仍保留3.33 cm/s及对应结果。\n\n")
    mean_e = np.mean([r["e"] for r in elastic])
    loss_a = [-r["delta_E_over_E1_percent"] for r in elastic]
    loss_b = [-r["delta_E_over_E1_percent"] for r in inelastic]
    largest = max(inelastic, key=lambda row: abs(row["delta_P_over_P1_percent"]))
    text += (f"a组平均恢复系数ē = {mean_e:.4f}，动能减少{min(loss_a):.2f}%～{max(loss_a):.2f}%；"
             f"b组动能减少{min(loss_b):.2f}%～{max(loss_b):.2f}%。\n\n"
             "对碰时两滑块初始动量相抵，总动量较小会放大ΔP/P₁；"
             f"b第{largest['trial']}组的动量相对差值为{largest['delta_P_over_P1_percent']:+.2f}%，"
             "如实保留，现有结果尚不能高精度验证动量守恒。\n\n"
             "CSV：[空气阻力](air_results.csv)、[弹性对碰](collision_a_results.csv)、"
             "[完全非弹性对碰](collision_b_results.csv)。"
             "字段名后缀表示单位；`*_percent`为百分数；b表两项碰后速度为上述共速处理值。"
             "空气阻力表中`fit_used`为1表示参与拟合、0表示排除；被排除行的拟合值和残差留空。\n")
    path.write_text(text, encoding="utf-8")


def plot_air(path: Path, air: list[dict], fit: dict) -> None:
    os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".tmp/matplotlib"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager

    # 字体优先使用本机中文字体，防止中文图出现方框。
    for font in (Path("C:/Windows/Fonts/msyh.ttc"), Path("C:/Windows/Fonts/simhei.ttf")):
        if font.exists():
            font_manager.fontManager.addfont(str(font))
            plt.rcParams["font.family"] = font_manager.FontProperties(fname=str(font)).get_name()
            break
    plt.rcParams.update({"axes.unicode_minus": False, "font.size": 11})
    selected = [r for r in air if r["trial"] in fit["included_trials"]]
    x = np.array([r["v_mean_m_s"] for r in selected])
    y = np.array([r["f_N"] for r in selected]) * 1000  # 图用mN，避免坐标出现大量前导零。
    fig, ax = plt.subplots(figsize=(7.2, 2.9), layout="constrained")
    xx = np.linspace(x.min() - .012, x.max() + .012, 200)
    ax.scatter(x, y, s=42, color="#173f5f", label="实验数据", zorder=3)
    ax.plot(xx, (fit["slope"] * xx + fit["intercept"]) * 1000,
            color="#bd4937", linewidth=1.7, label="最小二乘拟合")
    for row, xi, yi in zip(selected, x, y):
        ax.annotate(str(row["trial"]), (xi, yi), xytext=(7, 6), textcoords="offset points", fontsize=9)
    equation = (rf"$f = {fit['slope'] * 1000:.4f}\,v {fit['intercept'] * 1000:+.4f}$"
                + "\n" + rf"$R^2 = {fit['r_squared']:.4f}$")
    ax.text(.03, .05, equation, transform=ax.transAxes, va="bottom",
            bbox={"boxstyle": "round,pad=0.4", "facecolor": "white", "edgecolor": "#cccccc"})
    ax.set(title="空气阻力与速度的关系", xlabel="两门平均速度 v / (m/s)", ylabel="空气阻力 f / mN")
    ax.margins(y=.13)
    ax.grid(alpha=.22)
    ax.legend(loc="upper right", frameon=False)
    fig.savefig(path, dpi=300)
    plt.close(fig)


def latex_rows(rows: list[list[str]]) -> str:
    return "\n".join(" & ".join(row).replace("—", r"\textemdash") + r" \\" for row in rows)


def write_report_parts(report: Path, air: list[dict], elastic: list[dict], inelastic: list[dict], fit: dict,
                       plot: Path, raw_csv: Path) -> None:
    report.mkdir(parents=True, exist_ok=True)
    (report / "figures").mkdir(exist_ok=True)
    shutil.copy2(plot, report / "figures/air_resistance_fit_zh.png")
    # Public version: numeric CSV input only; raw photos remain private.
    prelab = report / "prelab_report.tex"
    if prelab.exists():
        body = prelab.read_text(encoding="utf-8").split(r"\section*{1. 实验综述}", 1)[1]
        body = r"\subsection*{1. 实验综述}" + body.split(r"\end{document}", 1)[0]
        body = body.replace(r"\section*{2.", r"\subsection*{2.").replace(r"\section*{3.", r"\subsection*{3.")
        (report / "prelab_content.tex").write_text("% 从现有预习报告提取，保留正文。\n" + body, encoding="utf-8")
    values = {
        "MassOne": f"{air[0]['m1_kg']:.4f}", "MassTwo": f"{elastic[0]['m2_kg']:.4f}",
        "AirMeanV": f"{fit['x_mean']:.5f}", "AirMeanA": f"{fit['a_mean']:.5f}",
        "AirMeanFMilli": f"{fit['y_mean'] * 1000:.5f}",
        "AirSlopeMilli": f"{fit['slope'] * 1000:.4f}",
        "AirInterceptMilli": f"{fit['intercept'] * 1000:+.4f}",
        "AirRSquared": f"{fit['r_squared']:.4f}",
        "ElasticMeanE": f"{np.mean([r['e'] for r in elastic]):.4f}",
        "ElasticMinE": f"{min(r['e'] for r in elastic):.4f}",
        "ElasticMaxE": f"{max(r['e'] for r in elastic):.4f}",
    }
    delta_p, relative = b3_alternative_momentum(inelastic)
    values["BThreeHypDeltaScaled"] = f"{delta_p / 1e-4:.4f}"
    values["BThreeHypRelative"] = f"{relative:.2f}"
    for prefix, rows in (("Elastic", elastic), ("Inelastic", inelastic)):
        values[prefix + "LossMin"] = f"{min(-r['delta_E_over_E1_percent'] for r in rows):.2f}"
        values[prefix + "LossMax"] = f"{max(-r['delta_E_over_E1_percent'] for r in rows):.2f}"
        values[prefix + "PMin"] = f"{min(abs(r['delta_P_over_P1_percent']) for r in rows):.2f}"
        values[prefix + "PMax"] = f"{max(abs(r['delta_P_over_P1_percent']) for r in rows):.2f}"
    (report / "collision_values.tex").write_text(
        "% 脚本生成；运行 scripts/lab3_collision.py 更新。\n"
        + "\n".join("\\newcommand{\\" + key + "}{" + value + "}" for key, value in values.items()) + "\n",
        encoding="utf-8")
    air_tex = r"""% 脚本生成；a为记录值。
\begin{tabular}{rrrrrr}
\toprule
组号 & $u_1$ & $u_2$ & $v$ & $a$ & $f$ \\
 & \multicolumn{3}{c}{cm/s} & cm/s$^2$ & mN \\
\midrule
""" + latex_rows([air_cells(row) for row in air]) + "\n\\bottomrule\n\\end{tabular}\n"
    (report / "air_table.tex").write_text(air_tex, encoding="utf-8")
    for name, rows in (("a", elastic), ("b", inelastic)):
        cells = [collision_cells(row) for row in rows]
        table = r"""% 脚本生成；一个表分两栏块排版，避免缩小字号。
\begin{tabular}{rrrrrrrrr}
\toprule
组号 & $v_{10}$ & $v_{20}$ & $v_{11}$ & $v_{21}$ & $P_1$ & $P_2$ & $E_1$ & $E_2$ \\
 & \multicolumn{4}{c}{cm/s} & \multicolumn{2}{c}{$10^{-3}$ kg$\cdot$m/s} & \multicolumn{2}{c}{mJ} \\
\midrule
""" + latex_rows([row[:9] for row in cells]) + r"""
\bottomrule
\end{tabular}
\par\vspace{7pt}
\begin{tabular}{rrrrrr}
\toprule
组号 & $\Delta P$ & $\Delta E$ & $\Delta P/P_1$ & $\Delta E/E_1$ & $e$ \\
 & $10^{-3}$ kg$\cdot$m/s & mJ & \% & \% & \\
\midrule
""" + latex_rows([[row[0]] + row[9:] for row in cells]) + "\n\\bottomrule\n\\end{tabular}\n"
        (report / f"collision_{name}_table.tex").write_text(table, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--report-dir", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--exclude-air", type=int, nargs="*", default=DEFAULT_EXCLUDED_AIR_TRIALS,
                        help="不参与空气阻力拟合的组号，默认5；仅写此选项则保留全部数据。")
    args = parser.parse_args()
    groups = read_data(args.input)
    air = process_air(groups["air"])
    elastic, inelastic = process_collision(groups["a"], "a"), process_collision(groups["b"], "b")
    fit = fit_air(air, args.exclude_air)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for filename, rows in (("air_results.csv", air), ("collision_a_results.csv", elastic),
                           ("collision_b_results.csv", inelastic)):
        write_csv(args.output_dir / filename, rows)
    plot = args.output_dir / "air_resistance_fit_zh.png"
    plot_air(plot, air, fit)
    write_markdown(args.output_dir / "lab3_results.md", air, elastic, inelastic, fit)
    write_report_parts(args.report_dir, air, elastic, inelastic, fit, plot, args.input)
    print(f"完成：{args.output_dir}")
    print(f"f = ({fit['slope']:.10f} kg/s) v {fit['intercept']:+.10f} N; R² = {fit['r_squared']:.6f}")
    print(f"报告数据已更新：{args.report_dir}")


if __name__ == "__main__":
    main()
