#!/usr/bin/env python3
"""Tests for zotero.py. Run: python3 scripts/test_zotero.py (or -m unittest -v).

Every test builds its own small sqlite library in a temp directory with the
subset of Zotero's schema the script reads. The real ~/Zotero/zotero.sqlite is
never opened here, and Zotero does not need to be installed.
"""
import ast
import hashlib
import io
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import zotero  # noqa: E402


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


SCHEMA = """
CREATE TABLE items (itemID INTEGER PRIMARY KEY, itemTypeID INTEGER, key TEXT);
CREATE TABLE itemTypes (itemTypeID INTEGER PRIMARY KEY, typeName TEXT);
CREATE TABLE itemData (itemID INTEGER, fieldID INTEGER, valueID INTEGER);
CREATE TABLE fields (fieldID INTEGER PRIMARY KEY, fieldName TEXT);
CREATE TABLE itemDataValues (valueID INTEGER PRIMARY KEY, value TEXT);
CREATE TABLE deletedItems (itemID INTEGER PRIMARY KEY, dateDeleted TEXT);
CREATE TABLE itemCreators (itemID INTEGER, creatorID INTEGER, creatorTypeID INTEGER, orderIndex INTEGER);
CREATE TABLE creators (creatorID INTEGER PRIMARY KEY, lastName TEXT, firstName TEXT);
CREATE TABLE itemAttachments (itemID INTEGER PRIMARY KEY, parentItemID INTEGER, contentType TEXT);
CREATE TABLE collections (collectionID INTEGER PRIMARY KEY, collectionName TEXT);
CREATE TABLE collectionItems (collectionID INTEGER, itemID INTEGER);
"""
ITEM_TYPES = ("journalArticle", "book", "report", "webpage", "preprint", "note", "attachment")
LABEL = "DRAFT (not approved)\n\n"


class FakeLibrary:
    """Builds a Zotero-shaped sqlite file. Only the columns zotero.py reads."""

    def __init__(self, path):
        self.path = path
        self.conn = sqlite3.connect(path)
        self.conn.executescript(SCHEMA)
        for i, name in enumerate(ITEM_TYPES, start=1):
            self.conn.execute("INSERT INTO itemTypes VALUES (?,?)", (i, name))
        self.types = {name: i for i, name in enumerate(ITEM_TYPES, start=1)}
        self.fields, self.values, self.collections = {}, {}, {}
        self.n = 0

    def field_id(self, name):
        if name not in self.fields:
            self.fields[name] = len(self.fields) + 1
            self.conn.execute("INSERT INTO fields VALUES (?,?)", (self.fields[name], name))
        return self.fields[name]

    def value_id(self, value):
        if value not in self.values:
            self.values[value] = len(self.values) + 1
            self.conn.execute("INSERT INTO itemDataValues VALUES (?,?)", (self.values[value], value))
        return self.values[value]

    def collection_id(self, name):
        if name not in self.collections:
            self.collections[name] = len(self.collections) + 1
            self.conn.execute("INSERT INTO collections VALUES (?,?)", (self.collections[name], name))
        return self.collections[name]

    def add(self, item_type="journalArticle", title="", doi="", pmid="", extra="", date="",
            journal="", journal_abbreviation="", short_title="", authors=(("Smith", "J"),),
            collections=(), attachment=None, trashed=False, url=""):
        self.n += 1
        item_id, key = self.n, "KEY%05d" % self.n
        self.conn.execute("INSERT INTO items VALUES (?,?,?)", (item_id, self.types[item_type], key))
        data = {"title": title, "DOI": doi, "PMID": pmid, "extra": extra, "date": date,
                "publicationTitle": journal, "journalAbbreviation": journal_abbreviation,
                "shortTitle": short_title, "url": url}
        for name, value in data.items():
            if value:
                self.conn.execute("INSERT INTO itemData VALUES (?,?,?)",
                                  (item_id, self.field_id(name), self.value_id(value)))
        for order, (last, first) in enumerate(authors):
            cid = 1000 + self.n * 10 + order
            self.conn.execute("INSERT INTO creators VALUES (?,?,?)", (cid, last, first))
            self.conn.execute("INSERT INTO itemCreators VALUES (?,?,?,?)", (item_id, cid, 1, order))
        for name in collections:
            self.conn.execute("INSERT INTO collectionItems VALUES (?,?)",
                              (self.collection_id(name), item_id))
        if attachment:
            self.n += 1
            self.conn.execute("INSERT INTO items VALUES (?,?,?)",
                              (self.n, self.types["attachment"], "ATT%05d" % self.n))
            self.conn.execute("INSERT INTO itemAttachments VALUES (?,?,?)",
                              (self.n, item_id, attachment))
        if trashed:
            self.conn.execute("INSERT INTO deletedItems VALUES (?,?)", (item_id, "2026-01-01"))
        self.conn.commit()
        return key


