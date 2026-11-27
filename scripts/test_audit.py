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

    def test_inline_pmid_missing_from_references_is_warning(self):
        doc = GOOD_DOC.replace("## Bias", "Kootte 2017 (PMID 28978426) says so.\n\n## Bias")
        r = self.run_audit(doc)
        self.assertEqual(r["errors"], [])
        self.assertIn("citation_not_in_references", self.codes(r, "warnings"))

    def test_cite_callout_is_a_reference_list(self):
        doc = GOOD_DOC.replace("## References\nSRC-001. Example source.\n", "") + (
            "TMAO predicts events (PMID 23614584), see SRC-001.\n\n"
            "> [!cite] Key references\n> SRC-001. Example source.\n"
            "> - Tang 2013 *NEJM* 368:1575-84 (PMID 23614584).\n\nProse after the callout.\n")
        r = self.run_audit(doc)
        self.assertEqual(r["errors"], [])
        warns = self.codes(r, "warnings")
        self.assertNotIn("no_references", warns)
        self.assertNotIn("citation_not_in_references", warns)

    def test_cite_callout_ends_where_the_quote_ends(self):
        doc = GOOD_DOC.replace("## References", "> [!cite] Refs\n> Tang 2013 (PMID 23614584).\n\n"
                               "Later prose cites PMID 21475195.\n\n## References")
        self.assertIn("citation_not_in_references", self.codes(self.run_audit(doc), "warnings"))

    def test_other_callouts_are_not_reference_lists(self):
        doc = GOOD_DOC.replace("## References\nSRC-001. Example source.\n", "") + (
            "> [!note] Aside\n> SRC-001 is cited here (PMID 23614584).\n")
        self.assertIn("no_references", self.codes(self.run_audit(doc), "warnings"))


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


LABEL = "DRAFT (not approved)\n\n"


def warn_codes(report):
    return [f["code"] for f in report["warnings"]]


class TypeDetection(Base):
    SYN = ("These findings are hypothesis-generating. Sample sizes were small and the hypothesis-generating "
           "signals need trials. Hypothesis-generating only.\n")

    def test_frontmatter_type_wins(self):
        for fm, want in (("literature-synthesis", "review"), ("deep-dive", "review"), ("references", "review"),
                         ("specific-aims", "proposal"), ("proposal", "proposal"), ("protocol", "design")):
            with self.subTest(fm=fm):
                r = self.run_audit(f"---\ntype: {fm}\n---\n" + LABEL + self.SYN, None)
                self.assertEqual(r["type"], want)

    def test_type_flag_overrides_frontmatter(self):
        r = self.run_audit("---\ntype: review\n---\n" + LABEL + self.SYN, None, "proposal")
        self.assertEqual(r["type"], "proposal")

    def test_hypothesis_generating_prose_is_not_a_proposal(self):
        doc = LABEL + "# Synthesis\n\nThis review synthesizes the literature.\n" + self.SYN
        self.assertEqual(self.run_audit(doc, None)["type"], "review")

    def test_proposal_headings_still_count(self):
        doc = LABEL + "# Specific aims\n\n## Hypothesis\nX lowers Y.\n\n## Sample size\nTo follow.\n"
        self.assertEqual(self.run_audit(doc, None)["type"], "proposal")


class ReleaseLabel(Base):
    def test_frontmatter_status_alone_is_not_a_label(self):
        r = self.run_audit("---\nstatus: draft\n---\n# Note\n\nText.\n", None)
        self.assertIn("release_label", warn_codes(r))

    def test_body_draft_line_or_recorded_approval(self):
        for line in ("DRAFT (not approved)", "> **DRAFT (not approved)**", "Approved: A. Reviewer, 2026-11-10",
                     "G3: J. Smith approved on 10 November 2026"):
            with self.subTest(line=line):
                r = self.run_audit(f"---\nstatus: draft\n---\n# Note\n\n{line}\n\nText.\n", None)
                self.assertNotIn("release_label", warn_codes(r))

    def test_approval_without_name_and_date_or_too_low(self):
        for doc in ("# Note\n\nApproved: pending\n", "# Note\n" + "line\n" * 20 + "DRAFT (not approved)\n"):
            with self.subTest(doc=doc[:20]):
                self.assertIn("release_label", warn_codes(self.run_audit(doc, None)))


