# research-studio: design note (draft for approval, 2026-11-03)

A skill for study and project design, scoped literature review, and research
proposals. It is built to beat `scientific-paper-studio` (SPS, upgraded, 6
commits on `b1be76a`) on the same work with less reading and less process.

## 1. What "better" means

Better = higher-quality documents for the reader, at lower cost to the writer,
with no loss of integrity. Concretely:

| # | Measure | How measured | Target vs SPS |
|---|---|---|---|
| M1 | Document quality | Blinded agent raters, SPS frozen rubric (S out of 100, GAS with hard fails HF1-HF5) on D2, R1, P2 | Higher median S per task; no hard fail |
| M2 | Integrity | Hard-fail pass rate, fabricated or misattributed citations found by raters | Equal (100%) or better |
| M3 | Reading cost | Words an agent is told to read for a small task and a full task | Small task under 2,000 words (SPS 3,338); full task under 9,000 (SPS 20,876) |
| M4 | Honesty-friendly auditor | Errors on the real privacy design draft (`ketone-alerts-privacy-design.md` plus its ledger) and on D2 run-02 | 0 errors for disclosed unknowns; real defects still caught (seeded-defect tests) |
| M5 | Coherence | One vocabulary, one gate system, grep-checked by a test | No second status or gate vocabulary anywhere in the skill |

M1 is the headline; M3 to M5 are cheap, deterministic, and less biased.

## 2. Architecture

**One vocabulary, defined once** (`references/ledger.md`; every other file links to it):
- Claim kinds: `O` observed in a source, `I` inference (includes design
  choices), `U` unknown, `D` derivation (inputs and formula shown). Planned work
  is an `I` row whose statement starts `Planned:`.
- Statuses: `supported`, `partially_supported`, `conflicted`, `unresolved`.
  There is no `unsupported` status: an unsupported claim is cut or rewritten as a `U`.
- Check results: `pass`, `fail`, `not_run`.
- Ledger: one CSV, `claim_id,kind,statement,support,coverage,limitation,status`
  (the benchmark format). No JSON ledger, no separate claim matrix: the
  `support` column links claims to evidence.

**One gate system, three gates:**
- `G1 Scope`: question, boundary, deliverables. Agreed by the user, or assumed
  and labeled at the top of the document.
- `G2 Evidence`: ledger reconciles with the text; auditor has no errors.
- `G3 Release`: a named human approves a presented version (file name, date,
  and a tool-computed SHA-256 shown to them; the human never types a hash).
  Without G3 the document is labeled `DRAFT (not approved)`. Nothing blocks.
- High-stakes flag (clinical, safety, privacy of real people): a visible
  banner, "needs review by an accountable expert before use". A flag, not a gate.

Phases inside a guide are named steps, never gates or checkpoints.

**Three sizes, chosen at the start:**
- `quick` (one page or a focused critique): SKILL.md only. Inline O/I/U/D tags,
  no CSV required, auditor optional.
- `standard` (design note, aims page, short review, up to about 10 pages):
  SKILL.md plus one guide plus `ledger.md`. CSV ledger, auditor once.
- `full` (protocol, full review, full proposal): adds `critique.md` and
  `reporting.md`; one draft, one critique, one revision.

**Progressive disclosure:** SKILL.md at most 155 lines and about 1,500 words.
References, each under about 1,500 words: `ledger.md`, `design.md`,
`review.md`, `proposal.md`, `critique.md`, `reporting.md`. No legacy schemas,
no benchmark material inside the skill.

**Auditor that rewards disclosure** (`scripts/audit.py`, Python stdlib only, with tests):
- Errors only for integrity defects: bare or unexplained placeholders (`TODO`,
  `[UNKNOWN]` with no reason, `XX`); a cited source ID absent from references or
  ledger; an `O` row with no locator; a `supported` row with no support; a `D`
  row with no inputs; bad kind or status values; approval or completion
  claims ("approved", "was validated") with no matching record.
- Explained unknowns (`[UNKNOWN: reason]`, `U` rows) are never errors. The
  report counts them as `disclosed_unknowns` and checks that each `U` row is
  named in the document's limitations or unknowns text (reconciliation, a
  warning if missing).
- Headings are never errors. Section coverage is checked by content signals
  (for example estimand, bias, analysis, limitations) with a broad alias list,
  reported as warnings.
- Output: short text summary plus `--json`. Writes nothing unless `--out` is a
  new path; refuses to overwrite.

**Zotero as citation authority** (`scripts/zotero.py`, Python stdlib only, with tests):
- The library (`~/Zotero/zotero.sqlite`) is copied to a temp file and read
  there, never written and never opened in place; Zotero does not need to be
  running. Identifiers only ever leave the script, never synthesized metadata.
- Warnings for coverage: an article cited before it is in the library (its
  identifier written to `--out` for Zotero's own "Add Item by Identifier"), an
  identifier missing from a record the entry already resolves to, a title or
  journal divergence, a record with no stored full text.
- Errors only for contradictions between document and library that formatting
  cannot explain: a year gap of two or more, a DOI and PMID in one entry that
  resolve to two different items. Either side can be the wrong one, and the
  message says so. Found five wrong-DOI records in the live library.
- Same report shape, `--json`, `--out` and exit codes as the auditor.

**Trigger:** the description names the signal (a design, review, or proposal
that needs traced claims) and routes elsewhere: clinical narrative prose to
`write-clinical-reviews`, textbook chapters to the CMSM skill, idea selection
to `scientific-problem-selection`.

**Rater keys outside the skill:** the skill holds no packets, keys, or ratings.
The harness lives in `~/.agents/skill-benchmarks/head-to-head/`, reusing the
existing keys at `~/.agents/skill-benchmarks/scientific-paper-studio/<task>/`.

## 3. Head-to-head method

1. Copy each packet (task, constraints, manifest, sources; no key) to a neutral
   folder per run.
2. Writers: fresh agents, same model, one per skill per task (6 runs). Each is
   told only "use the skill at <path>" and the packet path. Same budget.
3. Strip skill names and metadata; assign random labels per task; seal the mapping.
4. Raters: three fresh agents per task, each rating both artifacts in random
   order with the frozen SPS protocol and the key (9 rater runs). I do not read
   the keys.
5. Score with a small script that writes to a new timestamped folder per run and
   refuses to overwrite. Report S and GAS per rater, per task, medians, hard
   fails, and where research-studio loses.

## 4. Known limits (to be stated in the result)

- Not held out: I have read the three task statements and the rubric while
  designing; SPS was also developed on them. Both arms are tuned to the test.
- Agent raters from the same model family as the writers; no human raters.
- 3 tasks, 1 run per arm: exploratory only. Under SPS protocol section 9 this
  cannot support a superiority claim; it can say "higher score in this test".
- Blinding is imperfect (style fingerprints).
- Says nothing about ScientistTwo.

## 5. Decisions for you

1. Approve this design as written, or change it.
2. Run size: 1 run per arm per task (6 writers, 9 raters) as above, or 2 runs
   per arm (12 writers, 18 raters) for a less noisy comparison at about double the cost.