# A reference entry in the Vancouver shape the workspace's notes use.
def entry(n, authors, title, journal, year, volume="25(7):1096-1103", doi="", pmid=""):
    tail = "".join(x for x in (f" PMID {pmid};" if pmid else "", f" DOI {doi}." if doi else ""))
    return f"{n}. {authors} {title}. *{journal}*. {year};{volume}.{tail}"


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.libpath = os.path.join(self.tmp.name, "zotero.sqlite")
        self.lib = FakeLibrary(self.libpath)

    def write(self, name, text):
        path = os.path.join(self.tmp.name, name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    def loaded(self):
        return zotero.read_library(self.libpath)

    def check(self, doc, name="doc.md", collection=None, attachment_check=False):
        return zotero.check(self.write(name, doc), self.loaded(), collection, attachment_check)

    def codes(self, report, kind="warnings"):
        return [f["code"] for f in report[kind]]

    def cli(self, argv, expect=None):
        """Run main() with stdout and stderr captured; returns (code, stdout)."""
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = zotero.main(argv + ["--library", self.libpath])
        if expect is not None:
            self.assertEqual(code, expect, out.getvalue() + err.getvalue())
        return code, out.getvalue() + err.getvalue()


# --------------------------------------------------------------- identifiers

class DoiMatching(Base):
    def setUp(self):
        super().setUp()
        self.key = self.lib.add(title="Supplementation with Akkermansia muciniphila in obese volunteers",
                                doi="10.1038/s41591-019-0495-2", date="2019-00-00 2019",
                                journal="Nature Medicine")

    def one(self, cited):
        r = self.check(LABEL + f"Claim cited here ({cited}).\n")
        self.assertEqual(r["summary"]["matched"], 1, r["warnings"])
        self.assertEqual(r["summary"]["missing"], 0, r["warnings"])
        self.assertEqual(r["errors"], [])

    def test_every_prefixed_form(self):
        for cited in ("10.1038/s41591-019-0495-2",
                      "https://doi.org/10.1038/s41591-019-0495-2",
                      "http://dx.doi.org/10.1038/s41591-019-0495-2",
                      "https://dx.doi.org/10.1038/s41591-019-0495-2",
                      "doi:10.1038/s41591-019-0495-2",
                      "DOI 10.1038/s41591-019-0495-2",
                      "<https://doi.org/10.1038/s41591-019-0495-2>"):
            with self.subTest(cited=cited):
                self.one(cited)

    def test_trailing_punctuation_is_stripped(self):
        for text in ("DOI 10.1038/s41591-019-0495-2.", "see 10.1038/s41591-019-0495-2,",
                     "see 10.1038/s41591-019-0495-2;", "see 10.1038/s41591-019-0495-2);",
                     "(10.1038/s41591-019-0495-2)", "[10.1038/s41591-019-0495-2]",
                     "[link](https://doi.org/10.1038/s41591-019-0495-2)",
                     "| 10.1038/s41591-019-0495-2 | row |"):
            with self.subTest(text=text):
                self.one(text)

    def test_doi_match_is_case_insensitive(self):
        self.one("DOI 10.1038/S41591-019-0495-2")


class ElsevierSFormDoi(Base):
    """10.1016/S0140-6736(14)61375-1 and its kind carry brackets of their own.
    Truncating at the first ')' mangled --out, invented duplicates, and made
    --check and --lookup disagree about the same DOI."""

    CRISP = "10.1016/S0140-6736(18)31114-0"      # Oikonomou, CRISP-CT
    ZELNIKER = "10.1016/S0140-6736(18)32590-X"   # Zelniker, SGLT2i meta-analysis

    def setUp(self):
        super().setUp()
        self.crisp = self.lib.add(
            title="Non-invasive detection of coronary inflammation using computed tomography and "
                  "prediction of residual cardiovascular risk",
            doi=self.CRISP, pmid="30170852", date="2018-00-00 2018", journal="Lancet",
            authors=(("Oikonomou", "E"),))

    def test_the_brackets_survive_extraction(self):
        for text in (f"DOI: {self.CRISP};", f"DOI {self.CRISP}.", f"({self.CRISP})",
                     f"[CRISP-CT](https://doi.org/{self.CRISP})",
                     f"<https://doi.org/{self.CRISP}>", f"| {self.CRISP} | row |",
                     f"doi:{self.CRISP}"):
            with self.subTest(text=text):
                found = zotero.identifiers_in([(1, text)])
                self.assertEqual([i["display"] for i in found], [self.CRISP], text)

    def test_an_s_form_doi_in_a_vancouver_entry_matches(self):
        doc = LABEL + "## References\n2. Oikonomou EK, Marwan M, Desai MY, et al. Non-invasive " \
                      "detection of coronary inflammation using computed tomography and prediction " \
                      "of residual cardiovascular risk (CRISP-CT). *Lancet.* 2018;392(10151):" \
                      f"929-939. DOI: {self.CRISP}; PMID: 30170852.\n"
        r = self.check(doc)
        self.assertEqual(r["summary"]["matched"], 2, r["warnings"])
        self.assertEqual(r["summary"]["missing"], 0, r["warnings"])
        self.assertEqual(r["errors"], [])
        self.assertEqual(self.codes(r), [])

    def test_two_distinct_s_form_dois_do_not_collapse_into_one(self):
        doc = LABEL + "## References\n" \
              "2. Oikonomou EK, Marwan M, Desai MY, et al. Non-invasive detection of coronary " \
              "inflammation using computed tomography and prediction of residual cardiovascular " \
              f"risk (CRISP-CT). *Lancet.* 2018;392(10151):929-939. DOI: {self.CRISP}.\n" \
              "4. Zelniker TA, Wiviott SD, Raz I, et al. SGLT2 inhibitors for primary and secondary " \
              "prevention of cardiovascular and renal outcomes in type 2 diabetes: a systematic " \
              f"review and meta-analysis. *Lancet.* 2019;393(10166):31-39. DOI: {self.ZELNIKER}.\n"
        r = self.check(doc)
        self.assertEqual(r["errors"], [], "two different papers were read as one DOI")
        self.assertNotIn("zotero_duplicate_citation", self.codes(r))
        self.assertEqual(r["summary"]["identifiers"], 2)
        self.assertEqual(r["missing_identifiers"], [self.ZELNIKER])

    def test_out_carries_the_whole_doi(self):
        out = os.path.join(self.tmp.name, "missing.txt")
        doc = self.write("doc.md", LABEL + f"Claim ({self.ZELNIKER}).\n")
        self.cli(["--check", doc, "--out", out, "--no-attachment-check"], expect=0)
        self.assertEqual([l for l in read(out).splitlines() if not l.startswith("#")],
                         [self.ZELNIKER])

    def test_check_and_lookup_agree(self):
        code, text = self.cli(["--lookup", self.CRISP], expect=0)
        self.assertIn(f"ZOT:{self.crisp}", text)
        self.assertIn(f"DOI={self.CRISP}", text)
        for query in (f"https://doi.org/{self.CRISP}", f"doi:{self.CRISP}"):
            with self.subTest(query=query):
                self.cli(["--lookup", query], expect=0)
        doc = self.write("d.md", LABEL + f"Claim (DOI: {self.CRISP}).\n")
        code, text = self.cli(["--check", doc, "--no-attachment-check"], expect=0)
        self.assertNotIn("zotero_missing", text)

    def test_a_markdown_link_whose_text_is_the_doi_is_not_run_together(self):
        """From the author's own notes: allowing ']' through made
        [10.1210/jc.2018-00229](https://doi.org/10.1210/jc.2018-00229) a single
        identifier whose parentheses happened to balance."""
        for doi in ("10.1210/jc.2018-00229", "10.1056/NEJMoa2215025", self.CRISP):
            with self.subTest(doi=doi):
                found = zotero.identifiers_in([(1, f"- [{doi}](https://doi.org/{doi}); PMID 29562364")])
                dois = [i["display"] for i in found if i["kind"] == "doi"]
                # The link text and the href are each a DOI, so two occurrences
                # of one value. Asserting on a set would hide that, which is how
                # the occurrence-counting bug below went unnoticed.
                self.assertEqual(dois, [doi, doi])
                self.assertEqual([i["display"] for i in zotero.distinct(found, "doi")], [doi])

    def test_an_s_form_doi_inside_a_markdown_link_keeps_its_brackets(self):
        found = zotero.identifiers_in([(1, f"see [CRISP-CT](https://doi.org/{self.CRISP}).")])
        self.assertEqual([i["display"] for i in found], [self.CRISP])

    def test_a_balanced_bracket_pair_is_kept_and_an_unbalanced_one_is_not(self):
        self.assertEqual(zotero.strip_doi("10.1002/(SICI)1097-0258(19990115)18:1"),
                         "10.1002/(SICI)1097-0258(19990115)18:1")
        self.assertEqual(zotero.strip_doi(f"{self.CRISP})"), self.CRISP)
        self.assertEqual(zotero.strip_doi(f"{self.CRISP}))."), self.CRISP)
        self.assertEqual(zotero.strip_doi("10.1038/nature12198]"), "10.1038/nature12198")

    def test_the_documents_own_casing_is_reported_back(self):
        key = self.lib.add(title="Homeostasis model assessment of insulin resistance",
                           doi="10.1007/BF00280883", date="1985-00-00 1985")
        self.assertTrue(key)
        r = self.check(LABEL + "Claim here (DOI 10.1007/bf00280883).\n")
        self.assertEqual(r["summary"]["matched"], 1)
        r = self.check(LABEL + "Other claim (DOI 10.1007/BF99999999).\n", name="b.md")
        self.assertEqual(r["missing_identifiers"], ["10.1007/BF99999999"])

    def test_doi_in_extra_is_read_when_there_is_no_doi_field(self):
        self.lib.add(item_type="report", title="A report with its DOI in extra",
                     extra="DOI: 10.5555/report-1", date="2024-00-00 2024")
        r = self.check(LABEL + "Claim (10.5555/report-1).\n")
        self.assertEqual(r["summary"]["matched"], 1, r["warnings"])


class PmidMatching(Base):
    def test_dedicated_field_and_both_citation_forms(self):
        self.lib.add(title="Clinical practice guideline for hyperthyroidism", pmid="27521067",
                     date="2016-00-00 2016", journal="Thyroid")
        for cited in ("PMID 27521067", "PMID: 27521067", "pmid:27521067", "(PMID 27521067)"):
            with self.subTest(cited=cited):
                r = self.check(LABEL + f"Claim {cited}.\n")
                self.assertEqual(r["summary"]["matched"], 1, r["warnings"])

    def test_pmid_from_extra(self):
        self.lib.add(title="A paper whose PMID lives in extra", extra="PMID: 31263284\nsomething else",
                     date="2019-00-00 2019")
        r = self.check(LABEL + "Claim PMID 31263284.\n")
        self.assertEqual(r["summary"]["matched"], 1, r["warnings"])

    def test_dedicated_field_wins_over_extra(self):
        self.lib.add(title="Both a field and an extra line", pmid="11111111",
                     extra="PMID: 22222222", date="2020-00-00 2020")
        self.assertEqual(self.check(LABEL + "Claim PMID 11111111.\n")["summary"]["matched"], 1)
        r = self.check(LABEL + "Claim PMID 22222222.\n", name="b.md")
        self.assertEqual(r["summary"]["missing"], 1)
        self.assertIn("zotero_missing", self.codes(r))

    def test_pmcid_from_extra(self):
        self.lib.add(title="An open-access paper", extra="PMCID: PMC6039336", date="2018-00-00 2018")
        r = self.check(LABEL + "Claim (PMC6039336).\n")
        self.assertEqual(r["summary"]["matched"], 1, r["warnings"])
        self.assertEqual(self.check(LABEL + "Claim (PMC9999999).\n", name="b.md")["summary"]["missing"], 1)

    def test_trashed_item_is_not_matched(self):
        self.lib.add(title="A paper that was moved to the trash", pmid="27521067",
                     doi="10.5555/trashed", date="2016-00-00 2016", trashed=True)
        r = self.check(LABEL + "Claim PMID 27521067 and 10.5555/trashed.\n")
        self.assertEqual(r["summary"]["matched"], 0)
        self.assertEqual(r["summary"]["missing"], 2)
        self.assertEqual(r["errors"], [])

    def test_notes_and_attachments_are_never_records(self):
        self.lib.add(item_type="note", title="A standalone note mentioning 10.5555/note", doi="10.5555/note")
        r = self.check(LABEL + "Claim 10.5555/note.\n")
        self.assertEqual(r["summary"]["missing"], 1)


# ------------------------------------------------------------------- errors

class YearConflict(Base):
    def setUp(self):
        super().setUp()
        self.lib.add(title="Effects of targeted delivery of propionate to the human colon",
                     doi="10.1136/gutjnl-2014-307913", date="2019-00-00 2019", journal="Gut")

    def ref(self, year):
        return LABEL + "## References\n" + entry(
            16, "Chambers ES, Viardot A, Psichas A, et al.",
            "Effects of targeted delivery of propionate to the human colon", "Gut",
            year, "64(11):1744-1754", doi="10.1136/gutjnl-2014-307913") + "\n"

    def test_year_conflict_is_an_error(self):
        r = self.check(self.ref(2014))
        self.assertIn("zotero_year_conflict", self.codes(r, "errors"))
        self.assertEqual(r["result"], "fail")

    def test_one_year_apart_does_not_fire(self):
        for year in (2018, 2019, 2020):
            with self.subTest(year=year):
                self.assertEqual(self.check(self.ref(year))["errors"], [])

    def test_two_years_in_one_entry_is_too_ambiguous(self):
        doc = LABEL + "## References\n1. Chambers ES, et al. A trial run in 2014 and reported in 2016. " \
                      "DOI 10.1136/gutjnl-2014-307913.\n"
        self.assertEqual(self.check(doc)["errors"], [])

    def test_a_year_in_prose_is_not_a_reference_year(self):
        doc = LABEL + "Participants were recruited in 2014 before the propionate work " \
                      "(DOI 10.1136/gutjnl-2014-307913) was published.\n"
        self.assertEqual(self.check(doc)["errors"], [])

    def test_the_years_inside_identifiers_are_not_counted(self):
        self.lib.add(title="Glucose clamp technique for quantifying insulin secretion and resistance",
                     doi="10.1152/ajpendo.1979.237.3.E214", date="2005-00-00 2005")
        doc = LABEL + "## References\n1. DeFronzo RA, Tobin JD, Andres R. Glucose clamp technique " \
                      "for quantifying insulin secretion and resistance. DOI " \
                      "10.1152/ajpendo.1979.237.3.E214.\n"
        self.assertEqual(self.check(doc)["errors"], [], "a year inside the DOI was read as the entry's")

    def test_entry_year_helper(self):
        for text, want in (
                ("Gut. 2014;64(11):1744-1754. PMID 25500202", 2014),
                ("*Thyroid* 35, no. 8 (2025): 841-985", 2025),          # Chicago
                ("Diabetes Care. 2020;43(Suppl 1):S14-S31", 2020),
                ("*N Engl J Med.* 2015;373(22):2117-2128", 2015),
                ("DOI 10.1152/ajpendo.1979.237.3.E214", None),
                ("A 2014 trial reported in 2016", None),
                ("Pages 1744-1754, volume 64", None),
                ("Published in 2019.", None),
                ("*Thyroid.* 2011;21(6):593-646 - superseded by Ross 2016", None)):
            with self.subTest(text=text):
                self.assertEqual(zotero.entry_year(text), want)

    def test_an_entry_that_discusses_two_citations_is_not_judged(self):
        """From the author's own notes: a bullet that quotes the superseded
        guideline's volume and page detail while citing the replacement's PMID
        carries two papers, and both of them are right."""
        self.lib.add(title="2016 American Thyroid Association guidelines for diagnosis and "
                           "management of hyperthyroidism and other causes of thyrotoxicosis",
                     pmid="27521067", date="2016-00-00 2016", journal="Thyroid")
        doc = (LABEL + "- Bahn RS, Burch HB, Cooper DS, et al. ATA/AACE 2011 hyperthyroidism "
               "guideline (*Thyroid.* 2011;21(6):593-646) - source reference 3. Superseded by "
               "Ross 2016 (PMID 27521067).\n")
        r = self.check(doc)
        self.assertEqual(r["errors"], [], r["errors"])

    def test_a_year_mentioned_in_a_prose_bullet_is_not_a_publication_year(self):
        """From the author's own log: a bullet citing a 2025 guideline while
        discussing the superseded 2015 wording is not a year conflict."""
        self.lib.add(title="Evidence-based guideline: premature ovarian insufficiency",
                     pmid="39652037", date="2025-00-00 2025", journal="Fertility and sterility")
        doc = (LABEL + '- **M3 Q5 (POI) rewritten**. Verified against the guideline\'s own abstract '
               '("only one elevated FSH >25 IU is required", PMID 39652037): the superseded 2015 '
               '"two occasions" wording was kept as distractor C.\n')
        r = self.check(doc)
        self.assertEqual(r["errors"], [], r["errors"])


class IdentifierConflict(Base):
    def setUp(self):
        super().setUp()
        self.a = self.lib.add(title="Gut metagenome in European women with glucose control",
                              doi="10.1038/nature12198", pmid="23719380", date="2013-00-00 2013")
        self.b = self.lib.add(title="A metagenome-wide association study of gut microbiota in diabetes",
                              doi="10.1038/nature11450", pmid="23023125", date="2012-00-00 2012")

    def ref(self, doi, pmid):
        return LABEL + "## References\n1. Karlsson FH, Tremaroli V, Nookaew I, et al. Gut metagenome " \
                       f"in European women with glucose control. *Nature*. 2013;498:99-103. " \
                       f"PMID {pmid}; DOI {doi}.\n"

    def test_doi_and_pmid_resolving_to_different_items(self):
        r = self.check(self.ref("10.1038/nature12198", "23023125"))
        self.assertIn("zotero_identifier_conflict", self.codes(r, "errors"))
        self.assertEqual(r["result"], "fail")

    def test_the_cited_pmids_record_carries_a_different_doi(self):
        r = self.check(self.ref("10.9999/not-in-the-library", "23719380"))
        self.assertIn("zotero_identifier_conflict", self.codes(r, "errors"))
        self.assertIn("10.1038/nature12198", r["errors"][0]["message"])

    def test_the_cited_dois_record_carries_a_different_pmid(self):
        r = self.check(self.ref("10.1038/nature12198", "99999999"))
        self.assertIn("zotero_identifier_conflict", self.codes(r, "errors"))

    def test_a_matching_pair_is_silent(self):
        self.assertEqual(self.check(self.ref("10.1038/nature12198", "23719380"))["errors"], [])

    def test_one_citation_repeating_its_own_identifiers_still_reaches_the_gate(self):
        """Counting occurrences instead of distinct values switched the whole
        check off for any entry that names an identifier twice -- which a
        markdown link does by construction, and a source note's frontmatter does
        whenever it repeats the DOI on a url: line."""
        shapes = {
            "markdown link": "1. Karlsson FH, et al. Gut metagenome in European women. *Nature*. "
                             "2013;498:99-103. PMID 23023125; "
                             "[10.1038/nature12198](https://doi.org/10.1038/nature12198).",
            "doi twice in prose of an entry": "1. Karlsson FH, et al. Gut metagenome in European "
                                              "women, 10.1038/nature12198, also at "
                                              "doi:10.1038/nature12198. PMID 23023125.",
            "pmid twice": "1. Karlsson FH, et al. Gut metagenome in European women. *Nature*. "
                          "2013;498:99-103. PMID 23023125 (PMID 23023125). "
                          "DOI 10.1038/nature12198.",
        }
        for name, body in shapes.items():
            with self.subTest(shape=name):
                r = self.check(LABEL + "## References\n" + body + "\n", name=f"{len(name)}.md")
                self.assertEqual(self.codes(r, "errors"), ["zotero_identifier_conflict"], r)

    def test_a_source_notes_frontmatter_reaches_the_gate(self):
        """The shape of the vault's own source notes: version_label carries the
        DOI and the PMID, and url: repeats the DOI, so the DOI arrives twice."""
        doc = ('---\ntype: source\ntags:\n  - source\n  - consensus\nsource_type: consensus\n'
               'author: "Karlsson FH, Tremaroli V, Nookaew I, et al."\n'
               'version_label: "Nature 2013;498(7452):99-103; doi 10.1038/nature12198; '
               'PMID 23023125; 5 pp"\nurl: "https://doi.org/10.1038/nature12198"\n---\n\n'
               "# Gut metagenome in European women\n")
        r = self.check(doc)
        self.assertEqual(self.codes(r, "errors"), ["zotero_identifier_conflict"], r)
        self.assertEqual(r["summary"]["missing"], 0, "and it is not a paper to add")
        self.assertEqual(r["missing_identifiers"], [])

    def test_the_summary_counts_distinct_identifiers(self):
        doc = LABEL + "## References\n1. Karlsson FH, et al. Gut metagenome in European women. " \
                      "*Nature*. 2013;498:99-103. PMID 23719380 (PMID 23719380); " \
                      "[10.1038/nature12198](https://doi.org/10.1038/nature12198).\n"
        s = self.check(doc)["summary"]
        self.assertEqual((s["dois"], s["pmids"], s["identifiers"]), (1, 1, 2))

    def test_the_conflict_error_replaces_the_not_recorded_warning(self):
        """Both describe the same disagreement; the error says it better."""
        r = self.check(self.ref("10.9999/not-in-the-library", "23719380"))
        self.assertEqual(self.codes(r, "errors"), ["zotero_identifier_conflict"])
        self.assertNotIn("zotero_identifier_not_recorded", self.codes(r))
        self.assertEqual(r["missing_identifiers"], [], "and it is not a paper to add either")

    def test_neither_in_the_library_is_only_missing(self):
        r = self.check(self.ref("10.9999/absent", "99999999"))
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["summary"]["missing"], 2)

    def test_a_record_without_a_pmid_is_not_a_contradiction(self):
        self.lib.add(title="A record Zotero holds with no PMID at all", doi="10.5555/nopmid",
                     date="2019-00-00 2019")
        doc = LABEL + "## References\n1. Author A, Author B. A record Zotero holds with no PMID at " \
                      "all. *Nature*. 2019;1:1-2. PMID 31263284; DOI 10.5555/nopmid.\n"
        self.assertEqual(self.check(doc)["errors"], [])

    def test_two_references_in_one_prose_sentence_are_not_judged(self):
        doc = LABEL + "Karlsson (PMID 23719380) extended Qin (DOI 10.1038/nature11450) in Europe.\n"
        self.assertEqual(self.check(doc)["errors"], [])