class ProseChecks(Base):
    def test_heading_is_not_an_overclaim(self):
        r = self.run_audit(LABEL + "## Aim 2 (Prove)\nWe will test it.\n", None)
        self.assertNotIn("overclaim", warn_codes(r))
        r = self.run_audit(LABEL + "This proves the mechanism.\n", None)
        self.assertIn("overclaim", warn_codes(r))

    def test_unsourced_number(self):
        for bad in ("Mortality fell 35%.", "The trial enrolled 13,299 patients.", "HR 0.74 for the drug.",
                    "We need 60/arm.", "Mean change was 2.1 (SD 1.0).", "The difference had p<0.05.",
                    "Adherence was n=40."):
            with self.subTest(bad=bad):
                self.assertIn("unsourced_number", warn_codes(self.run_audit(LABEL + bad + "\n", None)))

    def test_cited_numbers_are_fine(self):
        for ok in ("Mortality fell 35% [O: S01 Table 2].", "Mortality fell 35% [I].", "Mortality fell 35% {{Zinman2015}}.",
                   "Mortality fell 35% [12].", "Mortality fell 35% [3,4].", "Mortality fell 35% (Smith 2020).",
                   "Mortality fell 35% (Smith et al., 2020).", "Smith et al. 2020 reported 35% lower mortality.",
                   "Mortality fell 35% (PMID 12345678).", "Mortality fell 35% (doi:10.1000/xyz).",
                   "Mortality fell 35% [O-01].", "Assumption: SD 1.2 from the pilot.",
                   "Mortality fell 35% [UNKNOWN: denominator not reported].", "Aim 2 enrolls children."):
            with self.subTest(ok=ok):
                self.assertNotIn("unsourced_number", warn_codes(self.run_audit(LABEL + ok + "\n", None)))

    def test_unsourced_number_print_cap_and_total(self):
        doc = LABEL + "".join(f"Rate {i} was {i}%.\n\n" for i in range(1, 21))
        d = self.write("cap.md", doc)
        r = audit.audit(d, [], "review")
        self.assertEqual(r["summary"]["unsourced_numbers"], 20)
        text = audit.render(r)
        self.assertEqual(text.count("[unsourced_number] statistic"), audit.PRINT_CAP)
        self.assertIn("5 more not shown (20 total", text)

    def test_table_header_and_author_year_rows(self):
        doc = LABEL + "| Study | HR (95% CI) |\n|---|---|\n| Smith 2020 | 0.7 (0.5 to 0.9) |\n"
        self.assertNotIn("unsourced_number", warn_codes(self.run_audit(doc, None)))

    def test_soft_placeholder(self):
        r = self.run_audit(LABEL + "The effect size is illustrative and pending biostatistician review.\n", None)
        self.assertIn("soft_placeholder", warn_codes(r))
        self.assertEqual(r["errors"], [])
        for ok in ("The effect size is illustrative [U: no pilot data].", "Assumption: an illustrative SD of 1."):
            with self.subTest(ok=ok):
                self.assertNotIn("soft_placeholder", warn_codes(self.run_audit(LABEL + ok + "\n", None)))

    def test_causal_language(self):
        for bad in ("Ketones drive cardioprotection.", "The pathway causally links A to B.", "Obesity causes it."):
            with self.subTest(bad=bad):
                self.assertIn("causal_language", warn_codes(self.run_audit(LABEL + bad + "\n", None)))
        for ok in ("Ketones may drive cardioprotection.", "Butyrate drives repair in mice.",
                   "This is associated with causal pathways.", "## Causal pathway\nText here."):
            with self.subTest(ok=ok):
                self.assertNotIn("causal_language", warn_codes(self.run_audit(LABEL + ok + "\n", None)))

    def test_dated_claim(self):
        for bad in ("Two trials are ongoing.", "No outcome trials yet exist in type 1 diabetes.",
                    "It is the only approved agent.", "Results are awaited."):
            with self.subTest(bad=bad):
                self.assertIn("dated_claim", warn_codes(self.run_audit(LABEL + bad + "\n", None)))
        for ok in ("As of November 2026, two trials are ongoing.", "As of 2026-11-19 results are awaited."):
            with self.subTest(ok=ok):
                self.assertNotIn("dated_claim", warn_codes(self.run_audit(LABEL + ok + "\n", None)))
        self.assertNotIn("dated_claim", warn_codes(self.run_audit(LABEL + "Text.\n", None)))


