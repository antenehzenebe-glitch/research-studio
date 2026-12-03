# research-studio

A Claude skill for writing and critiquing study designs, scoped literature
reviews, and research proposals in which every material claim is traced to a
source and labeled **O**bserved, **I**nferred, **U**nknown, or **D**erived.

It ships three things:

- **`SKILL.md`** — the method: the O/I/U/D vocabulary, the four statuses, the
  three gates (scope, evidence, release), and the hard rules — never invent a
  source, a locator, a number, an approval, or a review.
- **`references/`** — one guide per artifact: `design.md`, `review.md`,
  `proposal.md`, plus `critique.md` and `reporting.md` for full-size work, and
  `ledger.md`, which defines the claim-ledger CSV that everything else uses.
- **`scripts/`** — two checkers. `audit.py` reconciles a document against its
  ledger and flags integrity defects: bare placeholders, a cited source missing
  from the references, an `O` row with no locator, a `supported` row with no
  support. `zotero.py` checks a document's citations against a Zotero library
  and reports identifiers that resolve to the wrong record, or to none.

The auditor is mechanical. It counts disclosed unknowns and never penalizes
them, and passing it is not scientific validation.

## Requirements

- **Python 3** — standard library only. Nothing to `pip install`, no network
  access needed. Developed and tested on Python 3.9; the code uses no syntax
  newer than 3.8.
- **Zotero** — optional, and only for `zotero.py`. It reads
  `~/Zotero/zotero.sqlite` read-only, and Zotero need not be running.
  Everything else in the skill works without it.

Nothing in the skill refers to a particular machine, user, vault or folder, so
a copy runs as-is wherever it lands.

## Install

The whole skill is this one folder. Put it where the host looks for skills and
the host finds it by itself.

**Claude Code or the Claude desktop app — one person, every project:**

```bash
git clone https://github.com/antenehzenebe-glitch/research-studio.git ~/.claude/skills/research-studio
```

**Claude Code — one project, shared with everyone who clones that project:**

```bash
git clone https://github.com/antenehzenebe-glitch/research-studio.git .claude/skills/research-studio
```

Commit it there and the skill travels with the project.

**claude.ai or Claude for Work:** zip the folder and upload it under
Settings → Capabilities → Skills.

With no repository to clone from, a plain folder copy does the same job: `cp -R`
the directory into either location above, or unzip it there. Restart the session
afterwards so the host rescans its skills.

One editable copy can serve several hosts through a symlink:

```bash
git clone https://github.com/antenehzenebe-glitch/research-studio.git ~/src/research-studio
ln -s ~/src/research-studio ~/.claude/skills/research-studio
```

## Calling it

Once installed, Claude loads it on its own whenever a request matches the
description in `SKILL.md` — a design, a review, a proposal, a claim audit, a
critique of one. Usually no command is needed.

To call it deliberately:

- In Claude Code, type `/research-studio`, optionally with the job:
  `/research-studio claim audit of this proposal note, quick size`
- Or just ask: "use the research-studio skill to audit this document."

The checkers also run straight from a shell, with no Claude involved. From the
directory holding the document:

```bash
python3 ~/.claude/skills/research-studio/scripts/audit.py DOC.md --ledger LEDGER.csv
```

```bash
python3 ~/.claude/skills/research-studio/scripts/zotero.py --check DOC.md --out missing-sources.txt --no-attachment-check
```

`audit.py` takes several documents at once and reports them one by one, then
combined; `--vault DIR` also checks that every `[[wikilink]]` resolves. It exits
non-zero on any error. `zotero.py --check` does the same, and `--lookup` exits 1
when nothing matches.

## Using it without Claude

The skill has two separable halves, and the second half needs no AI at all.

**The method is prose.** `SKILL.md` and the guides in `references/` are about
750 lines of plain English — the O/I/U/D vocabulary, the four statuses, the
three gates, the hard rules. Nothing executes. A researcher reads them and
follows them with a spreadsheet. This is the half that does the real work, and
it is not an AI idea: it is the old discipline of keeping what a source says
apart from what you concluded apart from what you do not know, written down so
that a reader can check each one separately.

