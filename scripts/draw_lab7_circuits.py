#!/usr/bin/env python3
"""生成实验7的平衡电桥和Cu50测温等效电路：PDF、SVG、PNG。

python scripts/draw_lab7_circuits.py
图中Cu50位于左下桥臂，U_g=V_B-V_D，极性对应课件的正号传递式。
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Polygon, FancyArrowPatch
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/2026-11-26_直流电桥的应用/figures"
INK = "#171b1e"


def wire(ax, *points):
    x, y = zip(*points)
    ax.plot(x, y, color=INK, lw=1.55, solid_capstyle="round", zorder=1)


def label(ax, point, text, size=15, ha="center", va="center"):
    ax.text(*point, text, fontsize=size, ha=ha, va=va, color=INK, zorder=5)


def node(ax, point, name, position):
    ax.add_patch(Circle(point, 0.045, facecolor=INK, edgecolor=INK, zorder=4))
    label(ax, position, "$"+name+"$", size=13)


def resistor(ax, start, end, text, position, adjustable=False):
    a, b = np.array(start, dtype=float), np.array(end, dtype=float)
    direction = (b-a)/np.linalg.norm(b-a)
    normal = np.array([-direction[1], direction[0]])
    middle = (a+b)/2
    half_length, half_width = 0.43, 0.145
    left, right = middle-half_length*direction, middle+half_length*direction
    wire(ax, a, left)
    wire(ax, right, b)
    ax.add_patch(Polygon([left-half_width*normal, right-half_width*normal,
                          right+half_width*normal, left+half_width*normal],
                         closed=True, facecolor="white", edgecolor=INK, lw=1.55, zorder=2))
    if adjustable:
        arrow = 0.52*direction+0.40*normal
        ax.add_patch(FancyArrowPatch(middle-arrow, middle+arrow, arrowstyle="-|>",
                                     mutation_scale=11, lw=1.25, color=INK, zorder=3))
    label(ax, position, text)


def detector(ax, left, right, symbol):
    middle = (np.array(left)+np.array(right))/2
    radius = 0.34
    wire(ax, left, (middle[0]-radius, middle[1]))
    wire(ax, (middle[0]+radius, middle[1]), right)
    ax.add_patch(Circle(middle, radius, facecolor="white", edgecolor=INK, lw=1.55, zorder=2))
    label(ax, middle, "$"+symbol+"$", size=16)


def source(ax, top, bottom, x=1.1):
    center = (x, (top[1]+bottom[1])/2)
    radius = 0.42
    wire(ax, top, (x, top[1]), (x, center[1]+radius))
    wire(ax, (x, center[1]-radius), (x, bottom[1]), bottom)
    ax.add_patch(Circle(center, radius, facecolor="white", edgecolor=INK, lw=1.55, zorder=2))
    label(ax, (x, center[1]+0.17), "+", size=13)
    label(ax, (x, center[1]-0.17), "−", size=14)
    label(ax, (x-0.72, center[1]), "$E$")


def canvas():
    fig, ax = plt.subplots(figsize=(6.8, 3.7))
    ax.set_aspect("equal")
    ax.set(xlim=(-0.05, 8.3), ylim=(-0.15, 5.0))
    ax.axis("off")
    fig.subplots_adjust(left=0.01, right=0.99, top=0.99, bottom=0.01)
    return fig, ax


def save(fig, out, name):
    for suffix in ("pdf", "svg", "png"):
        fig.savefig(out/f"{name}.{suffix}", bbox_inches="tight", pad_inches=0.06,
                    dpi=300, facecolor="white")
    plt.close(fig)


def balanced(out):
    fig, ax = canvas()
    a, b, c, d = (5.0,4.55), (2.9,2.40), (5.0,0.25), (7.1,2.40)
    source(ax, a, c)
    resistor(ax, a, b, "$R_1$", (3.57,3.82))
    resistor(ax, a, d, "$R_2$", (6.43,3.82))
    resistor(ax, b, c, "$R_x$", (3.56,0.99))
    resistor(ax, d, c, "$R_S$", (6.44,0.99), adjustable=True)
    detector(ax, b, d, "G")
    node(ax, a, "A", (5.0,4.85))
    node(ax, b, "B", (2.57,2.4))
    node(ax, c, "C", (5.0,-0.03))
    node(ax, d, "D", (7.45,2.4))
    save(fig, out, "bridge_balanced_circuit")


def temperature(out):
    fig, ax = canvas()
    a, b, c, d = (3.6,4.55), (3.6,2.40), (3.6,0.25), (7.1,2.40)
    source(ax, a, c)
    wire(ax, a, (7.1,4.55))
    wire(ax, c, (7.1,0.25))
    resistor(ax, a, b, "$R$", (3.02,3.48))
    resistor(ax, (7.1,4.55), d, "$R$", (7.66,3.48))
    resistor(ax, b, c, "$R_t$", (2.96,1.47))
    label(ax, (2.96,1.08), "Cu50", size=11)
    resistor(ax, d, (7.1,0.25), "$R$", (7.66,1.32), adjustable=True)
    detector(ax, b, d, "V")
    label(ax, (4.45,2.72), "+", size=13)
    label(ax, (6.32,2.72), "−", size=14)
    label(ax, (5.35,1.80), "$U_g$", size=15)
    node(ax, a, "A", (3.60,4.85))
    node(ax, b, "B", (3.26,2.67))
    node(ax, c, "C", (3.60,-0.03))
    node(ax, d, "D", (7.46,2.40))
    save(fig, out, "bridge_temperature_circuit")


def verify_polarity():
    # A接电源正端，C接负端；B、D为两支路中点。
    for r1,r2,rs in ((200.0,200.0,224.3), (100.0,200.0,250.0)):
        rx=r1/r2*rs
        assert math.isclose(3*rx/(r1+rx), 3*rs/(r2+rs), abs_tol=1e-13)
    for delta in (0.0,0.02,0.2):
        voltage=3*((1+delta)/(2+delta)-0.5)
        assert math.isclose(voltage, 3*delta/(4+2*delta), abs_tol=1e-13)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=OUT)
    args=parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"],
                         "mathtext.fontset": "stix", "svg.fonttype": "path", "pdf.fonttype": 42})
    verify_polarity()
    balanced(args.output_dir)
    temperature(args.output_dir)
    print("Created both circuits in PDF, SVG and PNG; checked bridge ratios and output polarity.")


if __name__=="__main__":
    main()