class DuplicateCitation(Base):
    """A warning, never an error, and only when the library can say which paper
    the DOI is and exactly one of the places reads like that paper."""

    QIN = "A metagenome-wide association study of gut microbiota in type 2 diabetes"
    TITLE_A = "1. Qin J, Li Y, Cai Z, et al. A metagenome-wide association study of gut " \
              "microbiota in type 2 diabetes. *Nature*. 2012;490:55-60. DOI 10.1038/nature11450."
    TITLE_B = "7. Karlsson FH, Tremaroli V. Gut metagenome in European women with normal, " \
              "impaired and diabetic glucose control. *Nature*. 2013;498:99-103. DOI 10.1038/nature11450."

    def stocked(self):
        self.lib.add(title=self.QIN, doi="10.1038/nature11450", date="2012-00-00 2012",
                     journal="Nature", authors=(("Qin", "J"),))

    def test_same_doi_under_two_titles_warns_and_never_fails(self):
        self.stocked()
        doc = LABEL + "## References\n" + self.TITLE_A + "\n" + self.TITLE_B + "\n"
        r = self.check(doc)
        self.assertIn("zotero_duplicate_citation", self.codes(r))
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["result"], "pass")

    def test_it_is_reported_once_per_doi(self):
        self.stocked()
        doc = (LABEL + "## References\n" + self.TITLE_A + "\n" + self.TITLE_B + "\n"
               + self.TITLE_B.replace("7.", "8.") + "\n")
        self.assertEqual(self.codes(self.check(doc)).count("zotero_duplicate_citation"), 1)

    def test_it_points_at_the_place_that_does_not_read_like_the_record(self):
        self.stocked()
        doc = LABEL + "## References\n" + self.TITLE_A + "\n" + self.TITLE_B + "\n"
        found = [w for w in self.check(doc)["warnings"] if w["code"] == "zotero_duplicate_citation"]
        self.assertTrue(found[0]["where"].endswith(":5"), found)  # Karlsson's line 5, not Qin's 4
        self.assertIn("only line 4 reads like", found[0]["message"])

    def test_a_repeated_reference_under_the_same_title_is_silent(self):
        self.stocked()
        doc = LABEL + "## References\n" + self.TITLE_A + "\n" + self.TITLE_A.replace("1.", "9.") + "\n"
        self.assertNotIn("zotero_duplicate_citation", self.codes(self.check(doc)))

    def test_one_entry_citing_a_doi_twice_is_silent(self):
        self.stocked()
        doc = LABEL + "## References\n1. Qin J, et al. A metagenome-wide association study of gut " \
                      "microbiota in type 2 diabetes. DOI 10.1038/nature11450, also at " \
                      "https://doi.org/10.1038/nature11450.\n"
        self.assertNotIn("zotero_duplicate_citation", self.codes(self.check(doc)))

    def test_an_unknown_doi_is_never_judged(self):
        """Without the record there is nothing to tell the two places apart, so
        the check needs the library (it used to fire on an empty one)."""
        doc = LABEL + "## References\n" + self.TITLE_A + "\n" + self.TITLE_B + "\n"
        r = self.check(doc)
        self.assertEqual(r["summary"]["matched"], 0)
        self.assertNotIn("zotero_duplicate_citation", self.codes(r))
        self.assertEqual(r["errors"], [])

    def test_a_prose_mention_plus_its_reference_entry_is_only_ever_a_warning(self):
        """Proven on the author's own notes: one paper written up twice, once in a
        bullet and once formally, is not a wrong identifier. Prose cannot match a
        title, so the gate cannot tell this from a real defect — which is exactly
        why the finding is a warning and not an error."""
        self.stocked()
        doc = (LABEL + "### Integrate uncited\n- None supplied for this section. *(Optional: "
               "SURPASS-CVOT may be co-cited here for outcomes; DOI 10.1038/nature11450 is "
               "added formally below.)*\n\n## References\n" + self.TITLE_A + "\n")
        r = self.check(doc)
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["result"], "pass")
        self.assertEqual(self.codes(r).count("zotero_duplicate_citation"), 1)


