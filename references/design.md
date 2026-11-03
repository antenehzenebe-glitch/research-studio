# Design guide: studies, experiments, analysis plans, system designs

A design is a plan another team could execute and a reviewer could falsify.
Write it so each choice shows its reason (`O` rows) and its cost (`U` rows and
limitations).

## Sections (rename freely; cover the content)

1. **Question and boundary.** The question as given, intended use, what is in
   and out of scope, and what the supplied evidence does and does not
   establish. List sources examined and what was not examined.
2. **Specification.** For causal questions, a target-trial table: eligibility,
   treatment strategies, assignment, time zero, follow-up, outcome, causal
   contrast, analysis. Then the primary estimand in five parts: population,
   treatment conditions, endpoint (with time horizon), handling of each
   intercurrent event (discontinuation, switching, death, loss to follow-up;
   name the strategy, for example treatment-policy, while-on-treatment,
   composite, hypothetical), and the population-level summary (absolute and
   relative). Keep a treatment-policy analogue distinct from a per-protocol
   contrast. For non-causal designs (prediction, descriptive, system design),
   state the objective, unit of analysis, and success criteria instead.
3. **Data and measurement.** Each variable: source and provenance, definition
   or code list, look-back window, timing relative to time zero, units and
   thresholds, known measurement error. Separate what must be learned in a
   feasibility step from what is assumed. Do not assume access to data,
   settings, or linkages the premises do not list.
4. **Bias and control matrix.** One row per material mechanism: confounding
   (measured, unmeasured, by indication), selection and time-related bias
   (immortal time, prevalent users, depletion of susceptibles, informative
   censoring), measurement (outcome misclassification, differential testing or
   surveillance), missing data. Columns: mechanism, affected element, planned
   diagnostic or mitigation, residual limitation. No method is proof that bias
   is gone: propensity scores, imputation, high-dimensional adjustment, and
   negative controls each leave something, so say what.
5. **Analysis plan.** Primary analysis with model, covariates, and effect
   measures (absolute and relative, with CIs); positivity and balance checks
   with thresholds; censoring and competing events; missing-data assumption
   (MCAR, MAR, MNAR) with primary and sensitivity handling; uncertainty
   (bootstrap, robust SEs). Secondary, subgroup, and sensitivity analyses named
   in advance, with multiplicity handling (a hierarchy, a correction, or an
   explicit "exploratory" label). Never invent an expected effect, event rate,
   sample size, or power; give the plan for obtaining the inputs.
6. **Validation, falsification, decision rules.** Cohort-flow and data-quality
   checks; outcome and phenotype validation (for example blinded chart review
   of a sample of events and non-events, with target PPV or sensitivity stated
   as a decision rule); negative-control outcomes or exposures where a credible
   one exists; replication of a known source result as a positive control. Then
   explicit criteria for each branch: proceed, redesign, narrow to an
   associational claim, or stop because the data cannot answer the question.
   Keep validation you plan separate from validation a source reported.
7. **Execution and reproducibility.** Staged work packages with inputs,
   outputs, required expertise, and a stop/go point each. Frozen, versioned
   protocol and analysis plan before outcome data are seen; code and code-list
   version control; logging; a clean rerun from raw extract to tables;
   dependencies and recovery if a step fails. Separate resources to secure from
   resources available.
8. **Ethics, governance, reporting.** Required reviews (ethics board, privacy
   or data-use agreements, data protection), consent or waiver to be
   requested (never stated as granted), data minimization and access control,
   the reporting guideline that applies ([reporting.md](reporting.md)), and
   the limits on causal interpretation, transportability, and clinical use.
9. **References and ledger.** Only sources actually read; ledger reconciles.

## System, privacy, and consent designs

Use the same skeleton with these substitutions: question becomes the problem
and threat model; specification becomes requirements (numbered, testable,
each with its rationale row); bias matrix becomes a hazard or failure-mode
table (cause, effect, control, residual risk); analysis becomes how each
requirement will be tested; decision rules become the open decisions for the
owner, each with options and a recommendation. Mark every requirement as
planned until built and tested.

## Checklist before delivery

- The question is the one asked; any narrowing is stated and justified.
- Every design choice links to a reason; every reason is an `O` or a labeled
  `Assumption:`.
- No number in the plan that the evidence did not supply, except labeled
  scenarios.
- Each bias row has a residual limitation that is not "none".
- Stop/go criteria are concrete enough that two people would agree on the call.
- Nothing planned reads as done; no approval or resource is implied.
