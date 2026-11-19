# Ledger: the one vocabulary and file format

Every other file in this skill uses these words and nothing else.

## Kinds

| Kind | Meaning | `support` must hold | Example statement |
|---|---|---|---|
| `O` | Observed: a source says or shows this | Source ID and exact locator (section, table, figure, paragraph, abstract subsection) | "SRC-02 reports HR 0.74 (95% CI 0.61 to 0.89) for X vs Y" |
| `I` | Inference: your synthesis, interpretation, or design choice | IDs of the `O`/`D` rows it rests on, or "design choice" with the reason | "Planned: new-user active-comparator cohort, because O-03, O-07" |
| `U` | Unknown: something that matters and is not established | Where you looked (the evidence boundary) and what would resolve it | "Outside-system lab capture unknown; resolve in feasibility step 1" |
| `D` | Derivation: a value you calculated | Inputs (with their row IDs), formula, result | "Risk difference = 12.1% - 9.8% = 2.3 points (O-11, O-12)" |

Planned work is an `I` row whose statement starts `Planned:`. A hypothesis is
an `I` row whose statement starts `Hypothesis:`. An assumption is an `I` row
whose statement starts `Assumption:`.

## Statuses

| Status | Use when |
|---|---|
| `supported` | The cited support directly shows the statement in this context |
| `partially_supported` | Support exists but is indirect, from a different population, or incomplete |
| `conflicted` | Supplied sources disagree; the row names both sides |
| `unresolved` | Not established; normal for `U` rows and for planned work not yet done |

There is no "unsupported" status. An unsupported claim is cut, narrowed until
supported, or rewritten as a `U`.

## Check results

`pass`, `fail`, `not_run`. A check that could not run is `not_run` with a
reason, never `pass`.

## CSV format

```
claim_id,kind,statement,support,coverage,limitation,status
O-01,O,"SRC-01 defines time zero as ...","SRC-01 §Methods para 3","SRC-01 main text only","Single cohort; supplement not read",supported
I-01,I,"Planned: align eligibility, assignment and time zero","O-01; O-04","Design","Requires daily-resolution dispensing dates (U-02)",unresolved
U-01,U,"Smallest worthwhile difference on the primary outcome","Searched: 3 supplied sources","Packet only","Blocks final sample size; resolve by patient and clinician input",unresolved
D-01,D,"Attrition-inflated N = n / (1 - r)","Inputs: n (U-01), r (U-03)","Formula only","No values until U-01 and U-03 resolve",unresolved
```

- IDs: kind letter, hyphen, two-digit number. Stable once used in the text.
- `coverage`: what part of the evidence the row rests on (for example "main
  text only", "abstract and Table 2", "packet of 6").
- `limitation`: the one thing a skeptical reader should know about this row.
- Quote cells that contain commas.

## Optional columns

| Column | Values | Use |
|---|---|---|
| `grade` | `H-RCT`, `H-obs`, `H-surrogate`, `animal`, `cell`, `in-silico`, `review` | Evidence grade of a mechanism or clinical claim ([review.md](review.md)) |
| `as_of` | `YYYY-MM-DD` or month and year | Date a date-dependent claim was last checked |
| `verification_scope` | `none`, `bibliographic`, `claim_support` | How far the row was checked |
| `note` | Note name, for example `[[Hub note]]` | Which note of a linked set the row belongs to |

## Inline tags (quick size, or in-text pointers)

`[O: SRC-01 Table 2]`, `[I]`, `[U: reason]`, `[D: inputs]`, or a ledger ID in
brackets such as `[O-03]`. An unknown in the text is always written
`[UNKNOWN: reason]` or `[U-04]`, never a bare `[UNKNOWN]`, `TBD`, or `XX`.
The auditor also accepts `{{Tag}}`, numeric `[12]`, author-year, PMID and DOI
citations, and counts `UNVERIFIED` markers and bullets under an Unknowns,
Knowledge gaps, Open questions, or Research gaps heading as disclosed unknowns.

## Obsidian notes and linked sets

- One ledger CSV per hub note, or one shared CSV with a `note` column.
- Frontmatter: `status` (draft or approved), `updated` (date), `ledger` (path
  to the CSV), `verification_scope`. Frontmatter `status: draft` does not
  replace the `DRAFT (not approved)` body line.
- Audit the set together so the ledger is checked once and each `U` row is
  reconciled in its own note (or anywhere in the set when `note` is empty):
  `audit.py hub.md a.md b.md --ledger set.csv --vault VAULT_DIR`.

## Reconciliation

- Every material number, comparison, causal claim, and recommendation in the
  text maps to a row.
- Every `U` row appears in the document's limitations or unknowns section (by
  ID or by its words).
- Every source ID in the ledger appears in the reference list.