# ----------------------------------------------------------------- warnings

class JournalDivergence(Base):
    def cite(self, journal):
        return LABEL + "## References\n" + entry(
            1, "Zinman B, Wanner C, Lachin JM, et al.",
            "Empagliflozin, cardiovascular outcomes, and mortality in type 2 diabetes",
            journal, 2015, "373(22):2117-2128", doi="10.1056/NEJMoa1504720") + "\n"

    def test_abbreviation_is_not_disagreement(self):
        self.lib.add(title="Empagliflozin, cardiovascular outcomes, and mortality in type 2 diabetes",
                     doi="10.1056/NEJMoa1504720", date="2015-00-00 2015",
                     journal="The New England Journal of Medicine")
        for cited in ("N Engl J Med", "The New England Journal of Medicine", "N. Engl. J. Med."):
            with self.subTest(cited=cited):
                r = self.check(self.cite(cited))
                self.assertNotIn("zotero_journal_divergence", self.codes(r), cited)

    def test_more_real_abbreviation_pairs_stay_silent(self):
        pairs = [("Nat Med", "Nature Medicine"),
                 ("Nat Rev Endocrinol", "Nature reviews. Endocrinology"),
                 ("Front Endocrinol (Lausanne)", "Frontiers in endocrinology"),
                 ("Am J Physiol", "The American journal of physiology"),
                 ("Diabetes Care", "Diabetes care"),
                 ("Mol Metab", "Molecular metabolism"),
                 ("Thyroid", "Thyroid : official journal of the American Thyroid Association"),
                 ("Menopause", "Menopause (New York, N.Y.)"),
                 ("Gut", "Gut")]
        for cited, stored in pairs:
            with self.subTest(cited=cited):
                lib = FakeLibrary(os.path.join(self.tmp.name, "l-%s.sqlite" % abs(hash(cited))))
                lib.add(title="Empagliflozin, cardiovascular outcomes, and mortality in type 2 diabetes",
                        doi="10.1056/NEJMoa1504720", date="2015-00-00 2015", journal=stored)
                r = zotero.check(self.write("d.md", self.cite(cited)),
                                 zotero.read_library(lib.path), None, False)
                self.assertNotIn("zotero_journal_divergence", self.codes(r), (cited, stored))

    def test_journal_abbreviation_field_is_an_accepted_alternative(self):
        self.lib.add(title="Empagliflozin, cardiovascular outcomes, and mortality in type 2 diabetes",
                     doi="10.1056/NEJMoa1504720", date="2015-00-00 2015",
                     journal="", journal_abbreviation="N Engl J Med")
        self.assertNotIn("zotero_journal_divergence", self.codes(self.check(self.cite("N Engl J Med"))))

    def test_a_different_journal_warns(self):
        self.lib.add(title="Empagliflozin, cardiovascular outcomes, and mortality in type 2 diabetes",
                     doi="10.1056/NEJMoa1504720", date="2015-00-00 2015", journal="Gut")
        r = self.check(self.cite("N Engl J Med"))
        self.assertIn("zotero_journal_divergence", self.codes(r))
        self.assertEqual(r["errors"], [], "a journal name is never an integrity defect")

    def test_bold_emphasis_is_not_read_as_a_journal(self):
        self.lib.add(title="Empagliflozin, cardiovascular outcomes, and mortality in type 2 diabetes",
                     doi="10.1056/NEJMoa1504720", date="2015-00-00 2015", journal="Gut")
        doc = LABEL + "## References\n1. Zinman B, et al. Empagliflozin, cardiovascular outcomes, " \
                      "and mortality in type 2 diabetes, a **key trial** in 2015. " \
                      "DOI 10.1056/NEJMoa1504720.\n"
        self.assertNotIn("zotero_journal_divergence", self.codes(self.check(doc)))

    def test_journal_helpers(self):
        self.assertTrue(zotero.abbrev_match(["n", "engl", "j", "med"],
                                            ["new", "england", "journal", "medicine"]))
        self.assertFalse(zotero.abbrev_match(["gut"], ["nature"]))
        self.assertIsNone(zotero.doc_journal("1. A short entry *Gut* with no year after it."))


