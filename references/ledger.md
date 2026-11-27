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

## Zotero is the source of record for articles

An article pulled from the literature is cited by its Zotero item key, so the
`support` cell reads `ZOT:<itemKey> <locator>` — for example
`ZOT:ABCD1234 §Results Table 2`. A local `SRC-nn` ID stays fine for a
supplied packet, a protocol, or anything not in the library.

Find or confirm a key before writing the row:

```
python3 <skill>/scripts/zotero.py --lookup "10.1056/NEJMoa2032183"
```

The library (`~/Zotero/zotero.sqlite`) is read, never written, and Zotero does
not need to be open. It is what lets a reader other than you catch a fabricated
or mis-transcribed citation, so an article you pull in belongs in it before the
claim it supports goes into the ledger.

Check a finished document against the library:

```
python3 <skill>/scripts/zotero.py --check DOC.md --out missing-sources.txt
```

- **Warning — an article cited before it is in the library.** Its identifier
  goes to `--out`, for pasting into Zotero's "Add Item by Identifier", which
  fetches the metadata itself. Never hand-build a library record from the
  document's own text.
- **Warning — an identifier missing from a record the entry already resolves
  to.** Add it to that item; do not add a second one for the same article.
- **Error — the document and the library contradict each other:** a year gap of
  two or more, or a DOI and PMID in one reference entry that resolve to two
  different items. Correct whichever side is wrong; a library record can be the
  wrong one — that is how the Marso/LEADER record was found holding a JAMA
  Cardiology DOI.
- One DOI cited in two entries under different titles is a **warning**, not an
  error: in this vault that shape is almost always one paper cited twice.
- `--collection "Name"` scopes the match to one collection.
  `--no-attachment-check` suits a library that holds metadata only.
- `--lookup` exits 1 when nothing matches, `--check` exits 1 on any error.
- `--out` refuses to overwrite an existing file and exits 2 without checking
  anything, so give a second run a new path or delete the first file.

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
