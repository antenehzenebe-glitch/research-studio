#!/usr/bin/env python3
"""Tests for audit.py and for the skill's single vocabulary. Run: python3 -m unittest -v"""
import io
import json
import os
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import audit  # noqa: E402


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()

HEADER = "claim_id,kind,statement,support,coverage,limitation,status\n"

GOOD_DOC = """# Design note (DRAFT, not approved)

## Question
What is the effect of A vs B? The objective is a plan.

## Specification
The estimand is the 1-year risk difference [O-01].

## Bias
Confounding by indication remains [I-01].

## Analysis
Planned analysis uses weighting [I-01].

## Decision rules
Stop if validation PPV is below the threshold [UNKNOWN: threshold not set by any source; panel decides].

## Limitations and unknowns
Outside-system lab capture is unknown (U-01). Ethics review will be requested; privacy rules apply.

## References
SRC-001. Example source.
"""

GOOD_LEDGER = HEADER + (
    'O-01,O,"SRC-001 defines the estimand","SRC-001 Table 1","main text","one study",supported\n'
    'I-01,I,"Planned: weighting","O-01","design","residual confounding",unresolved\n'
    'U-01,U,"Outside-system lab capture","Searched: SRC-001; resolve in feasibility","packet","blocks scope",unresolved\n'
)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def write(self, name, text):
        path = os.path.join(self.tmp.name, name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    def run_audit(self, doc=GOOD_DOC, ledger=GOOD_LEDGER, doc_type="auto"):
        d = self.write("doc.md", doc)
        ledgers = [self.write("ledger.csv", ledger)] if ledger is not None else []
        return audit.audit(d, ledgers, doc_type)

    def codes(self, report, kind="errors"):
        return [f["code"] for f in report[kind]]


class HonestDraftPasses(Base):
    def test_clean_document_passes(self):
        r = self.run_audit()
        self.assertEqual(r["errors"], [], r["errors"])
        self.assertEqual(r["result"], "pass")

    def test_disclosed_unknowns_are_counted_not_penalized(self):
        r = self.run_audit()
        self.assertEqual(r["summary"]["disclosed_unknowns_inline"], 1)
        self.assertEqual(r["summary"]["disclosed_unknowns_total"], 2)

    def test_many_unknowns_still_zero_errors(self):
        doc = GOOD_DOC + "\n".join(f"Item {i} [UNKNOWN: not reported in packet]." for i in range(30))
        ledger = GOOD_LEDGER + "".join(
            f'U-{i:02d},U,"gap {i}","Searched packet","packet","open",unresolved\n' for i in range(2, 30))
        r = self.run_audit(doc, ledger)
        self.assertEqual(r["errors"], [])
        self.assertGreaterEqual(r["summary"]["disclosed_unknowns_total"], 59)

    def test_partial_and_conflicted_statuses_are_not_errors(self):
        ledger = GOOD_LEDGER + 'O-02,O,"x","SRC-001 Results para 2","m","l",partially_supported\n' \
                               'O-03,O,"y","SRC-001 Table 3","m","l",conflicted\n'
        self.assertEqual(self.run_audit(ledger=ledger)["errors"], [])

    def test_headings_never_cause_errors(self):
        doc = "DRAFT\n\nOne paragraph with no headings, citing [O-01].\n"
        r = self.run_audit(doc)
        self.assertNotIn("content_gap", self.codes(r))
        self.assertIn("content_gap", self.codes(r, "warnings"))

    def test_quick_size_without_ledger(self):
        self.assertEqual(self.run_audit(ledger=None)["errors"], [])

    def test_negated_approval_is_fine(self):
        doc = GOOD_DOC + "\nNo ethics approval has been obtained. Approval will be requested.\n"
        self.assertEqual(self.run_audit(doc)["errors"], [])

    def test_source_reported_validation_is_fine(self):
        doc = GOOD_DOC + "\nSRC-001 reported that the outcome algorithm has been validated.\n"
        self.assertEqual(self.run_audit(doc)["errors"], [])

    def test_lookalike_token_with_other_digit_width_is_not_an_id(self):
        ledger = GOOD_LEDGER + 'D-01,D,"x","Inputs: O-01","d","l",supported\n'
        doc = GOOD_DOC.replace("D-01", "D01")
        ledger = ledger.replace("D-01", "D01")
        doc += "\nParticipants took vitamin D3 daily.\n"
        self.assertEqual(self.run_audit(doc, ledger)["errors"], [])

    def test_unknown_named_in_text_but_missing_from_ledger_is_warning(self):
        doc = GOOD_DOC + "\nU-07: device standards were not read.\n"
        r = self.run_audit(doc)
        self.assertEqual(r["errors"], [])
        self.assertIn("u_missing_from_ledger", self.codes(r, "warnings"))


class DefectsAreCaught(Base):
    def assertError(self, code, **kw):
        r = self.run_audit(**kw)
        self.assertIn(code, self.codes(r), r)
        self.assertEqual(r["result"], "fail")

    def test_bare_unknown(self):
        self.assertError("placeholder", doc=GOOD_DOC + "\nThe rate is [UNKNOWN].\n")

    def test_todo_tbd_xx(self):
        for bad in ("TODO fix", "value TBD", "n = XX", "lorem ipsum", "[insert citation]", "???"):
            with self.subTest(bad=bad):
                self.assertError("placeholder", doc=GOOD_DOC + f"\n{bad}\n")

    def test_unsupported_status(self):
        self.assertError("ledger_status", ledger=GOOD_LEDGER + 'I-02,I,"x","O-01","d","l",unsupported\n')

    def test_unknown_status_word(self):
        self.assertError("ledger_status", ledger=GOOD_LEDGER + 'I-02,I,"x","O-01","d","l",verified\n')

    def test_bad_kind(self):
        self.assertError("ledger_kind", ledger=GOOD_LEDGER + 'X-01,Q,"x","O-01","d","l",supported\n')

    def test_observation_without_locator(self):
        self.assertError("o_no_locator", ledger=GOOD_LEDGER + 'O-02,O,"x","","d","l",unresolved\n')

    def test_supported_without_support(self):
        self.assertError("supported_no_support", ledger=GOOD_LEDGER + 'I-02,I,"x","","d","l",supported\n')

    def test_derivation_without_inputs(self):
        self.assertError("d_no_inputs", ledger=GOOD_LEDGER + 'D-01,D,"x","","d","l",unresolved\n')

    def test_duplicate_id(self):
        self.assertError("ledger_duplicate", ledger=GOOD_LEDGER + 'O-01,O,"x","SRC-001 Table 2","d","l",supported\n')

    def test_dangling_ledger_id(self):
        self.assertError("dangling_id", doc=GOOD_DOC + "\nSee [O-09].\n")

    def test_citation_not_in_references_or_ledger(self):
        self.assertError("citation_unlisted", doc=GOOD_DOC.replace("## Bias", "SRC-009 says so.\n\n## Bias"))

    def test_unrecorded_approval(self):
        self.assertError("unrecorded_claim", doc=GOOD_DOC + "\nEthics approval was granted.\n")

    def test_unrecorded_validation(self):
        self.assertError("unrecorded_claim", doc=GOOD_DOC + "\nThe phenotype has been validated.\n")

    def test_missing_columns(self):
        self.assertError("ledger_columns", ledger="foo,bar\n1,2\n")


class Warnings(Base):
    def test_overclaim_and_past_tense(self):
        doc = GOOD_DOC + "\nNo studies have examined this. We validated the codes.\n"
        w = self.codes(self.run_audit(doc), "warnings")
        self.assertIn("overclaim", w)
        self.assertIn("past_tense_work", w)

    def test_null_overclaim(self):
        for bad in ("Melatonin did not reduce delirium.", "The drug had no effect on falls.",
                    "The two largest trials gave precise estimates near the null.",
                    "S06 was among the most rigorous trials."):
            with self.subTest(bad=bad):
                r = self.run_audit(GOOD_DOC + "\n" + bad + "\n")
                self.assertIn("null_overclaim", self.codes(r, "warnings"))
                self.assertEqual(r["errors"], [])

    def test_calibrated_null_wording_is_fine(self):
        doc = GOOD_DOC + ("\nThe estimate was imprecise (RR 0.75, 95% CI 0.48 to 1.17); "
                          "this is not evidence of no effect.\n")
        self.assertNotIn("null_overclaim", self.codes(self.run_audit(doc), "warnings"))

    def test_unreconciled_unknown(self):
        ledger = GOOD_LEDGER + 'U-02,U,"Recruitment velocity per quarter","Searched packet","p","l",unresolved\n'
        self.assertIn("u_not_reconciled", self.codes(self.run_audit(ledger=ledger), "warnings"))

    def test_weak_locator(self):
        ledger = GOOD_LEDGER + 'O-02,O,"x","SRC-001","d","l",supported\n'
        self.assertIn("o_weak_locator", self.codes(self.run_audit(ledger=ledger), "warnings"))

    def test_missing_draft_label(self):
        doc = GOOD_DOC.replace("(DRAFT, not approved)", "")
        self.assertIn("release_label", self.codes(self.run_audit(doc), "warnings"))


class OtherLedgerFormats(Base):
    def test_evidence_id_format(self):
        ledger = ("evidence_id,entry_type,support_status,source_id,locator,statement\n"
                  "PRIV-E01,O,supported,PMID34333655,Abstract,x\n")
        doc = "DRAFT\n\nClaim [PRIV-E01].\n\n## References\nPMID34333655 example.\n"
        self.assertEqual(self.run_audit(doc, ledger)["errors"], [])


class Cli(Base):
    def test_exit_codes_and_no_overwrite(self):
        d = self.write("doc.md", GOOD_DOC)
        l = self.write("l.csv", GOOD_LEDGER)
        out = os.path.join(self.tmp.name, "r.json")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(audit.main([d, "--ledger", l, "--out", out]), 0)
        with open(out) as fh:
            self.assertEqual(json.load(fh)["result"], "pass")
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(audit.main([d, "--ledger", l, "--out", out]), 2)
        bad = self.write("bad.md", GOOD_DOC + "\nTODO\n")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(audit.main([bad, "--ledger", l]), 1)

    def test_narrative_words_exclude_tables_and_references(self):
        doc = "# T\none two three\n| a | b |\n|---|---|\n| c | d |\n## References\nx y z w\n"
        d = self.write("w.md", doc)
        self.assertEqual(audit.audit(d, [], "design")["summary"]["narrative_words"], 3)


REAL = {
    "privacy": os.path.expanduser("~/Desktop/MBP-OpenAPS-REA-Lab/00_docs/ketone-alerts-privacy-design.md"),
    "privacy_ledgers": [os.path.expanduser("~/Desktop/MBP-OpenAPS-REA-Lab/00_docs/evidence/privacy-evidence-ledger.csv"),
                        os.path.expanduser("~/Desktop/MBP-OpenAPS-REA-Lab/00_docs/evidence/privacy-claim-matrix.csv")],
}


@unittest.skipUnless(os.path.isfile(REAL["privacy"]), "real privacy design not present")
class RealHonestDraft(unittest.TestCase):
    def test_privacy_design_errors_are_only_real_defects(self):
        r = audit.audit(REAL["privacy"], REAL["privacy_ledgers"], "auto")
        # The draft discloses many unknowns; none may be errors. Any error must be a traceability defect.
        allowed = {"dangling_id", "citation_unlisted"}
        self.assertTrue(all(e["code"] in allowed for e in r["errors"]), r["errors"])
        self.assertLessEqual(len(r["errors"]), 2)
        self.assertGreater(r["summary"]["disclosed_unknowns_total"], 0)


class OneVocabulary(unittest.TestCase):
    """M5: no second gate, status, or size vocabulary anywhere in the skill text."""

    def skill_texts(self):
        files = [os.path.join(SKILL, "SKILL.md")]
        ref = os.path.join(SKILL, "references")
        files += [os.path.join(ref, f) for f in sorted(os.listdir(ref)) if f.endswith(".md")]
        return {f: read(f) for f in files}

    def test_no_foreign_gate_names(self):
        bad = re.compile(r"\b(G[0-9]a|G[4-9]|Gate [0-9]|PC[0-9]|PQ[0-9]|HF[0-9]|P[0-9]-P[0-9]|checkpoints?)\b")
        for f, t in self.skill_texts().items():
            self.assertIsNone(bad.search(t), f"{f}: {bad.search(t)}")

    def test_no_foreign_status_or_profile_words(self):
        bad = re.compile(r"\b(blocked|noninteractive_draft|interactive_release|verified_status|"
                         r"inferred_supported|not_supported)\b|`partial`")
        for f, t in self.skill_texts().items():
            self.assertIsNone(bad.search(t), f"{f}: {bad.search(t)}")

    def test_statuses_match_auditor(self):
        ledger = read(os.path.join(SKILL, "references", "ledger.md"))
        for s in audit.STATUSES:
            self.assertIn(f"`{s}`", ledger)

    def test_skill_md_is_short(self):
        text = read(os.path.join(SKILL, "SKILL.md"))
        self.assertLessEqual(len(text.splitlines()), 150)
        self.assertLessEqual(len(text.split()), 1800)

    def test_reading_cost_targets(self):
        words = {os.path.basename(f): len(t.split()) for f, t in self.skill_texts().items()}
        quick = words["SKILL.md"]
        standard = quick + words["ledger.md"] + max(words["design.md"], words["review.md"], words["proposal.md"])
        full = standard + words["critique.md"] + words["reporting.md"]
        self.assertLess(quick, 2000)
        self.assertLess(standard, 5000)
        self.assertLess(full, 9000)

    def test_no_benchmark_material_inside_skill(self):
        for root, dirs, files in os.walk(SKILL):
            dirs[:] = [d for d in dirs if d != ".git"]
            for f in files:
                self.assertNotIn("rater-key", f.lower(), os.path.join(root, f))


if __name__ == "__main__":
    unittest.main()