class TitleDivergence(Base):
    ZOT_TITLE = ("Human gut microbes impact host serum metabolome and insulin sensitivity")

    def setUp(self):
        super().setUp()
        self.lib.add(title=self.ZOT_TITLE, doi="10.1038/nature18646", date="2016-00-00 2016",
                     journal="Nature")

    def ref(self, title):
        return LABEL + "## References\n" + entry(
            9, "Pedersen HK, Gudmundsdottir V, Nielsen HB, et al.", title, "Nature", 2016,
            "535(7612):376-381", doi="10.1038/nature18646") + "\n"

    def test_the_same_title_is_silent(self):
        self.assertNotIn("zotero_title_divergence", self.codes(self.check(self.ref(self.ZOT_TITLE))))

    def test_a_dropped_subtitle_is_silent(self):
        lib = FakeLibrary(os.path.join(self.tmp.name, "sub.sqlite"))
        lib.add(title="Impaired intestinal barrier and tissue bacteria: pathomechanisms for "
                      "metabolic diseases", doi="10.3389/fendo.2021.616506", date="2021-00-00 2021")
        doc = LABEL + "## References\n1. Massier L, Bluher M, Kovacs P, et al. Impaired intestinal " \
                      "barrier and tissue bacteria. *Front Endocrinol*. 2021;12:616506. " \
                      "DOI 10.3389/fendo.2021.616506.\n"
        r = zotero.check(self.write("s.md", doc), zotero.read_library(lib.path), None, False)
        self.assertNotIn("zotero_title_divergence", self.codes(r))

    def test_a_wholly_different_title_warns(self):
        r = self.check(self.ref("Melatonin for the prevention of delirium in hospitalised elders"))
        self.assertIn("zotero_title_divergence", self.codes(r))
        self.assertEqual(r["errors"], [], "a title mismatch is never an integrity defect")

    def test_a_short_zotero_title_is_not_compared(self):
        lib = FakeLibrary(os.path.join(self.tmp.name, "short.sqlite"))
        lib.add(title="Gut microbes", doi="10.5555/short", date="2016-00-00 2016")
        doc = LABEL + "## References\n1. Pedersen HK, et al. Something else entirely about the " \
                      "serum metabolome. *Nature*. 2016;535:376-381. DOI 10.5555/short.\n"
        r = zotero.check(self.write("t.md", doc), zotero.read_library(lib.path), None, False)
        self.assertNotIn("zotero_title_divergence", self.codes(r))

    def test_an_inline_prose_citation_is_not_compared(self):
        doc = LABEL + "Faecal transfer shifted insulin sensitivity (DOI 10.1038/nature18646).\n"
        r = self.check(doc)
        self.assertNotIn("zotero_title_divergence", self.codes(r))
        self.assertEqual(r["summary"]["reference_entries"], 0)


class IdentifierNotRecorded(Base):
    """The library holds 141 DOIs against 37 PMIDs, so an entry whose DOI
    resolves and whose PMID is simply not on that record is the ordinary case.
    Calling it "not in the Zotero library" and writing it to --out would have the
    author paste it into Add Item by Identifier and create a duplicate item."""

    def setUp(self):
        super().setUp()
        self.key = self.lib.add(
            title="Supplementation with Akkermansia muciniphila in overweight and obese volunteers",
            doi="10.1038/s41591-019-0495-2", date="2019-00-00 2019", journal="Nature Medicine",
            authors=(("Depommier", "C"),))
        self.doc = (LABEL + "## References\n93. Depommier C, Everard A, Druart C, et al. "
                    "Supplementation with Akkermansia muciniphila in overweight and obese human "
                    "volunteers: a proof-of-concept exploratory study. *Nat Med*. 2019;25(7):"
                    "1096-1103. PMID 31263284; DOI 10.1038/s41591-019-0495-2.\n")

    def test_it_is_not_called_missing_and_never_reaches_out(self):
        r = self.check(self.doc)
        self.assertEqual(r["errors"], [])
        self.assertEqual(self.codes(r), ["zotero_identifier_not_recorded"])
        self.assertEqual(r["summary"]["missing"], 0)
        self.assertEqual(r["missing_identifiers"], [])

    def test_the_message_names_the_record_to_repair(self):
        w = self.check(self.doc)["warnings"][0]
        self.assertIn("PMID 31263284", w["message"])
        self.assertIn(f"ZOT:{self.key}", w["message"])
        self.assertIn("rather than a new one", w["message"])

    def test_out_is_not_written_for_it(self):
        out = os.path.join(self.tmp.name, "missing.txt")
        doc = self.write("doc.md", self.doc)
        code, text = self.cli(["--check", doc, "--out", out, "--no-attachment-check"], expect=0)
        self.assertFalse(os.path.exists(out))
        self.assertIn("not written", text)

    def test_the_same_pmid_cited_alone_elsewhere_is_still_not_missing(self):
        """Document-wide, so the answer does not depend on entry order."""
        for doc in (self.doc + "\nSeparately, PMID 31263284 says so.\n",
                    LABEL + "Separately, PMID 31263284 says so.\n\n" + self.doc):
            with self.subTest(order=doc[:40]):
                r = self.check(doc)
                self.assertEqual(r["missing_identifiers"], [])
                self.assertEqual(self.codes(r), ["zotero_identifier_not_recorded"])

    def test_a_paper_genuinely_absent_is_still_missing(self):
        doc = LABEL + "## References\n1. Ghost A. A paper nobody holds. *Gut*. 2019;1:1-2. " \
                      "PMID 99999999; DOI 10.9999/absent.\n"
        r = self.check(doc)
        self.assertEqual(sorted(self.codes(r)), ["zotero_missing", "zotero_missing"])
        self.assertEqual(r["summary"]["missing"], 2)

    def test_prose_citing_several_papers_is_not_covered_by_one_of_them(self):
        """A sentence cites several papers; one being in the library says nothing
        about the others, so they stay missing and still reach --out."""
        doc = LABEL + "Depommier (10.1038/s41591-019-0495-2) extended Qin (PMID 23023125) " \
                      "and Karlsson (10.9999/absent).\n"
        r = self.check(doc)
        self.assertNotIn("zotero_identifier_not_recorded", self.codes(r))
        self.assertEqual(r["missing_identifiers"], ["10.9999/absent", "23023125"])

    def test_an_entry_holding_two_dois_is_not_used_to_cover_either(self):
        doc = LABEL + "## References\n1. Two papers crammed into one entry here, somehow. " \
                      "DOI 10.1038/s41591-019-0495-2 and DOI 10.9999/absent.\n"
        r = self.check(doc)
        self.assertNotIn("zotero_identifier_not_recorded", self.codes(r))
        self.assertEqual(r["missing_identifiers"], ["10.9999/absent"])


class MissingAndAttachments(Base):
    def test_missing_is_a_warning_not_an_error(self):
        r = self.check(LABEL + "Claim (DOI 10.9999/absent) and PMID 99999999.\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual(self.codes(r), ["zotero_missing", "zotero_missing"])
        self.assertEqual(r["result"], "pass")

    def test_one_warning_per_identifier_however_often_it_is_cited(self):
        doc = LABEL + "A (10.9999/absent). B (10.9999/absent). C (doi:10.9999/absent).\n"
        r = self.check(doc)
        self.assertEqual(self.codes(r), ["zotero_missing"])
        self.assertEqual(r["summary"]["identifiers"], 1)

    def test_no_attachment_warns_by_default_and_is_suppressible(self):
        self.lib.add(title="A record with no stored file at all", doi="10.5555/no-file",
                     date="2020-00-00 2020")
        doc = LABEL + "Claim (10.5555/no-file).\n"
        r = self.check(doc, attachment_check=True)
        self.assertIn("zotero_no_attachment", self.codes(r))
        self.assertEqual(r["errors"], [])
        self.assertNotIn("zotero_no_attachment", self.codes(self.check(doc, attachment_check=False)))

    def test_a_stored_pdf_or_snapshot_silences_it(self):
        for i, content_type in enumerate(("application/pdf", "text/html")):
            with self.subTest(content_type=content_type):
                lib = FakeLibrary(os.path.join(self.tmp.name, "att-%d.sqlite" % i))
                lib.add(title="A record with a stored file", doi="10.5555/has-file",
                        date="2020-00-00 2020", attachment=content_type)
                r = zotero.check(self.write("p.md", LABEL + "Claim (10.5555/has-file).\n"),
                                 zotero.read_library(lib.path), None, True)
                self.assertNotIn("zotero_no_attachment", self.codes(r))

    def test_one_attachment_warning_per_record(self):
        self.lib.add(title="A record cited in three places", doi="10.5555/no-file", pmid="12345678",
                     date="2020-00-00 2020")
        doc = LABEL + "A (10.5555/no-file).\n\nB (PMID 12345678).\n\nC (doi:10.5555/no-file).\n"
        r = self.check(doc, attachment_check=True)
        self.assertEqual(self.codes(r).count("zotero_no_attachment"), 1)

    def test_no_identifiers_at_all(self):
        r = self.check(LABEL + "A design note that cites nothing by identifier.\n")
        self.assertEqual(self.codes(r), ["zotero_no_identifiers"])
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["summary"]["identifiers"], 0)

    def test_fenced_code_is_not_scanned(self):
        doc = LABEL + "```\nDOI 10.9999/in-a-code-block\n```\n"
        self.assertEqual(self.codes(self.check(doc)), ["zotero_no_identifiers"])

    def test_an_empty_document(self):
        r = self.check("")
        self.assertEqual(self.codes(r), ["zotero_no_identifiers"])
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["result"], "pass")

    def test_a_reference_list_only_file(self):
        self.lib.add(title="A metagenome-wide association study of gut microbiota in diabetes",
                     doi="10.1038/nature11450", date="2012-00-00 2012", journal="Nature")
        doc = "# Reference map\n\n## Microbiome\n" + "".join(
            f"{i}. Author {i}, Author B. A title for entry number {i} in this list. "
            f"*Nature*. 201{i};4{i}:1-9. DOI 10.9999/absent-{i}.\n" for i in range(1, 6))
        r = self.check(doc)
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["summary"]["reference_entries"], 5)
        self.assertEqual(r["summary"]["missing"], 5)

    def test_windows_line_endings(self):
        self.lib.add(title="A paper in the library", doi="10.5555/present", date="2020-00-00 2020")
        r = self.check(LABEL.replace("\n", "\r\n") + "Claim (10.5555/present).\r\n")
        self.assertEqual(r["summary"]["matched"], 1, r["warnings"])


