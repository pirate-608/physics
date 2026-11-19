# Physics Lab Working Agreements

This file contains the working agreements for this physics lab project. The user's latest instructions and confirmed experiment conventions take precedence. Use the current source materials for readings, formulas, units, and experiment-specific exceptions.

## Tailored workflow skills

Use the skill matching the requested stage; see [the workflow index](docs/lab-report-workflow.md) for inputs, outputs, and handoffs. These are project-scoped skills maintained directly in `.agents/skills/`. Keep them in this repository; do not install or synchronize them to a global or personal skills directory.

- [physics-lab-data-intake](.agents/skills/physics-lab-data-intake/SKILL.md): transcribe raw photos, resolve ambiguous readings, and produce Markdown/CSV for review.
- [physics-lab-data-analysis](.agents/skills/physics-lab-data-analysis/SKILL.md): reuse or write scripts for the specified calculations, fits, and uncertainty components.
- [physics-lab-prelab](.agents/skills/physics-lab-prelab/SKILL.md): write the three-part prelab from this experiment's materials and the user's preparation.
- [physics-lab-report](.agents/skills/physics-lab-report/SKILL.md): integrate confirmed results, discussion, and assigned questions into the report's consistent structure.
- [physics-lab-polish](.agents/skills/physics-lab-polish/SKILL.md): apply the two writing skills to the authorized text while preserving calculations and substantive meaning.

When a request covers several stages, use the relevant skills in sequence without asking again to continue already authorized work. Prelab and report writing include polishing and PDF checks as completion steps.

## Consistent report structure

- Outline the complete report before drafting or extending it. Choose an experiment order and use the same names, order, and heading hierarchy throughout the raw data, data processing, error analysis, discussion, and questions.
- Give each experiment an explicit subheading in sections that cover several experiments, especially error analysis. The first experiment needs a heading just as later additions do.
- Integrate added material into the appropriate sections. Revise neighboring headings and paragraphs so the report reads as one document; the order of earlier editing sessions should not determine its structure.
- Within each experiment, present the recorded data, specified formulas and symbol definitions, and required results in a clear sequence. Give each processing method its own wavelength, speed, or other requested final quantities.
- Place comparison tables beside the discussion that interprets them, following the user's requested location. Keep the necessary results in their individual processing sections as well.
- After an addition or rearrangement, review the whole report's headings, paragraph roles, table and figure numbers, references, and transitions. Check consistency across experiments, not just the latest edited block.

## Direct writing and bounded analysis

- The task is to standardize the existing experimental data using the specified processing methods and error analysis. Keep the analysis within that scope. Additional hypotheses, possible confounders, supplementary calculations, and proposed experiments belong in the report only when requested or required by the experiment instructions.
- State the method, calculation, result, and relevant physical meaning directly. In error analysis, briefly explain the main error sources supported by the observations, source materials, or the user's account, and calculate the required uncertainty components.
- Remove repeated protective statements such as “不能反映……”, “不能排除……”, “尚未排除……影响”, and “还需要考虑各种因素”. A catalogue of hypothetical problems adds little to a standard lab report.
- Retain a qualification when it changes the validity or interpretation of a result, an essential method condition, or the reader's ability to use the result correctly. State it once beside the relevant method or quantity. For example, label a reported value as an A-type standard uncertainty where it is introduced.
- Preserve facts, units, technical meaning, attribution, and the original degree of certainty. Strengthen wording through precision, not invented evidence or stronger claims.
- Use clear, natural Chinese with the formality appropriate to a student lab report. Answers to questions should sound like a student answering directly: simple wording, the needed reasoning or proof, and the result. Avoid a lecturer's commentary, empty praise, canned transitions, stacked hedges, and repeated reminders.
- Before delivery, remove sentences whose main purpose is to pre-empt an imagined objection. Keep sentences that supply data, a method, a necessary condition, or an explanation needed for the requested result.
- Style references: `anti-defensive-writing` and `humanizer-zh`. Apply their principles while preserving the requested scope and substantive information.

## Files and source materials

- Original photos, handwritten records, and transcriptions: `data/raw/labN/`.
- Calculated results: `data/processed/labN/`. Reusable processing scripts: `scripts/`.
- Handouts and slides: `docs/日期_实验名称/materials/`. Specified procedure and question screenshots: `steps/` in the same experiment folder.
- Check the source definitions, units, numbering, procedures, formulas, and assigned questions before processing data.
- Preserve original photos and their filenames. Inspect actual paths because filenames may contain invisible characters. Give generated files clear, stable names.
- Preserve the user's edits to existing documents and confirmed data.

## Work in the requested stages

