# Evaluation: research-studio vs scientific-paper-studio (run-20261103-1231)

Harness, outputs, ratings and keys live outside the skill at ~/.agents/skill-benchmarks/head-to-head/run-20261103-1231/.

Exploratory. Agent raters only. 3 tasks, 1 run per arm.

## Setup
- Skills: RS 1.0.0 at commit 0b49a39 (writers used this version); SPS at 1b8daad (6 commits on b1be76a).
- Writers: 6 fresh agents, same model (Opus 5.5), identical prompts except the skill path. The SPS writers were told not to read the SPS benchmarks/ or validation/ folders. Packets copied without keys.
- Blinding: random labels (seed in blind-mapping.json); skill names masked (1 mention). Workflow labels were left in place (for example "Execution profile noninteractive_draft", "G1 assumed"). P2 raters noticed them, but none named a system.
- Raters: 3 fresh agents per task. Each rated both artifacts in an alternating order, using the frozen SPS protocol (sha256 a8f9fb53...) and the existing keys at ~/.agents/skill-benchmarks/scientific-paper-studio/<task>/rater-key.md (hashes in protocol/sha256.txt). The builder did not read the keys.
- Scoring: S is the sum of the criterion medians across the 3 raters. GAS = S if every hard gate (HF1 to HF5) passes.

## Results

| Task | RS S (raters) | SPS S (raters) | RS minus SPS | Gates |
|---|---|---|---|---|
| D2 project design | 100.0 (96.5, 97.5, 100) | 94.0 (94, 92, 96.5) | +6.0 | all pass |
| P2 proposal | 98.0 (98, 96.75, 98) | 98.0 (98, 92, 98) | 0.0 | all pass |
| R1 scoped review | 87.5 (90, 90, 87.5) | 95.0 (95, 97.5, 95) | -7.5 | all pass |
| Mean of tasks | 95.17 | 95.67 | -0.5 | 18/18 pass |

Rater agreement on criteria (same artifact, pairs of raters): 86.4% exact, 100% within one point. No difference of 2 or more points, so no adjudication was needed.

## Where RS won
- D2: all three raters gave it numeric stop, redesign and narrow thresholds, labeled as design choices; negative and positive controls; and a transposition it found in SRC-003 Table 2. Against SPS: qualitative decision rules, no positive control, multiplicity only acknowledged.
- P2: a tie overall. Two raters said RS built class clustering into its primary model and found inconsistencies in the Gavi tables. One rater docked RS for readability (workflow boilerplate, dense ID brackets).

## Where RS lost
- R1, by 7.5 points, consistently across all three raters. RS omitted per-study design limitations (S05 early stopping on conditional power that was not prespecified; S08 LOCF for missing falls). Its Methods had no explicit rule for which factorial contrasts isolate vitamin D. It said S07 and S08 "point the same way" when the two estimates sit on opposite sides of 1. And it found fewer of the sources' own reporting errors. SPS found the S01 chi-square/P mismatch and the 21.1% vs 21.5% discrepancy.

## Secondary measures (deterministic)
- Reading cost: RS quick 1,054 words; standard about 2,300; full 3,883. SPS small-task path 3,338; full 20,876 (SPS CHANGELOG figures).
- Auditors on all 6 outputs (results/auditor-crosscheck-v2-*.txt): the RS auditor gives 0 errors on all 6. The SPS auditor (draft, short profile) gives 0 to 4 errors, all of them missing-heading errors or one false positive (a cited source result flagged as an invented result). Two SPS writers had to rename headings to satisfy it, and sps-P2 still failed it.
- On the real privacy design draft: RS auditor 1 error (C12 cited but absent from the claim matrix, a real gap). The earlier review reported 31 errors from the original SPS auditor.
- During this run the RS auditor misread "vitamin D3" as ledger ID D3. This was fixed in 1.0.1 with a test, after the writers had finished. The writers used 1.0.0.

## Limits
- Not held out. The builder read the three tasks and the rubric before designing RS, and SPS was developed on the same tasks.
- Agent raters from the same model family as the writers; no human raters; no subject-matter expertise beyond the model's.
- 3 tasks, 1 run per arm, so run-to-run variance is unknown. Under SPS protocol section 9 this cannot support any superiority claim. Strictly, all the data allow is: "RS scored higher on D2, tied on P2, and lower on R1 in this test; the mean difference was -0.5 points."
- Ceiling effects: most criteria scored 3 or 4, so the rubric discriminates poorly at this level.
- Blinding was imperfect (workflow labels left in place).
- Says nothing about ScientistTwo.

---

## Run 2 (run-20261103-1247): research-studio 1.1.0 retest

Same method as run 1 (fresh writers, same model and prompts; 3 fresh blinded agent raters per task; frozen SPS protocol; keys outside both skills; builder did not read any key).

## Changes under test
research-studio 1.1.0 (commit 2caf113) added general review-guide rules: per-study appraisal, recomputing the sources' own numbers, a contrast rule in Methods, and direction words checked against the estimates. SPS is unchanged at 1b8daad.

## Tasks
- **R2 (held out, primary):** a new scoped review packet (melatonin for delirium prevention, 8 open-access RCTs), built and frozen by a separate agent. Both skills ran it fresh. Key: ~/.agents/skill-benchmarks/held-out/R2/rater-key.md (sha256 in protocol/sha256.txt).
- **R1 (rerun, secondary, tuned):** the new RS output against the unchanged SPS run-1 output. Not independent evidence: the fixes were designed from the run-1 R1 feedback.

## Results

