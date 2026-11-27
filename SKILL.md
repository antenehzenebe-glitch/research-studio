---
name: research-studio
description: >-
  Write or critique study and project designs (protocols, design notes,
  privacy or consent designs, analysis plans), scoped literature reviews, and
  research proposals or grant aims where every material claim must be traced to
  a source and labeled observed, inferred, unknown, or derived. Includes a
  claim ledger and an auditor that rewards disclosed unknowns. Use when the
  user wants a design, review, or proposal with traced evidence, a claim audit
  of such a document, or a critique of one. Not for clinical narrative prose
  (write-clinical-reviews), textbook or board-style chapters (CMSM chapter
  skill), choosing a research idea (scientific-problem-selection), or general
  copyediting.
---

# Research Studio

Write research designs, reviews, and proposals that a careful reader can
check. The rule underneath everything: **say what is known, what is inferred,
what is unknown, and what is only planned, and never blur them.** An honest
unknown is a strength; a confident guess is a defect.

This skill helps plan and write. It does not run studies, grant approvals, or
replace statistical, ethics, regulatory, or clinical review.

## 1. Pick the size (one line, then go)

| Size | Use for | Read | Ledger | Auditor |
|---|---|---|---|---|
| `quick` | One page, a focused critique, an aims paragraph | This file only | Inline tags `[O: S1 §2]`, `[I]`, `[U: reason]`, `[D: inputs]` | Optional |
| `standard` | Design note, aims page, short review, up to ~10 pages | This file + one guide + [ledger.md](references/ledger.md) | CSV | Once, before delivery |
| `full` | Protocol, full review, full proposal | Above + [critique.md](references/critique.md) + [reporting.md](references/reporting.md) | CSV | After draft and after revision |

Guides: [design.md](references/design.md) (studies, experiments, analysis
plans, privacy/consent and system designs), [review.md](references/review.md)
(scoped, narrative, scoping, or systematic reviews), [proposal.md](references/proposal.md)
(proposals, aims, grants). Read only the one you need. When in doubt, pick the
smaller size; move up if the work grows.

**Narrative or mechanistic review:** grade every mechanism and clinical claim
(`H-RCT` to `in-silico`), keep each causal arrow sourced, and finish with the
currency pass ([review.md](references/review.md)). **Linked Obsidian notes:**
one ledger per hub note or one shared ledger with a `note` column
([ledger.md](references/ledger.md)).

## 2. The vocabulary (the only one)

Defined in full in [ledger.md](references/ledger.md). In short:

- **Kinds:** `O` observed in a named source at a locator; `I` inference,
  including every design choice; `U` unknown, with why and what would resolve
  it; `D` derivation, with inputs and formula. Planned work is an `I` whose
  statement starts `Planned:`.
- **Statuses:** `supported`, `partially_supported`, `conflicted`, `unresolved`.
  There is no "unsupported": cut the claim or turn it into a `U`.
- **Check results:** `pass`, `fail`, `not_run`.

If a task supplies its own columns or labels, use the task's and map them here
in one sentence.

## 3. Gates (the only gate system)

- **G1 Scope.** Question, boundary, deliverables, audience. Agreed by the user,
  or assumed and stated in an `Assumptions` line at the top. Ask at most three
  questions, once, and only when the answer would change the design.
- **G2 Evidence.** Every material claim in the text has a ledger row or inline
  tag; the ledger reconciles with the text; the auditor shows no errors.
- **G3 Release.** A named human approves a presented version. Show the file
  name, date, and a SHA-256 you computed with a tool; the human only says yes.
  Without G3 the document's first line is `DRAFT (not approved)`. Missing G3
  never blocks drafting.

**High-stakes flag** (clinical use, safety, real people's data or privacy):
put "Needs review by an accountable expert before use" under the title. It is
a label, not a gate.

## 4. Workflow

1. **Frame.** Restate the question as the user gave it. Do not swap in an
   easier one. If it cannot be answered with the available evidence or design,
   say so and name the blocking unknowns.
2. **Inventory.** List what you were given (sources, data, premises) and what
   you were not. A premise is not an observation. A resource not listed is not
   available.
3. **Read and extract.** Pull `O` rows with exact locators (section, table,
   figure, paragraph). Keep each finding tied to its own population, design,
   comparator, outcome, and time window. Record numbers with units and CIs.
   Recompute what each source's own data allow (percentages, p vs CI, text vs
   tables); record mismatches as `D` rows with status `conflicted`. Note each
   study's design weaknesses (early stopping, missing-data method, primary or
   secondary outcome, authors' own caveats) as you go. Every article pulled in
   goes into Zotero, the citation authority ([ledger.md](references/ledger.md)).
4. **Reason.** Write `I` rows that link to the `O` rows they rest on. Write
   `U` rows for every gap that matters, with the work that would close it.
5. **Draft from the ledger,** answer first. Tables where the reader compares
   things. Every number in the text traces to an `O` or `D`.
6. **Critique once** against the guide's checklist (and
   [critique.md](references/critique.md) for `full`). Fix the weakest points,
   not the prose.
7. **Audit and deliver** (section 6).

## 5. Hard rules

- Never invent sources, locators, quotes, numbers, results, sample sizes,
  effect sizes, approvals, resources, searches, or reviews. Unknown inputs stay
  unknown; show how they will be obtained.
- Cite only sources you actually read, and only for what they say. A source's
  finding stays attributed to its own study.
- Planned work is written in the future or conditional tense and tagged
  `Planned:`. Never "we validated" for something not done.
- Calculations are `D` rows with inputs, formula, and result; label any
  scenario calculation as assumption-based.
- No causation from association without stated identifying assumptions; no
  novelty from a bounded search ("not found in the N sources examined", never
  "no studies exist"); no equivalence or "no effect" from a non-significant
  result (say what the CI allows); no subgroup result replacing the overall
  result. The abstract and conclusion are never stronger than the results.
- State coverage: what was examined, what was not (supplements, unpacketed
  references, other databases), and how that limits the conclusions.
- Keep disagreement visible; explain it by design, population, dose, measure,
  or follow-up, not by counting significant studies.
- Respect privacy, consent, and data-use limits in the document and its files.

## 6. Audit and deliver

For `standard` and `full`, run both checks:

```bash
python3 <skill>/scripts/audit.py DOC.md [MORE.md ...] --ledger LEDGER.csv [--vault VAULT_DIR]
python3 <skill>/scripts/zotero.py --check DOC.md [MORE.md ...] --out missing-sources.txt
```

Several files are reported one by one, then as a combined total; `--vault`
checks every `[[wikilink]]` resolves; `--extra FILE` (a build script with
generated tables, say) counts for content coverage only. Fix every error.
Errors are integrity defects only (bare placeholders, citing a source missing
from references, `O` rows without a locator, `supported` rows without support,
unrecorded approvals or completions, a document and the library contradicting
each other). Warnings are worth a look but are not failures: unsourced numbers,
soft placeholders, causal wording, date-dependent claims, a missing `DRAFT (not
approved)` body line, an article cited before it is in Zotero. Disclosed
unknowns are counted, never penalized. The checks are mechanical: passing them
is not scientific validation.

Deliver, in this order and briefly:

1. The document (and ledger) paths.
2. What it concludes or proposes, in two or three sentences.
3. Coverage and the unknowns that matter most.
4. Checks run with `pass`/`fail`/`not_run`, and whether the review was
   self-review (`self_review_not_independent`) or independent.
5. Gate status: G1 agreed or assumed; G3 obtained or `DRAFT (not approved)`.
6. Decisions the user still needs to make.