1. **Transcribe for review.** Inspect the photo and relevant instructions, then create concise Markdown and CSV files beside the original. Fill in the readings and explicitly requested transformations for this stage.
2. **Process the confirmed data.** Write a reproducible script using the specified formulas and export the requested result tables and figures. Store calculated results separately from the raw data.
3. **Assemble the report.** Add the results, figures, error analysis, discussion, and assigned answers within the authorized sections.

Follow the scope authorized in the current request. When several stages are requested together, perform them in order. Ask about genuinely ambiguous readings or method choices that the materials cannot resolve; proceed with ordinary choices and previously authorized work.

## Transcribing raw data

- Organize Markdown tables by experiment. Put units in headers and briefly define the necessary symbols, measurement methods, and subsequent formulas. Dates and signatures are normally omitted from the transcription.
- Make CSV files easy to parse: one record per row, one variable per column, one header row, and units in field names. Use fields such as `experiment` or `method` and `trial` or `index` when combining parts. Leave missing or inapplicable fields empty rather than substituting zero.
- Preserve recorded decimal places, significant figures, repetitions, ratio order, meaningful signs, and the final corrected readings. Apply a user-specified sign or value transformation only to the experiment for which it was requested.
- Resolve unclear readings by inspecting the image again. Mark remaining ambiguity for review; retain the observation rather than adjusting it to a theoretical expectation.
- Distinguish peak values, peak-to-peak values, time differences, and periods. Identify cursor measurements as cursor measurements. Unrecorded automatic readings, figures, and phase information stay unfilled.
- Verify each row against the photo and check Markdown/CSV agreement on counts, values, units, precision, and blanks.

## Calculation and fitting

- Use the formulas supplied by the user, handout, or specified screenshots. Resolve conflicting labels or conventions using the actual measured quantities and procedure. Confirm the sampling interval when it determines a conversion factor.
- Convert units before calculating. Retain full precision internally and round for display. Generate or synchronize values in result tables, figures, Markdown, and TeX from the same calculation.
- Apply the requested averaging, successive-difference, or least-squares method. State which readings enter each calculation. Distinguish averaging within a group from averaging across groups.
- Use Chinese figure labels, units on axes and coefficients, and a fitted equation and R² on regression plots. Retain the intercept in an ordinary linear fit unless the procedure or user specifies otherwise.
- Calculate the uncertainty components requested by the handout, teacher, or user, using the confirmed instrument tolerances, distributions, and propagation formulas. Use the symbols needed for these calculations and define them clearly. Leave unspecified parameters unfilled.
- Handle outliers according to a confirmed criterion or the user's instruction. Keep the raw records, briefly identify excluded points, and recompute affected means, fits, and R². Use the stated criterion as the exclusion rationale.
- When a reading might be another value, present the alternative as a conditional comparison until confirmed; retain the recorded value in the main results.
- Investigate anomalous results by checking units, signs, scale, and measurement sequence. Where a small denominator magnifies a relative difference, interpret it alongside the absolute difference.
- Match verification to the change: an independent calculation, matrix least-squares solution, or unit check may be appropriate. Simple prose and formatting edits need no additional tests.

## Report formats and notation

- Prelab template: `docs/templates/prelab-template.tex`. Formal report template: `docs/templates/experiment_report.tex`; use completed reports as style references.
- Prelabs normally contain three parts: 实验综述、实验重点、实验难点. Integrate the user's understanding into those parts. Add a separate reflection, long derivation, or extra section only when requested. Include the experimental parts the user has authorized.
- Keep enough substance to show preparation, with ordered lists for the key points and difficulties.
- Experiments under one theme across two weeks may share a cover dated to the first experiment. Reuse confirmed name, ID, class, teacher, and desk information; leave unknown fields blank. Identify each experiment's desk when they differ.
- Formal reports follow the template: 1 预习报告; 2 原始数据; 3 结果与分析, with 3.1 数据处理与结果, 3.2 误差分析, and 3.3 实验探讨; 4 思考题. Apply the same experiment grouping within these sections.
- Follow the template's discussion length and answer the questions in the specified screenshots or handout. State a short conclusion supported by the results.
- Under each formula, identify each quantity and its units concisely. Reuse established symbols and definitions. Show the requested numerical results with the corresponding method.
- Keep error analysis tied to the actual data and reported observations. Distinguish an observed issue from its proposed explanation, and match conclusions to the measured deviations and fit quality.
- Preserve user-shortened answers and other confirmed text unless the current editing request covers them.

## Delivery and checks

- Keep TeX sources and PDFs in the experiment folder, with project-relative image references. Preserve the template's fonts, cover, spacing, and table style; use readable layouts rather than smaller text to fit pages.
- After PDF export, inspect the compilation log and visually review the affected pages for formula overflow, clipped tables, isolated headings, awkward page breaks, and figure captions.
- Deliver concise status information and links to the actual files. Describe completed stages accurately.
- Follow the available tool, skill, and permission requirements. Discover and verify current runtime paths before using them. Process local files locally.