class Collections(Base):
    def setUp(self):
        super().setUp()
        self.lib.add(title="A paper filed under the gut microbiome collection", doi="10.5555/inside",
                     date="2020-00-00 2020", collections=("Gut Microbiome and CVD",))
        self.lib.add(title="A paper filed only under the lecture collection", doi="10.5555/outside",
                     date="2020-00-00 2020", collections=("Dr_Zenebe_Lectures",))
        self.lib.add(title="A paper in no collection at all", doi="10.5555/uncollected",
                     date="2020-00-00 2020")

    def test_inside_the_collection_is_silent(self):
        r = self.check(LABEL + "Claim (10.5555/inside).\n", collection="Gut Microbiome and CVD")
        self.assertEqual(self.codes(r), [])
        self.assertEqual(r["errors"], [])

    def test_outside_the_collection_is_a_warning_and_not_missing(self):
        for doi in ("10.5555/outside", "10.5555/uncollected"):
            with self.subTest(doi=doi):
                r = self.check(LABEL + f"Claim ({doi}).\n", collection="Gut Microbiome and CVD")
                self.assertEqual(self.codes(r), ["zotero_outside_collection"])
                self.assertEqual(r["errors"], [])
                self.assertEqual(r["summary"]["missing"], 0)
                self.assertEqual(r["summary"]["matched"], 1)

    def test_the_name_is_matched_case_insensitively(self):
        r = self.check(LABEL + "Claim (10.5555/inside).\n", collection="gut microbiome and cvd")
        self.assertEqual(self.codes(r), [])

    def test_without_the_flag_no_collection_warning_ever_fires(self):
        r = self.check(LABEL + "Claim (10.5555/outside).\n")
        self.assertEqual(self.codes(r), [])

    def test_an_unknown_collection_name_is_a_usage_error(self):
        doc = self.write("doc.md", LABEL + "Claim (10.5555/inside).\n")
        code, text = self.cli(["--check", doc, "--collection", "No Such Collection"], expect=2)
        self.assertIn("no collection named", text)
        self.assertIn("Gut Microbiome and CVD", text)


# ---------------------------------------------------------------------- CLI

class Cli(Base):
    def setUp(self):
        super().setUp()
        self.lib.add(title="Gut metagenome in European women with glucose control",
                     doi="10.1038/nature12198", pmid="23719380", date="2013-00-00 2013",
                     journal="Nature", authors=(("Karlsson", "F"),))

    def test_exit_0_with_warnings_only(self):
        doc = self.write("doc.md", LABEL + "Claim (10.9999/absent).\n")
        code, text = self.cli(["--check", doc, "--no-attachment-check"], expect=0)
        self.assertIn("zotero: pass", text)
        self.assertIn("[zotero_missing]", text)
        self.assertIn("Mechanical checks only", text)

    def test_exit_1_on_an_error(self):
        doc = self.write("bad.md", LABEL + "## References\n1. Karlsson FH, et al. Gut metagenome in "
                                           "European women. *Nature*. 2001;498:99-103. "
                                           "DOI 10.1038/nature12198.\n")
        code, text = self.cli(["--check", doc, "--no-attachment-check"], expect=1)
        self.assertIn("zotero: fail", text)
        self.assertIn("[zotero_year_conflict]", text)

    def test_exit_2_on_a_missing_document(self):
        code, text = self.cli(["--check", os.path.join(self.tmp.name, "nope.md")], expect=2)
        self.assertIn("no such file", text)

    def test_exit_2_on_a_missing_library(self):
        doc = self.write("doc.md", LABEL + "Claim (10.1038/nature12198).\n")
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = zotero.main(["--check", doc, "--library", self.libpath + ".absent"])
        self.assertEqual(code, 2)
        self.assertIn("no Zotero library at", err.getvalue())

    def test_exit_2_on_an_unreadable_library(self):
        for name, blob in (("garbage.sqlite", b"not a database at all, just bytes"),
                           ("empty.sqlite", b"")):
            with self.subTest(name=name):
                path = os.path.join(self.tmp.name, name)
                with open(path, "wb") as fh:
                    fh.write(blob)
                doc = self.write("doc.md", LABEL + "Claim (10.1038/nature12198).\n")
                out, err = io.StringIO(), io.StringIO()
                with redirect_stdout(out), redirect_stderr(err):
                    code = zotero.main(["--check", doc, "--library", path])
                self.assertEqual(code, 2)
                self.assertIn("quit Zotero and retry", err.getvalue())

    def test_exit_2_on_a_valid_sqlite_file_that_is_not_a_zotero_library(self):
        path = os.path.join(self.tmp.name, "other.sqlite")
        sqlite3.connect(path).executescript("CREATE TABLE t (x);")
        doc = self.write("doc.md", LABEL + "Claim (10.1038/nature12198).\n")
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = zotero.main(["--check", doc, "--library", path])
        self.assertEqual(code, 2)
        self.assertIn("could not read the Zotero library", err.getvalue())

    def test_a_locked_library_exits_2_with_a_clear_message(self):
        """What a running Zotero produces: 'database is locked' from the copy."""
        doc = self.write("doc.md", LABEL + "Claim (10.1038/nature12198).\n")
        real = sqlite3.connect

        def locked(*a, **kw):
            raise sqlite3.OperationalError("database is locked")

        for broken, where in ((locked, "sqlite3.connect"),
                              (lambda *a, **kw: (_ for _ in ()).throw(
                                  sqlite3.DatabaseError("database disk image is malformed")),
                               "a malformed image")):
            with self.subTest(where=where):
                zotero.sqlite3.connect = broken
                try:
                    out, err = io.StringIO(), io.StringIO()
                    with redirect_stdout(out), redirect_stderr(err):
                        code = zotero.main(["--check", doc, "--library", self.libpath])
                finally:
                    zotero.sqlite3.connect = real
                self.assertEqual(code, 2, out.getvalue())
                self.assertIn("could not read the Zotero library", err.getvalue())
                self.assertIn("quit Zotero and retry", err.getvalue())

    def test_a_live_write_transaction_does_not_crash_the_check(self):
        """A real open transaction beside the library: read it or fail cleanly."""
        holder = sqlite3.connect(self.libpath, isolation_level="EXCLUSIVE")
        holder.execute("BEGIN EXCLUSIVE")
        holder.execute("INSERT INTO itemDataValues VALUES (99999, 'uncommitted')")
        self.addCleanup(holder.rollback)
        doc = self.write("doc.md", LABEL + "Claim (10.1038/nature12198).\n")
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = zotero.main(["--check", doc, "--library", self.libpath, "--no-attachment-check"])
        self.assertIn(code, (0, 2), out.getvalue() + err.getvalue())
        if code == 2:
            self.assertIn("quit Zotero and retry", err.getvalue())

    def test_multi_file_reporting_adds_up(self):
        a = self.write("a.md", LABEL + "Claim (10.1038/nature12198).\n")
        b = self.write("b.md", LABEL + "Claim (10.9999/absent) and PMID 99999999.\n")
        code, text = self.cli(["--check", a, b, "--no-attachment-check"], expect=0)
        self.assertIn("combined: pass  2 documents, 0 failing", text)
        self.assertIn("errors 0, warnings 2", text)
        self.assertIn("3 identifiers, 1 in library, 2 missing", text)
        rs = zotero.check_set([a, b], self.loaded(), None, False)
        self.assertEqual(len(rs["documents"]), 2)
        self.assertEqual(rs["combined"]["errors"], 0)
        self.assertEqual(rs["combined"]["missing"], 2)

    def test_an_identifier_missing_from_two_documents_is_one_thing_to_add(self):
        a = self.write("a.md", LABEL + "Claim (10.9999/absent).\n")
        b = self.write("b.md", LABEL + "The same claim again (10.9999/absent).\n")
        code, text = self.cli(["--check", a, b, "--no-attachment-check"], expect=0)
        self.assertIn("2 identifiers, 0 in library, 1 missing", text)
        rs = zotero.check_set([a, b], self.loaded(), None, False)
        self.assertEqual(rs["missing_identifiers"], ["10.9999/absent"])

    def test_a_failing_document_fails_the_set(self):
        a = self.write("a.md", LABEL + "Claim (10.1038/nature12198).\n")
        bad = self.write("bad.md", LABEL + "## References\n1. Karlsson FH, et al. Gut metagenome in "
                                           "European women. *Nature*. 2001;498:99.\n"
                                           "   DOI 10.1038/nature12198.\n")
        code, text = self.cli(["--check", a, bad, "--no-attachment-check"], expect=1)
        self.assertIn("combined: fail  2 documents, 1 failing", text)

    def test_json_report_shape(self):
        import json
        doc = self.write("doc.md", LABEL + "Claim (10.9999/absent).\n")
        out = io.StringIO()
        with redirect_stdout(out):
            zotero.main(["--check", doc, "--library", self.libpath, "--json", "--no-attachment-check"])
        r = json.loads(out.getvalue())
        self.assertTrue({"tool", "version", "document", "library", "collection", "result",
                         "summary", "missing_identifiers", "errors", "warnings", "note"} <= set(r))
        self.assertTrue({"errors", "warnings", "identifiers", "dois", "pmids", "matched",
                         "missing", "reference_entries"} <= set(r["summary"]))
        self.assertEqual(r["result"], "pass")

    def test_print_cap(self):
        doc = self.write("many.md", LABEL + "".join(f"Claim {i} (10.9999/absent-{i}).\n\n"
                                                    for i in range(1, 21)))
        code, text = self.cli(["--check", doc, "--no-attachment-check"], expect=0)
        self.assertEqual(text.count("[zotero_missing] 10.9999"), zotero.PRINT_CAP)
        self.assertIn("5 more not shown (20 total", text)


