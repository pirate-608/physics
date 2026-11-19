# 本项目的大物报告工作流

这些技能专用于本仓库的重复实验任务，沿用 [AGENTS.md](../AGENTS.md)、现有模板、数据目录和脚本。按本轮要求选择阶段；一次要求多个阶段时连续完成，遇到影响计算的真实疑点再核对。

```mermaid
flowchart LR
    P[预习报告] --> R[实验报告]
    I[原始数据识别整理] --> A[数据处理分析] --> R
    P --> W[报告润色]
    R --> W
```

| 技能 | 使用时机 | 输入 | 交付 |
| --- | --- | --- | --- |
| [physics-lab-data-intake](../.agents/skills/physics-lab-data-intake/SKILL.md) | 识别、整理或核对原始记录 | 原图、字段说明、步骤 | 原图同目录的 Markdown、CSV；必要疑点 |
| [physics-lab-data-analysis](../.agents/skills/physics-lab-data-analysis/SKILL.md) | 补计算列、拟合、核验、计算所需不确定度 | 确认数据、指定公式、仪器参数 | Python 脚本、结果表、中文图及复现命令 |
| [physics-lab-prelab](../.agents/skills/physics-lab-prelab/SKILL.md) | 实验前写或补预习报告 | 本次资料、预习心得、授权范围 | 三部分预习报告 TeX、PDF |
| [physics-lab-report](../.agents/skills/physics-lab-report/SKILL.md) | 写正式报告或续写指定章节 | 处理结果、资料、实际观察、指定题目 | 结构统一的实验报告 TeX、PDF |
| [physics-lab-polish](../.agents/skills/physics-lab-polish/SKILL.md) | 润色已有文本；也是两种报告的完稿步骤 | 报告原稿、允许修改的范围 | 保留事实和计算、表达简洁自然的报告 |

## 阶段如何交接

- “先整理图片”完成识别阶段，等待核对。模糊读数按具体位置与候选值询问，不用理论值代填。
- “已核对，开始处理”进入数据处理。结果按测量方法和处理方法分别列齐，指定的四组结果就各列四组。
- “处理数据并写报告”按顺序连续完成。原始记录、计算结果和报告分开保存，数值来自同一套计算。
- “写到 3.3 之前”按章节范围交付；“润色这一段”只处理这段。多个实验追加内容时，整合相应章节和标题。
- 润色调用现有 `anti-defensive-writing` 和 `humanizer-zh`，计算和结论强度保持一致。

## 调用示例

```text
使用 $physics-lab-data-intake 整理 data/raw/labN/ 的原图，先给我核对。
使用 $physics-lab-data-analysis 按 steps 中的公式处理确认数据，生成结果和拟合图。
使用 $physics-lab-prelab 根据本次 materials 和我的预习理解编写预习报告。
使用 $physics-lab-report 把处理结果写入报告，补齐指定探讨和思考题。
使用 $physics-lab-polish 润色这份报告，清理结构和冗余分析，保留数据与公式。
```

五个技能直接保存在本项目的 `.agents/skills/`，作为项目级技能使用和维护，不安装到全局或个人技能目录。调用名称保持不变。模板仍以 `docs/templates/` 为准，技能不复制模板。