class Citations(Base):
    def test_numbered_list_under_references_with_subheadings(self):
        doc = (LABEL + "Claim [1].\n\n## References\nListed by topic.\n\n### Trials\n"
               + "".join(f"{i}. Author {i}. Title. 2020. PMID {12345670 + i}\n" for i in range(1, 9))
               + "### Guidelines\n[9] Diabetes Care. 2020;43(Suppl 1):S14-S31. doi:10.2337/dc20-S001\n")
        r = self.run_audit(doc, None)
        self.assertEqual(r["errors"], [], r["errors"])
        self.assertEqual(r["summary"]["reference_entries"], 9)

    def test_bibliography_only_file_does_not_fail(self):
        doc = "# Reference map\n\n## Cardiology\n" + "".join(
            f"{i}. Author {i}. Title. J Med. 2019;{i}:S{10 + i}. PMID {22345670 + i}\n" for i in range(1, 30))
        r = self.run_audit(doc, None)
        self.assertEqual(r["errors"], [])
        self.assertTrue(r["summary"]["reference_list_only"])
        self.assertNotIn("content_gap", warn_codes(r))

    def test_citation_kinds_are_counted(self):
        r = self.run_audit(LABEL + "A {{Tag1}} B (Smith 2020) C [2] D [O: S01 Table 1].\n", None)
        c = r["summary"]["citations"]
        self.assertEqual((c["template_tags"], c["author_year"], c["numeric"], c["tags"]), (1, 1, 1, 1))


class UnknownsAndVault(Base):
    def test_unverified_and_unknowns_section_items_are_counted(self):
        doc = (LABEL + "The dose is UNVERIFIED in the source.\n\n## Knowledge gaps\n- Dose response\n"
               "- Durability [UNKNOWN: no follow-up beyond 1 year]\n\n## Open questions\n1. Sex differences\n\n"
               "## Methods\n- not an unknown\n")
        r = self.run_audit(doc, None)
        s = r["summary"]
        self.assertEqual((s["unverified_markers"], s["unknowns_section_items"], s["disclosed_unknowns_inline"]), (1, 2, 1))
        self.assertEqual(s["disclosed_unknowns_total"], 4)
        self.assertEqual(r["errors"], [])

    def test_vault_wikilinks(self):
        vault = os.path.join(self.tmp.name, "vault")
        os.makedirs(os.path.join(vault, "notes"))
        for f in ("Note A.md", "fig.png"):
            open(os.path.join(vault, "notes", f), "w").close()
        doc = LABEL + "See [[Note A]], [[Note A|alias]], [[notes/Note A#Heading]], ![[fig.png]], [[Missing]].\n"
        d = self.write("hub.md", doc)
        r = audit.audit(d, [], "review", vault)
        broken = [w for w in r["warnings"] if w["code"] == "broken_wikilink"]
        self.assertEqual(len(broken), 1, broken)
        self.assertIn("Missing", broken[0]["message"])
        self.assertNotIn("broken_wikilink", warn_codes(audit.audit(d, [], "review")))


class MultipleDocuments(Base):
    def test_set_reports_each_and_a_combined_total(self):
        a = self.write("a.md", GOOD_DOC)
        b = self.write("b.md", LABEL + "Second note [O-01].\n")
        bad = self.write("bad.md", LABEL + "TODO\n")
        l = self.write("l.csv", GOOD_LEDGER)
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(audit.main([a, b, "--ledger", l]), 0)
        self.assertIn("combined: pass  2 documents", out.getvalue())
        with redirect_stdout(io.StringIO()):
            self.assertEqual(audit.main([a, bad, "--ledger", l]), 1)
        rs = audit.audit_set([a, b], [l])
        self.assertEqual(len(rs["documents"]), 2)
        self.assertEqual(rs["combined"]["errors"], 0)

    def test_ledger_findings_reported_once_and_u_reconciled_across_set(self):
        ledger = GOOD_LEDGER + 'O-02,O,"x","SRC-001","d","l",supported\n' \
                               'U-02,U,"Recruitment velocity per quarter","Searched packet","p","l",unresolved\n'
        a = self.write("a.md", GOOD_DOC)
        b = self.write("b.md", LABEL + "## Unknowns\nRecruitment velocity per quarter is unknown (U-02).\n")
        l = self.write("l.csv", ledger)
        rs = audit.audit_set([a, b], [l])
        weak = [w for w in rs["combined"]["ledger_warnings"] if w["code"] == "o_weak_locator"]
        self.assertEqual(len(weak), 1)
        self.assertFalse(any(w["code"] == "o_weak_locator" for r in rs["documents"] for w in r["warnings"]))
        self.assertNotIn("u_not_reconciled", [w["code"] for w in rs["combined"]["ledger_warnings"]])
        self.assertEqual(rs["combined"]["disclosed_unknowns_total"], 1 + 2)  # inline in a.md + ledger U rows once

    def test_note_column_scopes_reconciliation(self):
        ledger = ("claim_id,kind,statement,support,status,note\n"
                  'U-01,U,"Recruitment velocity per quarter","Searched packet",unresolved,[[a]]\n')
        a = self.write("a.md", LABEL + "Text.\n")
        b = self.write("b.md", LABEL + "## Unknowns\nRecruitment velocity per quarter.\n")
        rs = audit.audit_set([a, b], [self.write("l.csv", ledger)])
        self.assertIn("u_not_reconciled", [w["code"] for w in rs["combined"]["ledger_warnings"]])


