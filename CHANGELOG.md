# Changelog

## 1.5.0 (2026-12-02)

- **Apache-2.0, with attribution that travels.** `LICENSE` holds the licence
  text; `NOTICE` names the author and must accompany any redistribution or
  derivative work under section 4(d), which is what makes credit a licence
  condition rather than a courtesy. A suggested citation sits in both `NOTICE`
  and the README, marked as welcome but not required.
- **`CONTRIBUTING.md`.** Anyone may open a pull request. The guide states the
  rule everything serves (never blur observed, inferred, unknown and planned;
  never imply the auditor validates anything), the four hard constraints
  (standard library only, no network calls, `zotero.py` never writes, SKILL.md
  at or under 155 lines), the test command every change must pass, and what is
  most useful to send — a false positive with the document that triggered it.
  Contributions are Apache-2.0 under section 5, so there is no CLA.
- README gains "Licence and credit" and "Contributing".
- No change to the method, the guides or the checkers.

## 1.4.2 (2026-12-02)

- **README: "Using it without Claude".** The skill is two separable halves and
  the second needs no AI: the method is 750 lines of prose to follow with a
  spreadsheet, and the two checkers are standard-library command-line programs
  with no network calls, no API keys and no dependencies, which accept plain
  `.txt` as well as Markdown (Word users export to plain text). The section
  gives the five-step loop, a worked example with real auditor output on a
  hand-typed note and ledger, the CI/pre-commit use that follows from the exit
  code, and what the scripts cannot do — they cannot tell whether a source
  supports the claim beside it.
- `scripts/zotero.py` and a `test_zotero.py` fixture no longer name the author;
  a copy someone else installs reads about "the author's Zotero library", not a
  particular person's.
- Clone URLs in the README point at the repository.
- No change to the method, the guides or the checkers' behaviour.

## 1.4.1 (2026-12-02)

- **README.md** — install and usage, so a copy handed to someone else is
  self-explanatory: where the folder goes for Claude Code (personal or
  per-project), for the desktop app and for claude.ai; how to invoke the skill
  (`/research-studio`, or let it match on its description); how to run both
  checkers straight from a shell; and `python3 scripts/test_audit.py &&
  python3 scripts/test_zotero.py` as the one command that proves a copy is
  sound (198 tests, no network).
- No change to the method, the guides or the scripts. Portability confirmed
  rather than created: the skill holds no absolute path, no user name and no
  vault reference, imports only the standard library, and uses no syntax newer
  than Python 3.8.

## 1.4.0 (2026-11-27)

- **Zotero is the citation authority.** `scripts/zotero.py` matches every DOI,
  PMID and PMCID in a document against the Zotero library
  (`~/Zotero/zotero.sqlite`, read from a temp copy — the library is never
  written, and Zotero need not be running). An article cited before it is in the
  library is a warning, and `--out` writes those identifiers for Zotero's "Add
  Item by Identifier", which fetches the metadata so nothing here invents it. A
  contradiction is an error: a year gap of 2 or more against the library, or a
  DOI and PMID in one reference entry resolving to two items. An identifier
  missing from a record the entry already resolves to is its own warning
  (`zotero_identifier_not_recorded`) and is kept off the `--out` list, so a
  paper already in the library never gets added twice. One DOI under two titles
  is a warning, not an error: across every `.md` file under `~/Documents`
  (13,906 of them on 2026-11-27) it fired 5 times, all 5 one paper cited twice.
  `--lookup` returns the `ZOT:<itemKey>` to put in a ledger `support` cell;
  `--collection` scopes the match; `--no-attachment-check` suits a
  metadata-only library.
- SKILL.md section 4 step 3 sends every article pulled in into Zotero; section 6
  runs both checks; ledger.md documents `ZOT:<itemKey> <locator>` as the support
  anchor for an article.
- The SKILL.md line cap goes 150 -> 155, in `test_audit.py` and in DESIGN.md
  together, for the three lines the Zotero step costs (153 lines, 1242 words of
  an unchanged 1800; the reading-cost targets are untouched).
- 123 tests in `scripts/test_zotero.py`, against a synthetic library; 75 in
  `test_audit.py` unchanged.

## 1.3.3 (2026-11-19)

- An Obsidian reference callout (`> [!cite]`, also `[!references]`,
  `[!bibliography]`, `[!sources]`, `[!citations]`) is a reference region until
  the quote ends, the same as a References heading. Before, notes that keep
  their references in such a callout raised `no_references` and skipped the
  citation check. Other callouts (`[!note]` and so on) are unchanged.
- 75 tests (3 new: a cite callout counts as references, the region ends with
  the quote, other callouts do not count).

## 1.3.2 (2026-11-19)

