# 大学物理实验记录

大学物理实验的预习报告、数据整理、Python 数据处理及 LaTeX 实验报告。

本仓库是脱敏镜像：报告中的姓名、学号、班级、指导教师和桌号留空，签名原始照片省略；实验读数、计算方法和结果保留。课程讲义、课件及步骤图片按原文件保留。

## 实验索引

| 日期 | 实验 | 实验报告 |
|---|---|---|
| 2026-09-24 | 分光计的调整和使用、光栅衍射 | [PDF](docs/2026-09-24_分光计的调整和使用+光栅衍射/experiment_report.pdf) · [TeX](docs/2026-09-24_分光计的调整和使用+光栅衍射/experiment_report.tex) |
| 2026-10-15 | 光电效应测定普朗克常数 | [PDF](docs/2026-10-15_光电效应测定普朗克常数/experiment_report.pdf) · [TeX](docs/2026-10-15_光电效应测定普朗克常数/experiment_report.tex) |
| 2026-10-22 | 碰撞实验 | [PDF](docs/2026-10-22_碰撞实验/experiment_report.pdf) · [TeX](docs/2026-10-22_碰撞实验/experiment_report.tex) |
| 2026-10-29 | 示波器的使用、声速测定 | [PDF](docs/2026-10-29_示波器的使用+声速测定/experiment_report.pdf) · [TeX](docs/2026-10-29_示波器的使用+声速测定/experiment_report.tex) |
| 2026-11-12 | 弗兰克赫兹实验 | [PDF](docs/2026-11-12_弗兰克赫兹实验/experiment_report.pdf) · [TeX](docs/2026-11-12_弗兰克赫兹实验/experiment_report.tex) |
| 2026-11-19 | 动态法测量材料杨氏模量 | [PDF](docs/2026-11-19_动态法测量材料杨氏模量/experiment_report.pdf) · [TeX](docs/2026-11-19_动态法测量材料杨氏模量/experiment_report.tex) |
| 2026-11-26 | 直流电桥的应用 | [PDF](docs/2026-11-26_直流电桥的应用/experiment_report.pdf) · [TeX](docs/2026-11-26_直流电桥的应用/experiment_report.tex) |
| 2026-12-03 | 光的偏振应用研究 | [PDF](docs/2026-12-03_光的偏振应用研究/experiment_report.pdf) · [TeX](docs/2026-12-03_光的偏振应用研究/experiment_report.tex) |

## 理论力学

恒力矩驱动下单缸柱塞泵的转速波动与关节载荷。[在线仿真](https://physics.67656.fun/) · [报告 PDF](docs/theoretical_mechanics/plunger-pump-report.pdf) · [源文件与数据](docs/theoretical_mechanics/)

## 目录

- `docs/日期_实验名称/`：预习报告、实验报告、讲义、课件及步骤图片。
- `data/raw/labN/`：原始读数的 Markdown 与 CSV 转录。
- `data/processed/labN/`：计算结果、拟合图及结果表。
- `scripts/`：数据处理和绘图脚本。
- `docs/templates/`：预习报告与实验报告的 TeX 模板。
- `.agents/skills/`：本项目的数据整理、分析和报告撰写工作流。

## 使用

安装数据处理依赖：

```bash
python -m pip install -r requirements.txt
```

从仓库根目录运行对应实验脚本，例如：

```bash
python scripts/lab7_bridge.py
python scripts/lab8_polarization.py
```

实验特定参数及数据处理约定见脚本帮助、实验目录说明和[工作流说明](docs/lab-report-workflow.md)。

TeX 报告在各自实验目录中使用 XeLaTeX 编译，需安装源文件指定的中文及西文字体。

文件脱敏映射记录在 [public-mirror-manifest.json](docs/public-mirror-manifest.json) 中。
