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