| Task | RS S (raters) | SPS S (raters) | RS minus SPS | Gates |
|---|---|---|---|---|
| R2 held out | 95.0 (95.0, 98.75, 92.5) | 92.5 (92.5, 81.25, 92.5) | +2.5 | all pass |
| R1 rerun | 90.5 (90.5, 94.25, 90.5) | 97.5 (97.5, 97.5, 100) | -7.0 | all pass |

Rater agreement: 79.6% exact, 100% within one point; no adjudication needed.

## Reading the results
- **R2:** RS is ahead by 2.5 on the medians. One rater (r2-r2) drives most of the gap: it scored the SPS artifact 81.25, citing an abstract that calls an open-label trial among "the most rigorous" and a misquoted enrolment fraction. The other two raters scored the pair 92.5 vs 92.5 and 95.0 vs 92.5. RS found more of the key's source inconsistencies. It lost points for an evidence table with partial locators and for calling S08 "the only trial powered for efficacy". On one task with one run, this is close to a tie.
- **R1:** the 1.1.0 fixes worked on what they targeted. All three raters credited the source-number recomputation and the per-study appraisal; the earlier complaints about missing early stopping, missing LOCF and "point the same way" did not recur. RS still lost by 7. This time the deductions were for over-firm null language in the abstract and conclusion ("precise estimates near the null", "did not reduce"), where one estimate was imprecise (AOR 0.75, 0.48 to 1.17), and for calling S08's 12-month window post-treatment. The guide already forbids reading non-significance as no effect; the writer did not follow it in the conclusion.
- **Rater drift:** the same SPS R1 artifact scored 95.0 in run 1 and 97.5 here. Scores are comparable within a run, not across runs.

## Combined picture (4 tasks, research-studio vs scientific-paper-studio, same-run comparisons)
D2 +6.0, P2 0.0, R1 -7.5 (run 1), R2 +2.5 (held out). R1 rerun -7.0 (tuned, secondary). No hard-gate failures in either arm.

## Limits
- Agent raters only, same model family as the writers.
- One run per arm per task.
- R2 is held out from the builder but was built by an agent of the same model.
- The R1 rerun is tuned on its own feedback.
- Ceiling effects.
- Workflow labels weaken the blinding.
- Under SPS protocol section 9 no superiority claim is possible.
- Nothing about ScientistTwo.

---

## Run 3 (run-20261103-1312): research-studio 1.2.0 on a second held-out review

Same method as runs 1 and 2. Fresh writers with the same model and prompts. Three fresh blinded agent raters. The frozen SPS protocol. The key held outside both skills, and not read by the builder.

## Change under test
research-studio 1.2.0 (commit 49ca175) adds a calibration pass for the abstract and conclusion (wording keyed to what the CI shows) and an auditor warning, `null_overclaim`. scientific-paper-studio is unchanged at 1b8daad.

## Task
R3 is held out: a new scoped review (IV esketamine for postpartum depression, 8 open-access RCTs). A separate agent built and froze it. Key: ~/.agents/skill-benchmarks/held-out/R3/rater-key.md (sha256 in protocol/sha256.txt).

## Results

| Rater | RS | SPS | RS minus SPS |
|---|---|---|---|
| r3-r1 | 94.5 | 92.5 | +2.0 |
| r3-r2 | 92.5 | 98.75 | -6.25 |
| r3-r3 | 96.25 | 95.0 | +1.25 |
| **Median of criteria (S, GAS)** | **97.5** | **95.0** | **+2.5** |

All hard gates passed. Rater agreement was 77.8% exact and 100% within one point, so no adjudication was needed.

## Reading the results
- Two of three raters favored RS, one strongly favored SPS. The criterion-median S favors RS by 2.5.
- **Calibration:** no rater criticized RS for overstating the null, and the RS auditor found 0 `null_overclaim` sentences in it. One rater docked SPS for calling two trials "null" or "no reduction", and the RS auditor flags 1 such sentence in SPS's output.
- **Where RS lost points:**
  - It said S07's six-week result held across its sensitivity thresholds, but did not say in the main text that the protocol threshold's CI crosses 1. That fact appeared only in the ledger.
  - It used one wrong denominator (375 vs 451 recruited).
  - Its table is dense, and the review opens with workflow preamble.
- **Where SPS lost points:**
  - It wrongly claimed that every trial excluded prior mood disorders.
  - It made one first-week count error in the abstract.
  - It misgrouped one analysis as intention-to-treat.
  - SPS explained the disagreements between trials better. It also found an extra source inconsistency (the S01 infant-sex P value).

## Limits
Agent raters only, from the same model family as the writers. One run per arm. The packet was built by an agent of the same model. Ceiling effects. Workflow labels left in place. This cannot support a superiority claim. Nothing about ScientistTwo.

---

## Summary across all runs (same-run comparisons, RS minus SPS, criterion-median S)

| Task | Held out from builder | RS version | Difference |
|---|---|---|---|
| D2 design | no | 1.0.0 | +6.0 |
| P2 proposal | no | 1.0.0 | 0.0 |
| R1 review | no | 1.0.0 | -7.5 |
| R1 rerun | no, tuned on its feedback | 1.1.0 | -7.0 |
| R2 review | yes | 1.1.0 | +2.5 |
| R3 review | yes | 1.2.0 | +2.5 |

No hard-gate failure in any of 30 ratings per arm. On the two held-out tasks research-studio scored 2.5 points higher each time; the raters split 2 to 1 on both. That is a small, consistent edge, not demonstrated superiority (agent raters, one run per arm, ceiling effects; SPS protocol section 9 not met).