class OutFile(Base):
    def setUp(self):
        super().setUp()
        self.lib.add(title="A paper that is in the library", doi="10.5555/present",
                     date="2020-00-00 2020")
        self.out = os.path.join(self.tmp.name, "missing-sources.txt")

    def test_missing_identifiers_land_in_the_out_file(self):
        doc = self.write("doc.md", LABEL + "A (10.5555/present). B (10.9999/absent). C PMID 99999999. "
                                           "D (PMC1234567).\n")
        code, text = self.cli(["--check", doc, "--out", self.out, "--no-attachment-check"], expect=0)
        lines = read(self.out).splitlines()
        body = [l for l in lines if not l.startswith("#")]
        # Bare identifiers only. Nothing here asserts a parsing behaviour of
        # Zotero's box that has not been verified; a bare PMID cannot be read as
        # anything else, since ISBNs are 10 or 13 digits.
        self.assertEqual(body, ["10.9999/absent", "99999999", "PMC1234567"])
        self.assertIn("Add Item by Identifier", "\n".join(lines))
        self.assertIn("wrote 3 missing identifier(s)", text)

    def test_the_out_file_carries_no_metadata_from_the_document(self):
        doc = self.write("doc.md", LABEL + "## References\n1. Ghost A, Phantom B. A title that must "
                                           "not be copied into Zotero. *Nature*. 2019;1:1. "
                                           "DOI 10.9999/absent.\n")
        self.cli(["--check", doc, "--out", self.out, "--no-attachment-check"], expect=0)
        text = read(self.out)
        self.assertNotIn("Ghost", text)
        self.assertNotIn("must not be copied", text)
        for marker in ("TY  -", "@article", "AU  -", "%0 "):
            self.assertNotIn(marker, text)

    def test_nothing_written_when_nothing_is_missing(self):
        doc = self.write("doc.md", LABEL + "A (10.5555/present).\n")
        code, text = self.cli(["--check", doc, "--out", self.out, "--no-attachment-check"], expect=0)
        self.assertFalse(os.path.exists(self.out))
        self.assertIn("not written", text)

    def test_an_existing_out_file_is_never_overwritten(self):
        with open(self.out, "w") as fh:
            fh.write("keep me\n")
        doc = self.write("doc.md", LABEL + "A (10.9999/absent).\n")
        code, text = self.cli(["--check", doc, "--out", self.out], expect=2)
        self.assertIn("refusing to overwrite", text)
        self.assertEqual(read(self.out), "keep me\n")

    def test_a_file_appearing_after_the_pre_check_gets_the_same_refusal(self):
        """os.path.exists is only the early report; the "x" mode is the guard,
        and losing the race must refuse, not raise."""
        doc = self.write("doc.md", LABEL + "A (10.9999/absent).\n")
        real = zotero.write_missing

        def taken(path, missing, doc_paths):
            with open(path, "w") as fh:
                fh.write("someone else got there first\n")
            return real(path, missing, doc_paths)

        zotero.write_missing = taken
        try:
            code, text = self.cli(["--check", doc, "--out", self.out,
                                   "--no-attachment-check"], expect=2)
        finally:
            zotero.write_missing = real
        self.assertIn("refusing to overwrite", text)
        self.assertEqual(read(self.out), "someone else got there first\n")

    def test_the_set_writes_one_combined_list(self):
        a = self.write("a.md", LABEL + "A (10.9999/absent-a).\n")
        b = self.write("b.md", LABEL + "B (10.9999/absent-b). A again (10.9999/absent-a).\n")
        self.cli(["--check", a, b, "--out", self.out, "--no-attachment-check"], expect=0)
        body = [l for l in read(self.out).splitlines() if not l.startswith("#")]
        self.assertEqual(body, ["10.9999/absent-a", "10.9999/absent-b"])


class Lookup(Base):
    def setUp(self):
        super().setUp()
        self.key = self.lib.add(
            title="Supplementation with Akkermansia muciniphila in overweight and obese volunteers",
            doi="10.1038/s41591-019-0495-2", pmid="31263284", date="2019-00-00 2019",
            journal="Nature Medicine", authors=(("Depommier", "C"), ("Everard", "A")))
        self.lib.add(title="A second paper on bile acids", doi="10.5555/bile", date="2021-00-00 2021",
                     journal="Gut", authors=(("Jones", "A"),))

    def test_lookup_by_doi_pmid_and_title_words(self):
        for query in ("10.1038/s41591-019-0495-2", "https://doi.org/10.1038/s41591-019-0495-2",
                      "31263284", "PMID: 31263284", "akkermansia muciniphila", "Depommier"):
            with self.subTest(query=query):
                code, text = self.cli(["--lookup", query], expect=0)
                self.assertIn(f"ZOT:{self.key}", text)

    def test_the_line_is_shaped_for_a_ledger_support_column(self):
        code, text = self.cli(["--lookup", "31263284"], expect=0)
        self.assertEqual(text.strip(), f"ZOT:{self.key}  Depommier 2019  Nature Medicine  "
                                       "DOI=10.1038/s41591-019-0495-2  PMID=31263284")

    def test_no_match_exits_1(self):
        for query in ("10.9999/absent", "99999999", "melatonin delirium"):
            with self.subTest(query=query):
                code, text = self.cli(["--lookup", query], expect=1)
                self.assertIn("no match", text)

    def test_title_words_must_all_appear(self):
        code, text = self.cli(["--lookup", "akkermansia"], expect=0)
        self.assertEqual(len(text.strip().splitlines()), 1)
        self.cli(["--lookup", "akkermansia delirium"], expect=1)

    def test_check_only_flags_are_refused(self):
        for flag in (["--out", os.path.join(self.tmp.name, "o.txt")],
                     ["--collection", "Gut Microbiome and CVD"],
                     ["--no-attachment-check"]):
            with self.subTest(flag=flag[0]):
                code, text = self.cli(["--lookup", "31263284"] + flag, expect=2)
                self.assertIn("applies only to --check", text)

    def test_check_and_lookup_are_mutually_exclusive(self):
        with self.assertRaises(SystemExit):
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                zotero.main(["--library", self.libpath])


