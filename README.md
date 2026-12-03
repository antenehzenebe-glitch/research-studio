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

## Verifying a copy works

```bash
python3 scripts/test_audit.py && python3 scripts/test_zotero.py
```

198 tests, no network, a second or two. Two `OK` lines mean the copy is sound.

## Choosing a size

`SKILL.md` opens with a size table — `quick`, `standard`, `full` — that decides
how much of the skill to read and whether the ledger is a CSV or just inline
tags. Start smaller than seems right; move up if the work grows.
