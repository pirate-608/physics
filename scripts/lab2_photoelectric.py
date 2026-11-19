#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""光电效应：逐次拟合后取平均，以及对电压均值作最小二乘拟合。

在仓库根目录运行：
    .venv/Scripts/python scripts/lab2_photoelectric.py
    .venv/Scripts/python scripts/lab2_photoelectric.py --exclude 365
    .venv/Scripts/python scripts/lab2_photoelectric.py --exclude 365 405

默认保留全部波长；--exclude 排除整个波长列，两种方法均重新计算。
输出默认位于 data/processed/lab2/all 或 without_365nm 等独立目录。
逐个排除的对照只供核查，不作粗大误差判定，也不自动改动原始数据。
按本次实验指定，将 ±3% 用作电压相对允差，均匀分布计算 B 类及合成标准不确定度。
不同波长的 B 类分量按不相关处理；同一波长的仪器分量不因重复测量而减小。
依赖：numpy、matplotlib（已列于项目 requirements.txt）。
"""
from __future__ import annotations

import argparse
import csv
import math
import re
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = ROOT / "data/raw/lab2/lab2_raw_data.md"
DEFAULT_OUTPUT = ROOT / "data/processed/lab2"
FREQUENCY_SCALE = 1e14  # Hz；自变量 x = nu / (10^14 Hz)
# 使用讲义表 1 的频率，不再用标称整数波长重新换算。
FREQUENCIES = {365: 8.214, 405: 7.408, 436: 6.879, 546: 5.490, 577: 5.196}
E_CHARGE = 1.602176634e-19  # C，SI 定义值
H_REFERENCE = 6.62607015e-34  # J s，SI 定义值
RELATIVE_TOLERANCE = 0.03
PARAMETERS = (
    ("a_V", "斜率 a", "V"),
    ("b_V", "截距 b", "V"),
    ("h_J_s", "普朗克常数 h", "J s"),
    ("W_eV", "逸出功 W", "eV"),
    ("nu0_Hz", "红限频率 ν₀", "Hz"),
)


@dataclass
class Data:
    wavelengths: tuple[int, ...]
    trials: tuple[int, ...]
    voltage: np.ndarray  # 行为测量次数，列为波长；保留原始正负号。

    @property
    def x(self) -> np.ndarray:
        return np.array([FREQUENCIES[w] for w in self.wavelengths])

    @property
    def cutoff(self) -> np.ndarray:
        return np.abs(self.voltage)


@dataclass
class LineFit:
    a: float
    b: float
    residuals: np.ndarray
    s_y: float
    covariance: np.ndarray  # 参数顺序 (a, b)，包含两者协方差。
    r_squared: float


@dataclass
class Estimate:
    method: str
    values: np.ndarray
    u_a: np.ndarray
    u_b: np.ndarray
    between_trial_s: np.ndarray | None = None

    @property
    def u_c(self) -> np.ndarray:
        return np.hypot(self.u_a, self.u_b)


def read_data(path: Path) -> Data:
    """读取带有 nm 列名的 Markdown 表格；拒绝缺列、重复次数和非有限数。"""
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    header = None
    for i, line in enumerate(lines):
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) > 1 and all(re.fullmatch(r"\d+\s*nm", c) for c in cells[1:]):
            header = (i, tuple(int(re.match(r"\d+", c)[0]) for c in cells[1:]))
            break
    if header is None:
        raise ValueError("未找到以 365 nm 等波长为列名的数据表。")
    index, wavelengths = header
    if len(set(wavelengths)) != len(wavelengths):
        raise ValueError("数据表含重复波长列。")
    if unknown := set(wavelengths) - FREQUENCIES.keys():
        raise ValueError(f"讲义未提供这些波长的频率：{sorted(unknown)} nm。")
    trials, readings = [], []
    for line in lines[index + 1:]:
        if not line.strip().startswith("|"):
            break
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
            continue
        if len(cells) != len(wavelengths) + 1 or not re.fullmatch(r"[1-9]\d*", cells[0]):
            raise ValueError(f"数据行格式或列数不正确：{line}")
        trial = int(cells[0])
        if trial in trials:
            raise ValueError(f"测量次数重复：{trial}")
        try:
            values = [float(c.replace("−", "-")) for c in cells[1:]]
        except ValueError as exc:
            raise ValueError(f"第 {trial} 次测量含非数值电压。") from exc
        if not all(math.isfinite(v) for v in values):
            raise ValueError(f"第 {trial} 次测量含空缺或非有限电压。")
        trials.append(trial)
        readings.append(values)
    if len(trials) < 2:
        raise ValueError("至少需要两次完整测量，才能计算重复测量的 A 类不确定度。")
    if len(wavelengths) < 3:
        raise ValueError("至少需要三个不同波长，才能计算直线拟合的残差不确定度。")
    return Data(wavelengths, tuple(trials), np.array(readings))


def fit_line(x: np.ndarray, y: np.ndarray) -> LineFit:
    """最小化 Σ[y_i-(a*x_i+b)]²；等权、频率不确定度忽略。"""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    if x.ndim != 1 or y.shape != x.shape or x.size < 3:
        raise ValueError("直线拟合至少需要三对一维数据。")
    if not (np.isfinite(x).all() and np.isfinite(y).all()):
        raise ValueError("拟合数据必须为有限数。")
    x_bar, y_bar = float(x.mean()), float(y.mean())
    dx = x - x_bar
    sxx = float(dx @ dx)
    if sxx == 0:
        raise ValueError("所有频率相同，无法拟合斜率。")
    a = float(dx @ (y - y_bar)) / sxx
    b = y_bar - a * x_bar
    residuals = y - (a * x + b)
    variance = float(residuals @ residuals) / (x.size - 2)
    covariance = variance * np.array([
        [1 / sxx, -x_bar / sxx],
        [-x_bar / sxx, 1 / x.size + x_bar**2 / sxx],
    ])
    sst = float((y - y_bar) @ (y - y_bar))
    r_squared = 1 - float(residuals @ residuals) / sst if sst > 0 else math.nan
    return LineFit(a, b, residuals, math.sqrt(variance), covariance, r_squared)


def physical_values(a: float, b: float) -> np.ndarray:
    if a == 0:
        raise ValueError("拟合斜率为零，红限频率无法计算。")
    return np.array([a, b, E_CHARGE * a / FREQUENCY_SCALE,
                     -b, -b / a * FREQUENCY_SCALE])


def physical_jacobian(a: float, b: float) -> np.ndarray:
    """参数顺序 (a,b)，结果顺序与 PARAMETERS 相同。"""
    physical_values(a, b)  # 检查零斜率。
    return np.array([
        [1, 0], [0, 1], [E_CHARGE / FREQUENCY_SCALE, 0], [0, -1],
        [b / a**2 * FREQUENCY_SCALE, -FREQUENCY_SCALE / a],
    ])
def propagate(fit: LineFit, covariance: np.ndarray | None = None) -> np.ndarray:
    """传播 A、B 或合成参数协方差；ν₀ 保留 a、b 的协方差项。"""
    jacobian = physical_jacobian(fit.a, fit.b)
    covariance = fit.covariance if covariance is None else covariance
    variances = np.diag(jacobian @ covariance @ jacobian.T)
    return np.sqrt(np.maximum(variances, 0))


def regression_sensitivity(x: np.ndarray) -> np.ndarray:
    """各输入电压对 (a,b) 的灵敏系数，形状为 2×n。"""
    g = (x - x.mean()) / np.sum((x - x.mean())**2)
    return np.vstack([g, 1 / len(x) - x.mean() * g])


def instrument_covariance(x: np.ndarray, y: np.ndarray, relative_tolerance: float) -> np.ndarray:
    """各波长电压 B 类分量不相关；均匀分布 u_B(U_i)=relative_tolerance*|U_i|/sqrt(3)。"""
    u_b = relative_tolerance * np.abs(y) / math.sqrt(3)
    weighted = regression_sensitivity(x) * u_b
    return weighted @ weighted.T


def analyze(data: Data, excluded: tuple[int, ...] = (),
            relative_tolerance: float = RELATIVE_TOLERANCE) -> dict:
    if not math.isfinite(relative_tolerance) or relative_tolerance < 0:
        raise ValueError("相对允差必须为非负有限数。")
    if unknown := set(excluded) - set(data.wavelengths):
        raise ValueError(f"要排除的波长不在原始表中：{sorted(unknown)} nm。")
    keep = np.array([w not in excluded for w in data.wavelengths])
    if keep.sum() < 3:
        raise ValueError("排除后须至少保留三个波长；两个点不能估计拟合残差方差。")
    x, y = data.x[keep], data.cutoff[:, keep]
    fits = [fit_line(x, row) for row in y]
    values = np.array([physical_values(f.a, f.b) for f in fits])
    std = values.std(axis=0, ddof=1)
    mean_fit = fit_line(x, y.mean(axis=0))
    covariance_b = instrument_covariance(x, y.mean(axis=0), relative_tolerance)
    ols = Estimate("ols", physical_values(mean_fit.a, mean_fit.b),
                   propagate(mean_fit), propagate(mean_fit, covariance_b))
    # 同一波长的相对仪器分量在各轮共享，不按独立重复测量缩小。
    # 对非线性的 ν₀，先求每轮的输入灵敏系数，再对灵敏系数取平均。
    sensitivity = regression_sensitivity(x)
    repeat_sensitivity = np.mean([
        (physical_jacobian(f.a, f.b) @ sensitivity) * row
        for f, row in zip(fits, y)
    ], axis=0)
    repeat_u_b = np.linalg.norm(repeat_sensitivity, axis=1) * relative_tolerance / math.sqrt(3)
    repeat = Estimate("repeat", values.mean(axis=0), std / math.sqrt(len(fits)), repeat_u_b, std)
    # 逐个暂时去掉一个保留波长。仅比较敏感性，绝不自动排除。
    loo = []
    if keep.sum() > 3:
        for omitted in np.flatnonzero(keep):
            subset = keep.copy()
            subset[omitted] = False
            f = fit_line(data.x[subset], data.cutoff[:, subset].mean(axis=0))
            p, u = physical_values(f.a, f.b), propagate(f)
            ub = propagate(f, instrument_covariance(data.x[subset],
                           data.cutoff[:, subset].mean(axis=0), relative_tolerance))
            loo.append({
                "omitted_nm": data.wavelengths[omitted], "n_wavelengths": int(subset.sum()),
                "a_V": f.a, "h_J_s": p[2], "uA_h_J_s": u[2],
                "uB_h_J_s": ub[2], "uC_h_J_s": math.hypot(u[2], ub[2]),
                "relative_error_h_percent": (p[2] / H_REFERENCE - 1) * 100,
                "omitted_prediction_residual_mV": 1000 * float(
                    data.cutoff[:, omitted].mean() - (f.a * data.x[omitted] + f.b)),
                "s_y_V": f.s_y,
            })
    return dict(keep=keep, fits=fits, trial_values=values,
                repeat=repeat, ols=ols, mean_fit=mean_fit, leave_one_out=loo,
                relative_tolerance=relative_tolerance, covariance_b=covariance_b,
                covariance_c=mean_fit.covariance + covariance_b)


def write_csv(path: Path, fields: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows({k: f"{v:.12g}" if isinstance(v, (float, np.floating)) else v
                          for k, v in row.items()} for row in rows)


def export_tables(out: Path, data: Data, result: dict) -> None:
    y = data.cutoff
    mean = y.mean(axis=0)
    std = y.std(axis=0, ddof=1)
    fit = result["mean_fit"]
    voltage_u_b = result["relative_tolerance"] * mean / math.sqrt(3)
    data_rows = [{
        "wavelength_nm": w, "frequency_Hz": data.x[i] * FREQUENCY_SCALE,
        "used": bool(result["keep"][i]), "mean_Ua_V": mean[i],
        "s_Ua_V": std[i], "uA_mean_Ua_V": std[i] / math.sqrt(len(data.trials)),
        "uB_mean_Ua_V": voltage_u_b[i],
        "uC_mean_Ua_V": math.hypot(std[i] / math.sqrt(len(data.trials)), voltage_u_b[i]),
        "residual_to_selected_ols_V": mean[i] - (fit.a * data.x[i] + fit.b),
    } for i, w in enumerate(data.wavelengths)]
    write_csv(out / "data_summary.csv", list(data_rows[0]), data_rows)
    trial_rows = []
    for trial, f, values in zip(data.trials, result["fits"], result["trial_values"]):
        trial_rows.append(dict(trial=trial, **{p[0]: v for p, v in zip(PARAMETERS, values)},
                               s_y_V=f.s_y, r_squared=f.r_squared))
    write_csv(out / "trial_fits.csv", list(trial_rows[0]), trial_rows)
    summary_rows = []
    for estimate in (result["repeat"], result["ols"]):
        for i, (key, label, unit) in enumerate(PARAMETERS):
            value, u = float(estimate.values[i]), float(estimate.u_a[i])
            summary_rows.append({
                "method": estimate.method, "parameter": key, "label": label,
                "value": value, "between_trial_s": (float(estimate.between_trial_s[i])
                    if estimate.between_trial_s is not None else ""),
                "uA": u, "uB": float(estimate.u_b[i]), "uC": float(estimate.u_c[i]), "unit": unit,
                "relative_uA_percent": u / abs(value) * 100 if value else "",
                "relative_uC_percent": estimate.u_c[i] / abs(value) * 100 if value else "",
                "voltage_relative_tolerance": result["relative_tolerance"],
                "r_squared_mean_fit": fit.r_squared,
                "relative_error_h_percent": (value / H_REFERENCE - 1) * 100 if i == 2 else "",
                "n_trials": len(data.trials), "n_wavelengths": int(result["keep"].sum()),
                "excluded_nm": ",".join(str(w) for w, k in zip(data.wavelengths, result["keep"]) if not k),
            })
    write_csv(out / "summary.csv", list(summary_rows[0]), summary_rows)
    loo_fields = ["omitted_nm", "n_wavelengths", "a_V", "h_J_s", "uA_h_J_s", "uB_h_J_s", "uC_h_J_s",
                  "relative_error_h_percent", "omitted_prediction_residual_mV", "s_y_V"]
    write_csv(out / "leave_one_out.csv", loo_fields, result["leave_one_out"])


def plot_fits(out: Path, data: Data, result: dict) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "font.sans-serif": ["Microsoft YaHei", "SimHei", "DejaVu Sans"],
        "axes.unicode_minus": False,
        "font.size": 10,
    })
    x, y, keep = data.x, data.cutoff, result["keep"]
    xx = np.linspace(x.min() - 0.12, x.max() + 0.12, 200)
    fig, axes = plt.subplots(2, 2, figsize=(11, 7.5), layout="constrained")
    colors = plt.get_cmap("tab10")
    for i, (trial, row, f) in enumerate(zip(data.trials, y, result["fits"])):
        color = colors(i % 10)
        axes[0, 0].plot(x[keep], row[keep], "o", ms=3, color=color)
        axes[0, 0].plot(xx, f.a * xx + f.b, color=color, lw=1, label=f"第{trial}次")
        axes[1, 0].plot(x[keep], 1000 * f.residuals, "o", color=color, ms=4)
    mean, fit = y.mean(axis=0), result["mean_fit"]
    mean_u = y.std(axis=0, ddof=1) / math.sqrt(len(data.trials))
    axes[0, 1].errorbar(x[keep], mean[keep], yerr=mean_u[keep], fmt="o", ms=4,
                      capsize=3, color="tab:blue", label="电压均值及其A类误差棒")
    axes[0, 1].plot(xx, fit.a * xx + fit.b, color="tab:blue", label="最小二乘拟合")
    axes[0, 1].text(0.04, 0.66, rf"$R^2={fit.r_squared:.6f}$",
                     transform=axes[0, 1].transAxes, va="top")
    residuals = mean - (fit.a * x + fit.b)
    axes[1, 1].errorbar(x[keep], residuals[keep] * 1000, yerr=mean_u[keep] * 1000,
                      fmt="o", capsize=3, color="tab:blue")
    if (~keep).any():
        axes[0, 0].plot(np.tile(x[~keep], len(data.trials)), y[:, ~keep].ravel(),
                        "x", color="gray", label="未参与拟合")
        axes[0, 1].plot(x[~keep], mean[~keep], "x", color="gray", label="未参与拟合")
        axes[1, 1].plot(x[~keep], residuals[~keep] * 1000, "x", color="gray")
    for ax in axes.ravel():
        ax.set_xlabel(r"频率 $\nu/(10^{14}\,\mathrm{Hz})$")
        ax.grid(alpha=0.25)
        ax.set_xlim(xx[0], xx[-1])
    for ax in axes[0]:
        ax.set_ylabel(r"遏止电压 $U_a/\mathrm{V}$")
        ax.legend(fontsize=8)
    for ax in axes[1]:
        ax.set_ylabel("电压残差 / mV")
        ax.axhline(0, color="black", lw=0.8)
    for w, xi, yi in zip(data.wavelengths, x, residuals):
        axes[1, 1].annotate(f"{w} nm", (xi, yi * 1000),
                            xytext=(-4 if xi == x.max() else 4, 6),
                            ha="right" if xi == x.max() else "left",
                            textcoords="offset points", fontsize=8)
    axes[0, 0].set_title(f"逐次直线拟合（共{len(data.trials)}次，对照）")
    axes[0, 1].set_title("电压均值的最小二乘拟合（主方法）")
    axes[1, 0].set_title("各次拟合的残差")
    axes[1, 1].set_title("均值点拟合的残差")
    used = ", ".join(str(w) for w, k in zip(data.wavelengths, keep) if k)
    fig.suptitle(f"光电效应：参与拟合的波长为 {used} nm")
    fig.savefig(out / "fits.png", dpi=180)
    fig.savefig(out / "fits.svg")
    plt.close(fig)

    # 正式报告只展示主方法及保留数据，误差棒不改变等权拟合方式。
    plt.rcParams.update({"font.size": 13, "axes.titlesize": 14,
                         "xtick.labelsize": 12, "ytick.labelsize": 12,
                         "legend.fontsize": 12})
    fig, axes = plt.subplots(1, 2, figsize=(10.8, 3.35), layout="constrained")
    x_used = x[keep]
    x_line = np.linspace(x_used.min() - 0.10, x_used.max() + 0.10, 200)
    axes[0].plot(x_line, fit.a * x_line + fit.b, color="#22577a", lw=1.6,
                 label="最小二乘拟合")
    axes[0].errorbar(x_used, mean[keep], yerr=mean_u[keep], fmt="o",
                     ms=5, capsize=3, color="#bc6c25", label="电压均值")
    axes[1].errorbar(x_used, residuals[keep] * 1000, yerr=mean_u[keep] * 1000,
                     fmt="o", ms=5, capsize=3, color="#22577a")
    axes[1].axhline(0, color="gray", lw=1)
    for i in np.flatnonzero(keep):
        right = x[i] == x_used.max()
        axes[1].annotate(f"{data.wavelengths[i]} nm", (x[i], residuals[i] * 1000),
                         xytext=(-6 if right else 6, 7),
                         ha="right" if right else "left",
                         textcoords="offset points", fontsize=12)
    for ax in axes:
        ax.set_xlabel(r"频率 $\nu/(10^{14}\,\mathrm{Hz})$")
        ax.set_xlim(x_line[0], x_line[-1])
        ax.grid(alpha=0.2)
    axes[0].set_ylabel(r"遏止电压 $U_a/\mathrm{V}$")
    axes[1].set_ylabel("电压残差 / mV")
    axes[0].set_title("遏止电压与频率的线性关系")
    axes[1].set_title("最小二乘拟合残差")
    axes[0].legend(loc="upper left", frameon=False)
    axes[0].text(0.05, 0.66, rf"$R^2={fit.r_squared:.6f}$",
                 transform=axes[0].transAxes, va="top")
    axes[1].margins(y=0.24)
    fig.savefig(out / "fit_main_zh.png", dpi=240)
    fig.savefig(out / "fit_main_zh.svg")
    plt.close(fig)


def write_report_files(report_dir: Path, out: Path, data: Data, result: dict) -> None:
    """生成报告数值与表格，避免正式报告与脚本计算结果不一致。"""
    report_dir.mkdir(parents=True, exist_ok=True)
    figures = report_dir / "figures"
    figures.mkdir(exist_ok=True)
    for suffix in ("png", "svg"):
        shutil.copyfile(out / f"fit_main_zh.{suffix}", figures / f"photoelectric_fit_zh.{suffix}")
    main, repeat, fit = result["ols"], result["repeat"], result["mean_fit"]

    def reported(value: float, u: float, scale: float, exponent: int, unit: str) -> str:
        # 不确定度取两位有效数字，中心值保留相同小数位。
        digits = max(0, 1 - math.floor(math.log10(u / scale))) if u else 6
        return (rf"({value / scale:.{digits}f}\pm{u / scale:.{digits}f})"
                + (rf"\times10^{{{exponent}}}" if exponent else "")
                + (rf"\,\mathrm{{{unit}}}" if unit else ""))

    macros = {
        "MainK": f"{main.values[0] * 10:.6f}",
        "MainB": f"{main.values[1]:.6f}",
        "MainH": f"{main.values[2] / 1e-34:.6f}",
        "MainUaH": f"{main.u_a[2] / 1e-34:.6f}",
        "MainUaK": f"{main.u_a[0] / 1e-3:.5f}",
        "MainUaB": f"{main.u_a[1]:.6f}",
        "MainSy": f"{fit.s_y * 1000:.5f}",
        "MainRelative": f"{main.u_a[2] / main.values[2] * 100:.3f}",
        "MainUcRelative": f"{main.u_c[2] / main.values[2] * 100:.3f}",
        "MainUbH": f"{main.u_b[2] / 1e-34:.6f}",
        "MainUcH": f"{main.u_c[2] / 1e-34:.6f}",
        "MainRsquared": f"{fit.r_squared:.6f}",
        "VoltageTolerance": f"{result['relative_tolerance']:.8g}",
        "VoltageTolerancePercent": f"{result['relative_tolerance'] * 100:g}",
        "MainDeviation": f"{(main.values[2] / H_REFERENCE - 1) * 100:.2f}",
        "RepeatK": f"{repeat.values[0] * 10:.6f}",
        "RepeatH": f"{repeat.values[2] / 1e-34:.6f}",
        "RepeatUaH": f"{repeat.u_a[2] / 1e-34:.6f}",
        "RepeatRelative": f"{repeat.u_a[2] / repeat.values[2] * 100:.4f}",
        "RepeatSK": f"{repeat.between_trial_s[0] * 1e4:.5f}",
        "RepeatUaK": f"{repeat.u_a[0] * 1e4:.5f}",
        "ReportedH": reported(main.values[2], main.u_c[2], 1e-34, -34, "J\\,s"),
        "ReportedW": reported(main.values[3], main.u_c[3], 1, 0, "eV"),
        "ReportedNu": reported(main.values[4], main.u_c[4], 1e14, 14, "Hz"),
        "ReportedHScaled": reported(main.values[2], main.u_c[2], 1e-34, 0, ""),
        "ReportedWScaled": reported(main.values[3], main.u_c[3], 1, 0, ""),
        "ReportedNuScaled": reported(main.values[4], main.u_c[4], 1e14, 0, ""),
    }
    lines = ["% 自动生成；Reported* 为合成标准不确定度，Ua/Ub/Uc 分别表示 A/B/合成分量。"]
    lines += [rf"\newcommand{{\{name}}}{{{value}}}" for name, value in macros.items()]
    (report_dir / "photoelectric_values.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")

    keep = result["keep"]
    waves = np.array(data.wavelengths)[keep]
    rows = [r"\begin{tabular}{l" + "r" * len(waves) + "}", r"\toprule",
            "波长 / nm & " + " & ".join(map(str, waves)) + r" \\",
            r"频率 / ($10^{14}\,\mathrm{Hz}$) & "
            + " & ".join(f"{x:.3f}" for x in data.x[keep]) + r" \\", r"\midrule"]
    for trial, values in zip(data.trials, data.cutoff[:, keep]):
        rows.append(f"第{trial}次 / V & " + " & ".join(f"{v:.3f}" for v in values) + r" \\")
    rows += [r"\midrule", r"平均值 / V & "
             + " & ".join(f"{v:.4f}" for v in data.cutoff[:, keep].mean(axis=0)) + r" \\",
             r"\bottomrule", r"\end{tabular}"]
    (report_dir / "photoelectric_data_table.tex").write_text("\n".join(rows) + "\n", encoding="utf-8")
    rows = [r"\begin{tabular}{l" + "r" * len(data.trials) + "}", r"\toprule",
            "测量次数 & " + " & ".join(map(str, data.trials)) + r" \\", r"\midrule",
            r"$K_j/(10^{-15}\,\mathrm{V\,s})$ & "
            + " & ".join(f"{f.a * 10:.5f}" for f in result["fits"]) + r" \\",
            r"\bottomrule", r"\end{tabular}"]
    (report_dir / "photoelectric_repeat_table.tex").write_text("\n".join(rows) + "\n", encoding="utf-8")
    rows = [r"\begin{tabular}{lrrr}", r"\toprule",
            r"物理量及单位 & A类 $u_A$ & B类 $u_B$ & 合成 $u_c$ \\", r"\midrule"]
    for i, scale, label in [
        (2, 1e-34, r"普朗克常数 $h/(10^{-34}\,\mathrm{J\,s})$"),
        (3, 1, r"逸出功 $W/\mathrm{eV}$"),
        (4, 1e14, r"红限频率 $\nu_0/(10^{14}\,\mathrm{Hz})$"),
    ]:
        rows.append(label + " & " + " & ".join(
            f"{u[i] / scale:.6f}" for u in (main.u_a, main.u_b, main.u_c)) + r" \\")
    rows += [r"\bottomrule", r"\end{tabular}"]
    (report_dir / "photoelectric_uncertainty_table.tex").write_text(
        "\n".join(rows) + "\n", encoding="utf-8")


def write_markdown(out: Path, source: Path, data: Data, result: dict, reason: str) -> None:
    keep = result["keep"]
    retained = "、".join(str(w) for w, k in zip(data.wavelengths, keep) if k)
    excluded = "、".join(str(w) for w, k in zip(data.wavelengths, keep) if not k) or "无"
    fit, repeat, ols = result["mean_fit"], result["repeat"], result["ols"]
    lines = ["# 光电效应数据处理结果", "", f"数据来源：`{source.as_posix()}`。",
             f"保留波长：{retained} nm；排除波长：{excluded}。每个波长 {len(data.trials)} 次测量。"]
    if reason:
        lines.append(f"排除说明（用户输入）：{reason.strip()}")
    lines += ["", "取遏止电压 $U_a=|U|$；频率 $\\nu$ 采用讲义表1。令 $x=\\nu/(10^{14}\\,\\mathrm{Hz})$ 为缩放后的频率，拟合 $U_a=ax+b$。其中 a 为该坐标下的斜率，b 为截距，单位均为 V；报告中以实际频率为横轴的斜率为 $K=a/(10^{14}\\,\\mathrm{Hz})$。",
              "", "$$h=\\frac{ea}{10^{14}\\,\\mathrm{Hz}},\\qquad W=-eb,\\qquad \\nu_0=-\\frac ba\\,10^{14}\\,\\mathrm{Hz}.$$",
              "", "其中 h 为普朗克常数，W 为阴极材料的逸出功，ν₀为红限频率；$e=1.602176634\\times10^{-19}\\,\\mathrm C$ 为元电荷。W 以 eV 表示时，数值为 $-b$（b 以 V 表示）。",
              "", "## 不确定度记号", "",
              "- $u_A$：由测量数据评定的A类标准不确定度。",
              "- $u_B$：由仪器允差评定的B类标准不确定度。",
              "- $u_c$：A、B两类合成后的标准不确定度。",
              "", "括号内注明被评定的量，如 $u_A(h)$ 是普朗克常数的A类标准不确定度。大写 $U_a$ 表示遏止电压，小写 $u_A$ 表示A类不确定度。以下所有不确定度均未乘扩展因子。",
              "", "## 两种方法", "",
              f"- 平均斜率法（repeat，对照）：每一行分别拟合，计算各次的 a、b、h、W、ν₀，再分别取平均。m={len(data.trials)} 是测量轮数，s 是各次结果的样本标准偏差；$s/\\sqrt m$ 为平均值的A类标准不确定度。ν₀先逐次计算再平均。",
              "- 最小二乘法（ols，正式）：先对每个波长取电压均值，再作等权直线拟合。",
              "", "在最小二乘法中，i 对应保留的波长，n 是保留波长数；$\\bar U_i$ 为第 i 个波长的电压均值，$\\bar x$ 为保留频率 x 的均值。残差 $r_i=\\bar U_i-(ax_i+b)$ 是电压均值与直线预测值之差。令 $D=\\sum(x_i-\\bar x)^2$ 为频率 x 的离差平方和，则残差标准偏差及斜率的A类不确定度为：", "",
              "$$s_y=\\sqrt{\\frac{\\sum r_i^2}{n-2}},\\qquad u_A(a)=\\frac{s_y}{\\sqrt D}.$$",
              "", "截距的A类不确定度及斜率与截距的A类协方差为：", "",
              "$$u_A^2(b)=s_y^2\\left[\\frac1n+\\frac{\\bar x^2}{D}\\right],\\quad \\operatorname{cov}_A(a,b)=-\\frac{\\bar x s_y^2}{D}.$$",
              "", "协方差表示两个拟合参数的不确定度相关性。红限频率同时依赖二者，传播时计入该相关项：", "",
              "$$u_A^2(\\nu_0)=(10^{14}\\,\\mathrm{Hz})^2\\left[\\frac{b^2}{a^4}u_A^2(a)+\\frac1{a^2}u_A^2(b)-\\frac{2b}{a^3}\\operatorname{cov}_A(a,b)\\right].$$",
              "", f"电压相对允差按±{result['relative_tolerance'] * 100:g}%处理"
              + "，按均匀分布计算第 i 个波长电压均值的B类标准不确定度："
              + rf"$u_B(\bar U_i)={result['relative_tolerance']:.8g}|\bar U_i|/\sqrt3$。"
              + "不同波长分量按不相关传播，同一波长的仪器分量不因重复测量而缩小。",
              r"参数 a、b 的 B 类协方差由输入电压传播，ν₀保留参数协方差。对每个结果，$u_c=\sqrt{u_A^2+u_B^2}$。",
              "两种方法的A类评定分别报告，不相加。",
              "", "## 最小二乘结果", "", "| 物理量 | 结果 | A类 u_A | B类 u_B | 合成 u_c | 单位 |",
              "|---|---:|---:|---:|---:|---|"]
    for i, (_, label, unit) in enumerate(PARAMETERS):
        lines.append(f"| {label} | {ols.values[i]:.8g} | {ols.u_a[i]:.4g} | "
                     f"{ols.u_b[i]:.4g} | {ols.u_c[i]:.4g} | {unit} |")
    lines += ["", "## 平均斜率法对照", "",
              "| 物理量 | 平均值 | 样本标准偏差 s | A类 u_A | B类 u_B | 合成 u_c | 单位 |",
              "|---|---:|---:|---:|---:|---:|---|"]
    for i, (_, label, unit) in enumerate(PARAMETERS):
        lines.append(f"| {label} | {repeat.values[i]:.8g} | {repeat.between_trial_s[i]:.4g} | "
                     f"{repeat.u_a[i]:.4g} | {repeat.u_b[i]:.4g} | {repeat.u_c[i]:.4g} | {unit} |")
    lines += ["", f"均值点拟合：$U_a=({fit.a:.8f}x{fit.b:+.8f})\\,\\mathrm V$；"
              + f"决定系数 $R^2={fit.r_squared:.6f}$；残差标准偏差 $s_y={fit.s_y:.6g}\\,\\mathrm V$。",
              f"普朗克常数相对偏差：${(ols.values[2] / H_REFERENCE - 1) * 100:+.4f}\\%$（公认值 $h_0=6.62607015\\times10^{{-34}}\\,\\mathrm{{J\\,s}}$）。",
              "", "## 逐次拟合", "", "| 次数 | 斜率 a / V | 截距 b / V | 普朗克常数 h / (J s) | 逸出功 W / eV | 红限频率 ν₀ / Hz |",
              "|---:|---:|---:|---:|---:|---:|"]
    for trial, values in zip(data.trials, result["trial_values"]):
        lines.append(f"| {trial} | " + " | ".join(f"{v:.9g}" for v in values) + " |")
    lines += ["", "## 拟合与残差", "", "![拟合与残差](fits.png)", "",
              "误差棒表示各波长电压均值的A类标准不确定度；各波长在拟合中使用相同权重。灰叉表示手动排除的数据。",
              "", "## 逐个暂时排除波长的对照", "",
              "以下每行均从当前保留集合中暂时去掉一个波长，再对其余电压均值作OLS拟合。仅供核查影响大小，不是粗大误差检验，不改变上述正式结果。",
              "", "| 暂时去掉 / nm | h / (J s) | u_A(h) / (J s) | 相对偏差 / % | 被去掉点与新直线的电压差 / mV |",
              "|---:|---:|---:|---:|---:|"]
    for row in result["leave_one_out"]:
        lines.append(f"| {row['omitted_nm']} | {row['h_J_s']:.8g} | {row['uA_h_J_s']:.4g} | "
                     f"{row['relative_error_h_percent']:+.4f} | {row['omitted_prediction_residual_mV']:+.3f} |")
    if not result["leave_one_out"]:
        lines.append("\n当前仅保留三个波长，故不再生成逐个排除的拟合不确定度。")
    lines += ["", "是否排除波长应结合滤光片等独立实验依据，不能只根据 h 是否更接近公认值决定。",
              "", "重新拟合示例（在项目根目录运行）：", "", "```powershell",
              ".venv/Scripts/python scripts/lab2_photoelectric.py --exclude 365", "```", "",
              "默认全部保留与手动排除的结果分别存储；原始 Markdown 不变。CSV 保留计算位数，结果表尚未按不确定度作最终报告修约。", ""]
    (out / "results.md").write_text("\n".join(lines), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="输入 Markdown 路径")
    parser.add_argument("--exclude", type=int, nargs="+", default=[], metavar="NM", help="手动排除的波长，如 --exclude 365")
    parser.add_argument("--exclude-reason", default="", help="记录排除依据；不参与计算")
    parser.add_argument("--output-dir", type=Path, help="指定本次结果目录；默认按排除波长分别存储")
    parser.add_argument("--report-dir", type=Path, help="额外生成报告数值、表格和中文主拟合图")
    parser.add_argument("--relative-tolerance", type=float, default=RELATIVE_TOLERANCE,
                        help="电压相对允差，默认0.03（3%%），按均匀分布作B类评定")
    args = parser.parse_args(argv)
    try:
        data = read_data(args.input)
        excluded = tuple(sorted(set(args.exclude)))
        result = analyze(data, excluded, args.relative_tolerance)
        case = "without_" + "_".join(map(str, excluded)) + "nm" if excluded else "all"
        out = args.output_dir if args.output_dir is not None else DEFAULT_OUTPUT / case
        # 防止把生成文件写回源文件或覆盖源表。
        if args.input.resolve() in {(out / name).resolve() for name in
            ("results.md", "data_summary.csv", "trial_fits.csv", "summary.csv", "leave_one_out.csv", "fits.png", "fits.svg")}:
            raise ValueError("输出路径会覆盖输入文件，请更换 --output-dir。")
        out.mkdir(parents=True, exist_ok=True)
        export_tables(out, data, result)
        plot_fits(out, data, result)
        write_markdown(out, args.input.resolve(), data, result, args.exclude_reason)
        if args.report_dir is not None:
            write_report_files(args.report_dir, out, data, result)
    except (ValueError, OSError) as exc:
        parser.exit(2, f"错误：{exc}\n")
    print(f"保留波长：{', '.join(str(w) for w, k in zip(data.wavelengths, result['keep']) if k)} nm")
    print(f"排除波长：{', '.join(map(str, excluded)) or '无'}")
    for name, estimate in (("逐次拟合取平均", result["repeat"]), ("均值点最小二乘", result["ols"])):
        h, u = estimate.values[2], estimate.u_a[2]
        print(f"{name}：h={h:.8e} J s；u_A={u:.5e}；"
              f"u_B={estimate.u_b[2]:.5e}；u_c={estimate.u_c[2]:.5e} J s")
    print(f"结果目录：{out.resolve()}")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