- An inline PMID or PMC id that is missing from the reference list is now the
  warning `citation_not_in_references`, not the error `citation_unlisted`: it is
  globally resolvable, so the gap is bookkeeping, not integrity. Local source
  IDs (SRC-nn, Snn) missing from references stay errors. Found when auditing
  Obsidian notes that cite by inline PMID.

## 1.3.1 (2026-11-19)

Fixes from the checker's review of 1.3.0.

- Frontmatter types: `research-proposal`, `manuscript`, `reference`,
  `review-protocol` added; other values matched by substring (review words win
  over protocol).
- Speed: the abbreviation merge, the wikilink pattern, and line-number lookups
  are now linear (20,000 "al. ", 20,000 unclosed `[[`, and 20,000 distinct
  sentences each run in under 2 s; before, up to 62 s).
- Release label: an optional `RELEASE:` prefix is accepted, so
  `RELEASE: DRAFT (not approved)` counts and no longer raises `dated_claim`;
  `RELEASE: Needs review ...` still does not count.
- Content coverage: a table header (markdown, HTML, or a quoted list) with a
  design or population column and a result or estimate column counts as an
  evidence table; new `--extra FILE` (repeatable) is read for coverage signals
  only, never for claims.
- Wording: "leading causes of" is not causal language; "(In 2020, ...)" is not
  an author-year citation.
- 71 tests (8 new: empty and unterminated frontmatter, 1.2.0 JSON keys, new
  frontmatter types, line numbers after frontmatter, timing guards, `RELEASE:`
  prefix, `--extra`, the two wording fixes).

## 1.3.0 (2026-11-19)

Audits of three real documents (a `{{Tag}}` narrative review, an Obsidian
proposal with author-year citations, a multi-note Obsidian synthesis) passed
while missing the problems below.

- audit.py, type and labels: frontmatter `type:` decides the document type
  (`--type` still wins); "hypothesis-generating" and "sample sizes" in prose
  no longer type a synthesis as a proposal. `release_label` now needs a body
  line near the top starting `DRAFT (not approved)` or an `Approved:`/`G3:`
  line with a name and date; frontmatter `status: draft` alone does not count.
- audit.py, new warnings: `unsourced_number` (a statistic with no citation in
  the same sentence; printing capped at 15 per code, total shown),
  `soft_placeholder`, `causal_language`, `dated_claim`, `broken_wikilink`
  (with `--vault DIR`). Headings are excluded from the overclaim scan.
- audit.py, citations: `{{Tag}}`, numeric, author-year, PMID and DOI count as
  citations. A numbered list under a References or Bibliography heading
  (subheadings included) is a reference list, so its PMIDs never raise
  `citation_unlisted`; a file that is only a bibliography no longer fails.
- audit.py, unknowns: `UNVERIFIED` markers and bullets under Unknowns,
  Knowledge gaps, Open questions, or Research gaps headings are counted.
- audit.py, sets: several documents in one run; the shared ledger is checked
  once, `U` rows reconcile across the set (or in their `note`), then a
  combined total. 63 tests (40 existing unchanged, 23 new).
- review.md: narrative and mechanistic reviews (SANRA named, evidence grades,
  weakest-link and causal-chain rules), a trial-results list, verification
  scope, and a currency pass.
- proposal.md: hypotheses and power (`D`-row worksheet), preliminary data,
  animal and gnotobiotic work, omics and biomarker aims, human subjects,
  one-pager vs full-proposal consistency.
- ledger.md: optional `grade`, `as_of`, `verification_scope`, `note` columns;
  an Obsidian convention for linked notes.

## 1.2.0 (2026-11-03)

- review.md: a calibration pass for the abstract and conclusion (a wording
  table keyed to what the CI shows; quality words such as "rigorous" only
  with design facts). critique.md and the SKILL.md hard rules gain the same check.
- audit.py: `null_overclaim` warning ("did not reduce", "no effect",
  "precise estimates near the null", "most rigorous"). On earlier outputs it
  flags the exact sentences raters penalized. 40 tests.
- Held-out retest R3 (EVALUATION.md, run 3): RS 97.5 vs SPS 95.0 (+2.5; raters
  2 to 1); no calibration complaint against RS.

## 1.1.0 (2026-11-03)

General fixes for the gaps all three R1 raters found (see EVALUATION.md).

- review.md: per-study appraisal (outcome primary or secondary, early stopping,
  sample size reached, missing-data method, ITT, ascertainment, authors'
  caveats); recompute the sources' own numbers and record mismatches as
  conflicted `D` rows; an explicit contrast rule in Methods; direction words
  only when the point estimates support them.
- SKILL.md workflow step 3: the same source-number and design-weakness checks
  for every document type.
- Tuned on R1 feedback, so an R1 rerun is not independent evidence; the
  held-out test is R2.
- Retest (EVALUATION.md, run 2): held-out R2 +2.5 vs SPS (close to a tie);
  R1 rerun -7.0 (targeted gaps fixed; lost on over-firm null wording in the
  conclusion).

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
