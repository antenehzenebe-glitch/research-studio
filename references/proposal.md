# Proposal guide: research proposals, aims pages, grant applications

A proposal argues that a question is worth answering and that this plan can
answer it. The reviewer's test: is the gap real, is the design able to
falsify the hypothesis, and is anything promised that is not in hand?

## Sections

1. **Background, gap, significance.** What the supplied evidence shows (`O`),
   then the gap as an inference (`I`): which exact population, intervention,
   comparator, outcome, or time point the sources do not directly test. Include
   null or contrary findings. Bound any novelty claim to the sources examined.
2. **Objective and hypothesis.** One primary objective. A directional,
   falsifiable hypothesis written as a hypothesis, not an expected result. At
   least one plausible alternative explanation and the result that would fail
   to support the hypothesis.
3. **Population and recruitment.** Target vs accessible population,
   eligibility, setting, recruitment unit and route, applicability limits.
   Recruitment and retention rates stay `U` unless supplied.
4. **Intervention and comparator.** Dose (frequency, intensity, duration),
   progression rule, intensity monitoring, adherence and fidelity measures,
   co-interventions allowed, contamination risk, symptom or adverse-event
   monitoring with a stopping or modification rule. What the comparator
   controls for (attention, time, expectation) and what it does not.
5. **Primary outcome and estimand.** Exactly one primary outcome with
   instrument, timing window, assessor, and direction of benefit. Estimand in
   five parts (population, treatment conditions, endpoint, intercurrent-event
   strategies, summary measure). Secondary and safety outcomes clearly below it.
6. **Bias control.** Sequence generation, allocation concealment, who is and
   is not masked (participants in behavioral trials usually cannot be),
   assessor masking and how it is checked, adherence, attrition, co-
   interventions, selective reporting (registration and a frozen analysis plan
   before unblinding).
7. **Analysis plan.** Analysis population, unit, primary model matched to the
   outcome and estimand (for a continuous outcome with baseline, usually
   ANCOVA or a mixed model), covariates fixed in advance, effect estimate with
   95% CI, assumption checks, missing-data assumption with primary and
   sensitivity handling (no last-observation-carried-forward by default),
   multiplicity, protocol deviations.
8. **Sample size.** A worksheet table: input, value or `not_yet_determined`,
   type (sourced with locator, assumed, unknown), and how to resolve it. Show
   the formula (for ANCOVA, the two-sample n multiplied by 1 - rho^2) or a
   simulation plan. Scenario calculations only if actually computed, labeled as
   assumption-based, with a sensitivity range. Never borrow another trial's
   sample size or claim 80% power by convention.
9. **Feasibility, ethics, governance, risk.** Proposed safeguards vs
   completed approvals (none unless supplied). Consent process, ethics review
   status, safety monitoring, data management, dependencies, and a fallback
   for slow recruitment or poor attendance that does not rely on invented
   resources or dates.
10. **Limitations, coverage, references.** Number of sources examined,
    indirectness, what was not searched.

## Hypotheses and power

- The lead hypothesis rests on an adequately powered primary test. Never on a
  secondary or exploratory test the sample cannot power; if that is the only
  test, call the hypothesis exploratory.
- **Power worksheet as `D` rows.** One row per input (effect size, SD,
  correlation, ICC and cluster size, attrition, alpha, power), each with a
  source and locator or an `Assumption:` label; then the formula and result.
  An input with neither is `not_yet_determined`.

## Preliminary data

A separate section: what was done, by whom, n, the result with its CI, and
where it is recorded. Work not yet done is not preliminary data.

## Animal and gnotobiotic work

- ARRIVE for reporting (name it; check items against the published
  checklist). IACUC or local animal-ethics protocol status as supplied, or `U`.
- Sex as a biological variable: both sexes, or the reason for one.
- Clustering: mice share cages and, in gnotobiotic work, donor microbiota.
  When treatment is assigned by cage or donor, that is the unit of analysis,
  and power counts cages or donors, not only mice.
- Randomization, masked outcome assessment, and exclusion rules set in advance.

## Omics and biomarker aims

- Lock the model (features, preprocessing, thresholds) before the validation
  data are touched.
- External validation in an independent cohort; cross-validation is internal.
- TRIPOD for prediction models (name it; check against the published checklist).
- Multiplicity across features: false discovery rate or a stated hierarchy;
  label discovery as discovery.

## Human subjects

- Consent: process, who consents, capacity and minors where relevant.
- Specimens and sequence data: storage, access, de-identification, sharing
  (controlled access for genomic or microbiome sequences), and what consent
  covers.
- Medication changes: who may change doses, the thresholds that trigger
  contact or stopping, and who is told. A named accountable clinician owns
  every change; the proposal states the rule, it does not dose anyone.

## Companion tables

- **Alignment table:** aim, hypothesis, estimand, outcome, analysis, decision
  rule, one row per aim. Every cell consistent with the text.
- **Sample-size worksheet** as above.
- **One-pager vs full proposal.** When both exist, check that aims, primary
  outcome, instruments, numbers (n, power, effect sizes, durations), and status
  match. Record each mismatch as a `D` row with status `conflicted` until fixed.

## Checklist before delivery

- The gap is stated as an inference with its supporting `O` rows.
- The model fits the outcome and the estimand.
- No numeric input is presented as known unless a source gives it.
- Every resource, approval, and date is either supplied or marked `U`.
- The lead hypothesis has a powered primary test; every power input is sourced
  or labeled `Assumption:`.
- Animal, omics, and human-subjects items covered where they apply; the
  one-pager matches the full proposal.
