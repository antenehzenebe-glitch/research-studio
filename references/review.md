# Review guide: scoped, narrative, scoping, and systematic reviews

Name the review type honestly. A fixed or purposive set of sources is a scoped
narrative review, not a systematic review. Never invent searches, screening
counts, registration, or exhaustive coverage.

## Sections

1. **Title and structured abstract.** Review type, question, evidence boundary
   (for example "eight supplied reports"), main synthesis, main limitation.
2. **Introduction and objective.** The question in PICO-like terms and why
   each outcome needs separate treatment if outcomes differ in meaning.
3. **Methods.** Where the sources came from and how they were selected (or
   that they were supplied), eligibility scope, unit of analysis (report vs
   study; flag reports of the same trial), what was extracted and how,
   outcome definitions, and the synthesis approach. State the contrast rule:
   which comparisons count as evidence for the intervention of interest (only
   arms that differ in that intervention alone) and which are excluded or
   reported separately (combined treatments, factorial cells that do not
   isolate it, observational analyses inside trials). State what was not done:
   no external search, no meta-analysis, no risk-of-bias tool, if true.
4. **Evidence table.** One row per report: ID, design and analysis population,
   intervention and dose schedule, comparator and shared co-interventions,
   follow-up window, outcome and how it was ascertained, effect estimate with
   95% CI as reported, the most decision-relevant limitation, locator.
5. **Results and synthesis.** Organize by outcome, then by the features that
   could explain differences (dose and schedule, comparator, population and
   baseline status, ascertainment, follow-up, design, missing data). Keep apart:
   different outcomes; on-treatment vs post-treatment periods; placebo vs
   active or lower-dose comparators; overall vs subgroup results; randomized
   contrasts vs observational analyses inside trials. Report direction,
   magnitude, and precision; never resolve disagreement by counting
   significant results.
6. **Limitations and unknowns.** Three separate parts: limits of the studies
   (from the per-study appraisal below),
   limits of the review process (boundary, single reviewer, no protocol), and
   limits of the synthesis (heterogeneity, indirectness). List the open
   questions as `U` rows.
7. **Conclusion and research implications.** Within the evidence. No universal
   recommendation; no claim that a dose-response, threshold, mechanism, or
   subgroup effect is established unless the randomized evidence directly
   shows that exact claim. Name the study that would settle the main unknown.
8. **References.** Exactly the sources used.

## Per-study appraisal (do this for every report while extracting)

Record each item that applies, with a locator, as an `O` row; carry the
material ones into the evidence table and limitations:

- Was the outcome of interest primary or secondary? Was the trial powered for it?
- Did the trial stop early, and was the stopping rule prespecified?
- Was the planned sample size reached? Were there baseline imbalances?
- How were missing outcomes handled (complete case, multiple imputation,
  last observation carried forward)? What fraction was missing?
- Was the analysis intention-to-treat, modified, or per-protocol?
- How was the outcome ascertained (diaries, calls, records), and was the
  assessor masked?
- What caveats do the authors themselves state (for example "may be a chance
  finding")? Report them; do not soften or broaden them.

## Check the sources' own numbers

Sources contain errors. For each report, recompute what can be recomputed
from its own data and record mismatches as `D` rows (inputs, formula, result)
with status `conflicted`:

- percentages from counts (n / N);
- a reported p-value against the reported test statistic or CI (a 95% CI that
  excludes the null with p > 0.05 is a mismatch);
- the same number in abstract, text, and tables;
- denominators across text and tables, and arm labels in tables.

Do not correct the source; report both values and say which you used.

## Numbers

- Report effect estimates with CIs as the source gives them, with the
  locator. If a source gives only a p-value, say so.
- Any calculation (absolute difference, rate per person-year) is a `D` row
  with inputs and formula. No pooled estimate unless the task allows a
  meta-analysis.
- Direction words need the numbers behind them. Say two estimates "point the
  same way" only if both point estimates are on the same side of the null;
  otherwise describe each one. An estimate whose CI crosses the null has
  uncertain direction; say so.
- "No statistically significant difference" means the data did not
  distinguish the arms at that precision. Write it that way; never as
  equivalence or "no effect", and give the CI so the reader sees what was
  excluded.

## Calibrate the abstract and conclusion (last pass, every time)

Readers quote the abstract and conclusion, so they must never be stronger
than the results. For each sentence there, find the estimate behind it and
pick the wording its CI allows:

| What the CI shows | Write | Never write |
|---|---|---|
| Excludes the null | "reduced (RR 0.62, 95% CI 0.45 to 0.85)" | "proved", "eliminated" |
| Includes the null and is wide (spans meaningful benefit and harm) | "imprecise; compatible with benefit, no difference, or harm" | "did not reduce", "no effect", "precise" |
| Includes the null and is narrow | "no clear difference; effects larger than X were unlikely" | "no effect" without the bound |
| Mixed across studies | describe each estimate; say the evidence is inconsistent | "the trials show no benefit" |

Describe a study as large, rigorous, or definitive only with the design facts
that justify it (masked, adequately powered, low attrition), and never more
favorably in the abstract than in the body.

## Checklist before delivery

- Review type and boundary are stated in the abstract and methods.
- Every study-specific claim has a source ID and a locator.
- Every report has its per-study appraisal; early stopping, missing-data
  method, and secondary-outcome status are visible where they apply.
- The Methods state the contrast rule, and Results follow it.
- Every direction or agreement statement is checked against the estimates.
- Abstract and conclusion passed the calibration table; none is stronger
  than the results section.
- Harmful or contrary findings are reported as prominently as favorable ones.
- Each disagreement has a candidate explanation tied to a study feature, or is
  marked unexplained.
- The conclusion would survive a reader who checks every citation.
