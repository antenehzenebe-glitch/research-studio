# Contributing to research-studio

Contributions are welcome from anyone. Open a pull request; it will be read.

## The one rule everything serves

Say what is known, what is inferred, what is unknown, and what is only
planned, and never blur them. An honest unknown is a strength; a confident
guess is a defect. A change that makes the skill more willing to assert
something it cannot support will not be merged, however convenient it is.

A second rule follows from it: **the auditor is mechanical and must never
imply otherwise.** It can check that a locator is present, that a cited source
appears in the references, that a `supported` row has support. It cannot check
that a source supports the claim beside it. Nothing in this project may suggest
that passing it is scientific validation.

## Before you open a pull request

```bash
python3 scripts/test_audit.py && python3 scripts/test_zotero.py
```

All 198 tests must pass. New behaviour needs a test in the same commit — a
check with no test will be sent back.

Four hard constraints, each enforced or relied on somewhere:

- **Standard library only.** No third-party packages, no `pip install`, ever.
  A researcher with a bare Python 3 must be able to run both scripts.
- **No network calls.** No `urllib`, no `requests`, no sockets. The scripts
  work offline and must keep working offline.
- **`zotero.py` never writes.** It copies the library to a temp file and reads
  the copy. It must not open the real library for writing, and it must not
  write metadata into any record — Zotero fetches metadata itself, so nothing
  here invents it.
- **`SKILL.md` stays at or under 155 lines** (`test_audit.py` enforces this;
  it currently sits at 153). Detail belongs in `references/`, which is loaded
  only when needed. If your change needs more room in `SKILL.md`, make the
  case for it in the pull request.

Keep the skill portable: no absolute paths, no user names, no reference to a
particular machine, vault or institution. Documents refer to the skill's own
location as `<skill>`.

## What is most useful

- **A false positive, with the document that triggered it.** The most valuable
  report in the project: a warning or error the auditor raises on text that is
  actually sound. Include the smallest input that reproduces it.
- **A new check, with its test.** Especially one that catches a defect a
  reviewer would catch — an unsourced number, an overclaimed null, a subgroup
  result standing in for the overall one.
- **A guide for an artifact this skill does not cover.** `references/` holds
  one guide per artifact type; a registered-report guide, or a data-sharing
  plan guide, would fit.
- **Clearer prose.** `SKILL.md` and the guides are read under pressure by
  people who have a deadline. Shorter and plainer is better.

## Licensing of contributions

This project is licensed under Apache-2.0. Under section 5 of that licence, any
contribution you deliberately submit for inclusion is licensed under the same
terms, unless you say otherwise in writing. There is no CLA to sign.

You keep the copyright in what you write, and your authorship stays in the git
history. The `NOTICE` file names the original author, as Apache-2.0 section
4(d) requires of any redistribution; add yourself to it in the same pull
request if your contribution is substantial.
