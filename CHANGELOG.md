# Changelog

## 1.0.1 (2026-11-03)

- Auditor: a token whose digit width differs from every ledger ID with that
  prefix is not treated as an ID ("vitamin D3" vs D01). Found in the
  head-to-head; test added (38 tests).
- EVALUATION.md: blinded head-to-head against scientific-paper-studio on D2,
  R1 and P2. RS +6.0 on D2, tied on P2, -7.5 on R1; mean -0.5. Exploratory,
  agent raters, not held out.

## 1.0.0 (2026-11-03)

First build, from the approved DESIGN.md.

- SKILL.md (134 lines, 1,054 words) with three sizes: quick, standard, full.
- One vocabulary (`references/ledger.md`): kinds O/I/U/D, four statuses, check
  results pass/fail/not_run. One gate system: G1 Scope, G2 Evidence, G3 Release.
- Guides: design, review, proposal, critique, reporting.
- `scripts/audit.py`: errors for integrity defects only; disclosed unknowns
  counted; headings never errors; reads benchmark-style and evidence_id-style
  ledgers; refuses to overwrite its output. 37 tests in `scripts/test_audit.py`,
  including a one-vocabulary test and reading-cost limits.
- Reading cost: quick 1,054 words; standard (SKILL + ledger + largest guide)
  2,305; full 3,883.
- Auditor on the real privacy design draft: 1 error (C12 cited but absent from
  the claim matrix; a real traceability gap), 0 errors for its disclosed
  unknowns. On SPS D2 run-02: 0 errors, 0 warnings.