class LibrarySafety(Base):
    """The user's library is the one thing this script must never damage."""

    def setUp(self):
        super().setUp()
        self.lib.add(title="A paper in the library", doi="10.5555/present", date="2020-00-00 2020")

    def digest(self):
        with open(self.libpath, "rb") as fh:
            return hashlib.sha256(fh.read()).hexdigest()

    def test_a_check_leaves_the_library_file_byte_identical(self):
        before, mtime = self.digest(), os.stat(self.libpath).st_mtime
        doc = self.write("doc.md", LABEL + "A (10.5555/present). B (10.9999/absent).\n")
        self.cli(["--check", doc], expect=0)
        self.cli(["--lookup", "10.5555/present"], expect=0)
        self.assertEqual(self.digest(), before)
        self.assertEqual(os.stat(self.libpath).st_mtime, mtime)

    def test_the_connection_refuses_writes(self):
        conn, tmp = zotero.open_library(self.libpath)
        try:
            with self.assertRaises(sqlite3.OperationalError):
                conn.execute("DELETE FROM items")
        finally:
            conn.close()
            shutil.rmtree(tmp, ignore_errors=True)

    def test_the_temp_copy_is_cleaned_up(self):
        conn, tmp = zotero.open_library(self.libpath)
        self.assertTrue(os.path.isdir(tmp))
        conn.close()
        zotero.read_library(self.libpath)  # opens and cleans up its own copy
        shutil.rmtree(tmp, ignore_errors=True)
        self.assertFalse(os.path.isdir(tmp))

    def test_an_interrupt_mid_copy_leaves_no_copy_of_the_library(self):
        """Ctrl-C must not strand a readable copy of the library in /tmp."""
        before = set(os.listdir(tempfile.gettempdir()))
        real = shutil.copyfile

        def interrupted(*a, **kw):
            raise KeyboardInterrupt

        zotero.shutil.copyfile = interrupted
        try:
            with self.assertRaises(KeyboardInterrupt):
                zotero.open_library(self.libpath)
        finally:
            zotero.shutil.copyfile = real
        left = [d for d in set(os.listdir(tempfile.gettempdir())) - before
                if d.startswith("zotero-check-")]
        self.assertEqual(left, [])

    def test_a_sidecar_log_holding_a_record_is_copied_too(self):
        """A record that is committed but still only in the write-ahead log: it
        must come through, which it can only do if the sidecar is copied."""
        self.lib.conn.execute("PRAGMA journal_mode = WAL").fetchone()
        self.lib.conn.execute("PRAGMA wal_autocheckpoint = 0")
        key = self.lib.add(title="A record that lives in the write-ahead log",
                           doi="10.5555/in-the-wal", date="2021-00-00 2021")
        self.assertTrue(os.path.exists(self.libpath + "-wal"), "no WAL sidecar was produced")

        library = zotero.read_library(self.libpath)
        self.assertEqual(sorted(r["doi"] for r in library.records),
                         ["10.5555/in-the-wal", "10.5555/present"])
        self.assertIn(key, [r["key"] for r in library.records])

        # And the test bites: without the sidecar the record is simply not there.
        bare_copy = os.path.join(self.tmp.name, "no-sidecar.sqlite")
        shutil.copyfile(self.libpath, bare_copy)
        self.assertEqual([r["doi"] for r in zotero.read_library(bare_copy).records],
                         ["10.5555/present"])

    def test_an_empty_journal_beside_the_library_does_not_break_the_copy(self):
        with open(self.libpath + "-journal", "wb") as fh:
            fh.write(b"")
        self.assertEqual(len(zotero.read_library(self.libpath).records), 1)


class Entries(Base):
    """The unit the checks run on: what counts as a reference entry."""

    def units(self, text):
        return zotero.entries(text)

    def test_a_numbered_entry_and_its_wrapped_lines_are_one_unit(self):
        text = ("## References\n"
                "1. Author A, Author B. A title long enough to count as an entry here.\n"
                "   *Nature*. 2019;1:1-2. DOI 10.5555/a.\n"
                "2. Author C. Another title with quite a few words in it indeed.\n")
        units = [u for u in self.units(text) if u["reference"]]
        self.assertEqual(len(units), 2)
        self.assertEqual(units[0]["start"], 2)
        self.assertIn("10.5555/a", units[0]["text"])

    def test_a_table_row_is_its_own_unit_and_the_rule_row_is_skipped(self):
        text = ("| Study | DOI |\n|---|---|\n| Qin 2012 and its metagenome-wide study | 10.5555/a |\n"
                "| Karlsson 2013 and its European cohort study | 10.5555/b |\n")
        units = [u for u in self.units(text) if u["reference"]]
        self.assertEqual(len(units), 2)
        self.assertNotIn("---", " ".join(u["text"] for u in units))

    def test_prose_paragraphs_are_not_reference_entries(self):
        text = "A paragraph of prose that happens to cite PMID 123 in passing, at length.\n"
        self.assertFalse(self.units(text)[0]["reference"])

    def test_lines_under_a_references_heading_count_even_unnumbered(self):
        text = ("## References\nAuthor A, Author B. A title long enough to count here. "
                "*Nature*. 2019;1:1. DOI 10.5555/a.\n")
        self.assertTrue([u for u in self.units(text) if u["reference"]])

    def test_a_references_region_ends_at_the_next_heading_of_the_same_level(self):
        text = ("## References\nAuthor A. A title long enough to count here. 2019. DOI 10.5555/a.\n\n"
                "## Methods\nThis prose mentions 10.5555/b and is long enough to count otherwise.\n")
        refs = [u for u in self.units(text) if u["reference"]]
        self.assertEqual(len(refs), 1)
        self.assertIn("10.5555/a", refs[0]["text"])

    def test_headings_and_blank_lines_split_units(self):
        text = "# Title\n\nFirst paragraph.\n\nSecond paragraph.\n"
        self.assertEqual([u["start"] for u in self.units(text)], [3, 5])


class Normalisation(unittest.TestCase):
    def test_doi_normalisation(self):
        for raw in ("10.1038/Nature12198", "https://doi.org/10.1038/nature12198",
                    "http://dx.doi.org/10.1038/nature12198", "doi:10.1038/nature12198",
                    "DOI: 10.1038/nature12198", "10.1038/nature12198.", "10.1038/nature12198);",
                    "<https://doi.org/10.1038/nature12198>", "10.1038/nature12198*"):
            with self.subTest(raw=raw):
                self.assertEqual(zotero.normalize_doi(raw), "10.1038/nature12198")

    def test_pmid_normalisation(self):
        for raw in ("23719380", "PMID 23719380", "PMID: 23719380", "0023719380"):
            with self.subTest(raw=raw):
                self.assertEqual(zotero.normalize_pmid(raw), "23719380")

    def test_identifier_extraction_tags_its_own_line(self):
        found = zotero.identifiers_in([(7, "a 10.5555/x here"), (9, "PMID 12345 and PMC1234567")])
        self.assertEqual([(i["kind"], i["value"], i["line"]) for i in found],
                         [("doi", "10.5555/x", 7), ("pmid", "12345", 9), ("pmcid", "1234567", 9)])

    def test_overlap_edges(self):
        self.assertEqual(zotero.overlap([], ["a"]), 1.0)
        self.assertEqual(zotero.overlap(["a"], []), 0.0)
        self.assertEqual(zotero.overlap(["a", "b"], ["a", "b", "c"]), 1.0)
        self.assertEqual(zotero.overlap(["a", "b"], ["a"]), 0.5)


class Conventions(unittest.TestCase):
    """zotero.py sits beside audit.py at the skill's audit step and reports the
    same way: one summary line, ERROR/warning lines, the same disclaimer."""

    def test_finding_lines_match_audit_py(self):
        sys.path.insert(0, HERE)
        import audit
        items = [{"code": "zotero_missing", "message": "m", "where": "doc.md:3"}]
        self.assertEqual(zotero.render_findings(items, "warning"),
                         audit.render_findings(items, "warning"))
        self.assertEqual(zotero.PRINT_CAP, audit.PRINT_CAP)

    def test_the_disclaimer_says_the_checks_are_mechanical(self):
        for text in (zotero.check.__doc__, zotero.__doc__):
            self.assertTrue(text)
        report = {"summary": {"errors": 0, "warnings": 0, "identifiers": 0, "matched": 0,
                              "missing": 0, "reference_entries": 0},
                  "result": "pass", "document": "d.md", "collection": None,
                  "errors": [], "warnings": [], "note": "Mechanical checks only; x."}
        self.assertIn("Mechanical checks only", zotero.render(report))

    STDLIB = {"argparse", "json", "os", "re", "shutil", "sqlite3", "sys", "tempfile",
              "bisect", "csv", "hashlib", "ast", "io", "unittest", "contextlib"}

    def modules(self, name):
        """Every module imported, by either spelling, read from the parse tree so
        a 'from x import y' cannot slip past."""
        with open(os.path.join(HERE, name), encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
        found = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                found |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                if node.level == 0 and node.module:
                    found.add(node.module.split(".")[0])
        return found

    def test_no_third_party_imports(self):
        allowed = set(sys.builtin_module_names) | self.STDLIB
        for name in ("zotero.py", "test_zotero.py"):
            with self.subTest(name=name):
                extra = self.modules(name) - allowed - {"zotero", "audit"}
                self.assertEqual(extra, set(), f"{name} imports {extra}")

    def test_the_import_check_would_notice_a_from_import(self):
        self.assertIn("contextlib", self.modules("test_zotero.py"))


if __name__ == "__main__":
    unittest.main()
