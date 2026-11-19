# 现有脚本与实验约定

路径均相对 `本项目` 仓库根目录。按当前实验只读相关项；运行前检查脚本当前参数和默认值。本表记录已有实现，过去的排除点、允差和采样方式只适用于对应实验。

| 实验 | 现有脚本 | 复用时重点核对 |
| --- | --- | --- |
| 三棱镜顶角 | `scripts/lab1_apex_angle.py` | 双读数窗、角度跨周、重复组及指定不确定度 |
| 光栅衍射 | `scripts/lab1_grating.py` | 正负级次、读数窗、单双黄线定义；严格沿用步骤截图中的衍射角公式 |
| 光电效应 | `scripts/lab2_photoelectric.py` | 五次斜率平均与最小二乘的区别；使用讲义频率表；默认保留全部波长，正式版曾排除 365 nm |
| 碰撞与空气阻力 | `scripts/lab3_collision.py` | 对碰速度方向、质量和速度转 SI；空气阻力拟合默认排除第 5 组 |
| 示波器 | `scripts/lab4_oscilloscope.py` | 李萨如频率比顺序及取平均；二极管为半个输入峰峰值减输出峰值；相位差由时间差与周期求得 |
| 声速 | `scripts/lab4_sound.py` | 驻波法、相位法各做逐差和最小二乘；相位记录步长决定 λ 与 λ/2；四组结果分别报告 |

## 常用调用与限制

以下从仓库根目录执行；使用实际可用的项目 Python 环境。先阅读相关脚本，尤其是会同时生成报告片段的脚本，确认输出路径处于本次任务范围。

```powershell
.venv/Scripts/python.exe scripts/lab2_photoelectric.py --exclude 365
.venv/Scripts/python.exe scripts/lab3_collision.py --exclude-air 5
.venv/Scripts/python.exe scripts/lab4_sound.py --phase-step full
```

- 光电效应的 `--exclude` 排除整个波长列，两套方法一起重算；省略该参数保留全部波长。该实验的 3% 允差及传播方式以当前用户约定为准，不能套到其他实验。
- 碰撞脚本的 `--exclude-air` 后不跟编号时，保留全部空气阻力组作为对照。动量保留方向；初始总动量较小和单项记录疑误应分别判断。候选读数不直接覆盖原值。
- 声速的 `--phase-step full` 对应同斜率直线到下一条同斜率直线，间距 λ；`half` 对应正负斜率交替，间距 λ/2。当前实验已确认前一种。实际超声频率和前一周的未知信号频率是不同条件。
- 声速的 `--frequency-uncertainty-hz` 仅在本次有实际给定值时设置；思考题假设的频率不确定度不能自动带入正式结果。
- 复用 `scripts/utils/` 和既有结果导出方式；新实验参考 `scripts/template_analysis.py`，按实际数据结构实现。科学计算依赖见仓库 `requirements.txt`。