class Robustness131(Base):
    def test_empty_no_frontmatter_and_unterminated_frontmatter(self):
        for doc in ("", "Plain text, no frontmatter.\n", "---\ntype: proposal\nstatus: draft\nNo closing line.\n"):
            with self.subTest(doc=doc[:20]):
                r = self.run_audit(doc, None)
                self.assertEqual(r["errors"], [])
                self.assertEqual(r["summary"]["frontmatter"], {})

    def test_single_file_json_keys_compatible_with_1_2_0(self):
        d, l = self.write("doc.md", GOOD_DOC), self.write("l.csv", GOOD_LEDGER)
        out = io.StringIO()
        with redirect_stdout(out):
            audit.main([d, "--ledger", l, "--json"])
        r = json.loads(out.getvalue())
        self.assertTrue({"tool", "version", "document", "ledgers", "type", "result", "summary",
                         "errors", "warnings", "note"} <= set(r))
        self.assertTrue({"errors", "warnings", "disclosed_unknowns_inline", "ledger_rows_by_kind",
                         "disclosed_unknowns_total", "narrative_words"} <= set(r["summary"]))
        self.assertEqual(set(r["summary"]["ledger_rows_by_kind"]), {"O", "I", "U", "D"})

    def test_more_frontmatter_types(self):
        for fm, want in (("research-proposal", "proposal"), ("manuscript", "review"), ("reference", "review"),
                         ("review-protocol", "review"), ("study-design", "design")):
            with self.subTest(fm=fm):
                r = self.run_audit(f"---\ntype: {fm}\n---\n" + LABEL + "Design bias protocol.\n", None)
                self.assertEqual(r["type"], want)

    def test_line_numbers_after_frontmatter(self):
        doc = "---\ntype: review\n---\n" + LABEL + "Line six TODO.\n\nWe validated the codes.\n"
        r = self.run_audit(doc, None)
        self.assertTrue(r["errors"][0]["where"].endswith(":6"), r["errors"])
        past = [w for w in r["warnings"] if w["code"] == "past_tense_work"][0]
        self.assertTrue(past["where"].endswith(":8"), past)

    def test_long_line_timing(self):
        import time
        vault = os.path.join(self.tmp.name, "vault")
        os.makedirs(vault)
        for name, body in (("al", "al. " * 20000), ("wl", "[[" * 20000),
                           ("many", "".join(f"Sentence {i} reports 3% change in group {i}. " for i in range(20000)))):
            with self.subTest(case=name):
                d = self.write(name + ".md", LABEL + body)
                t0 = time.time()
                audit.audit(d, [], "auto", vault)
                self.assertLess(time.time() - t0, 2.0)

    def test_release_prefix(self):
        r = self.run_audit("# Note\n\nRELEASE: DRAFT (not approved)\n\nText.\n", None)
        self.assertNotIn("release_label", warn_codes(r))
        self.assertNotIn("dated_claim", warn_codes(r))
        r = self.run_audit("# Note\n\nRELEASE: Needs review by an accountable expert before use\n\nText.\n", None)
        self.assertIn("release_label", warn_codes(r))

    def test_extra_file_counts_for_coverage_only(self):
        doc = LABEL + "# Review\n\nQuestion and methods. We synthesize; limitations; conclusion.\n"
        js = self.write("build.js", 'const head = ["Study", "Design", "Population", "Effect (95% CI)"];\n'
                                    "// Ethics approval was granted. TODO\n")
        d = self.write("r.md", doc)
        self.assertIn("content_gap", warn_codes(audit.audit(d, [], "review")))
        r = audit.audit(d, [], "review", extra=[js])
        self.assertNotIn("content_gap", warn_codes(r))
        self.assertEqual(r["errors"], [])
        with redirect_stdout(io.StringIO()):
            self.assertEqual(audit.main([d, "--extra", js]), 0)
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(audit.main([d, "--extra", js + ".missing"]), 2)

    def test_optional_wording_fixes(self):
        self.assertNotIn("causal_language", warn_codes(
            self.run_audit(LABEL + "Heart disease is among the leading causes of death.\n", None)))
        self.assertIn("unsourced_number", warn_codes(
            self.run_audit(LABEL + "Rates fell 20% (In 2020, a survey).\n", None)))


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
        # 150 -> 155 in 1.4.0, the cost of the Zotero check in sections 4 and 6
        # (153 lines, 1242 words). DESIGN.md says the same; raise both or neither.
        self.assertLessEqual(len(text.splitlines()), 155)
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
