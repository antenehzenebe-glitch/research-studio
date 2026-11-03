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

## Companion tables

- **Alignment table:** aim, hypothesis, estimand, outcome, analysis, decision
  rule, one row per aim. Every cell consistent with the text.
- **Sample-size worksheet** as above.

## Checklist before delivery

- The gap is stated as an inference with its supporting `O` rows.
- The model fits the outcome and the estimand.
- No numeric input is presented as known unless a source gives it.
- Every resource, approval, and date is either supplied or marked `U`.