**The two scripts are ordinary command-line programs.** No network calls, no
API keys, no third-party packages — Python's standard library only. They run
offline on macOS, Linux and Windows, and they accept plain `.txt` as well as
Markdown, so a Word user can simply **Save As → Plain Text** and run them.

A whole working loop, with no AI anywhere in it:

1. Read `SKILL.md`, plus the one guide for what you are writing —
   `design.md`, `review.md` or `proposal.md`.
2. Keep the ledger in Excel, Numbers or Sheets. Seven columns:
   `claim_id, kind, statement, support, coverage, limitation, status`
   (`references/ledger.md` defines each one). Save as CSV.
3. Write the document however you normally do, then export it to plain text.
4. Run the auditor, and `zotero.py` as well if you keep your library in Zotero.
5. Fix every error. Read the warnings.

### A worked example

A 24-line design note and a four-row ledger, both typed by hand:

```bash
python3 ~/.claude/skills/research-studio/scripts/audit.py note.txt --ledger ledger.csv
```

```
audit: fail  note.txt  (design, 65 narrative words)
errors 1, warnings 7, disclosed unknowns 2
ERROR   note.txt:16  [placeholder] TBD left in text: 'TBD'.
warning ledger.csv:3  [o_weak_locator] O-02: support 'SRC-02' has no section, table, or page locator
warning note.txt:12  [null_overclaim] 'no effect': check the CI supports this
warning note.txt  [content_gap] no sign of: bias, hazard, or failure modes
warning note.txt  [content_gap] no sign of: ethics, governance, or privacy
```

It exits 1. In well under a second, offline, it found a leftover `TBD`, a
citation with no page or table locator, a "no effect" claim drawn from a
non-significant result, and five sections a design note ought to have and did
not. A reviewer would catch all of these on the first page; the point is to
catch them before the reviewer does.

Because it exits non-zero on any error, it also drops straight into a
`Makefile`, a pre-commit hook or a CI job — again with no AI involved.

### What the scripts cannot do

They are mechanical. The auditor cannot tell whether a source actually supports
the claim beside it; it checks only that a locator is present, that a cited
source appears in the references, that a `supported` row has support, and that
no bare placeholder is left in the text. **Passing it is not scientific
validation or approval.**

Without an assistant, the labour stays with the researcher: reading the
sources, deciding which rows are observed and which are inferred, recomputing
the numbers each source allows, and running the critique pass in
`references/critique.md` by hand. That is what writing a careful proposal
always involved. The skill does not do the thinking; it makes a missing
locator, an unsupported claim or a buried unknown impossible to overlook.

## Verifying a copy works

```bash
python3 scripts/test_audit.py && python3 scripts/test_zotero.py
```

198 tests, no network, a second or two. Two `OK` lines mean the copy is sound.

## Choosing a size

`SKILL.md` opens with a size table — `quick`, `standard`, `full` — that decides
how much of the skill to read and whether the ledger is a CSV or just inline
tags. Start smaller than seems right; move up if the work grows.

## Licence and credit

Apache License 2.0 — see [LICENSE](LICENSE). You may use, modify and
redistribute this work, including commercially.

Two conditions worth knowing before you redistribute it or a derivative of it:
state the changes you made, and carry the [NOTICE](NOTICE) file with it
(Apache-2.0 section 4(d)). The NOTICE names the original author, so attribution
travels with every copy.

If research-studio contributed to published research, a citation is welcome but
not required:

> Zenebe AW. research-studio: a claim-ledger method and mechanical auditor for
> research designs, reviews and proposals. Version 1.5.0. 2026.
> https://github.com/antenehzenebe-glitch/research-studio

## Contributing

Pull requests are welcome from anyone — see [CONTRIBUTING.md](CONTRIBUTING.md)
for what the project will and will not accept, the four hard constraints
(standard library only, no network, `zotero.py` never writes, `SKILL.md` under
155 lines), and the test command every change has to pass.

The most useful single contribution is a **false positive**: a warning or error
the auditor raises on text that is actually sound, with the smallest document
that reproduces it.

