#!/usr/bin/env python3
"""Zotero check for research-studio documents.

Verifies every DOI and PMID cited in a document against Dr. Zenebe's Zotero
library, which is the citation authority. Missing from the library is a
warning; a contradiction between the document and the library is an error.
Nothing is ever written, to the library or from it: this script only compares
what the document says with what Zotero already holds, and never invents or
copies metadata into a record (SKILL.md section 5).

The library is copied to a temp file and the copy is queried read-only. The
real file is never opened for writing and never queried in place: Zotero locks
it and a write would corrupt it.

Usage:
  zotero.py --check DOC.md [MORE.md ...] [--out MISSING.txt] [--library PATH]
            [--collection NAME] [--no-attachment-check] [--json]
  zotero.py --lookup "<doi | pmid | title words>" [--library PATH]
Exit code: 0 if no errors, 1 if errors, 2 on usage or library problems.
"""
import argparse
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile

VERSION = "1.4.0"
DEFAULT_LIBRARY = os.path.join("~", "Zotero", "zotero.sqlite")

PRINT_CAP = 15  # printed findings per code per document; the JSON keeps all

# Thresholds. Every one is deliberately loose: a check that cries wolf on
# formatting is worse than no check, so each errs toward silence.
YEAR_TOLERANCE = 1           # online-first vs print years differ by one all the time
TITLE_OVERLAP_MIN = 0.35     # share of the Zotero title's content words found in the entry
JOURNAL_OVERLAP_MIN = 0.5    # fallback when ordered abbreviation matching fails
MIN_TITLE_TOKENS = 4         # shorter Zotero titles are not worth comparing
MIN_ENTRY_WORDS = 8          # shorter blocks are not reference entries

# Zotero fields this script reads. Nothing is read that it does not compare.
READ_FIELDS = ("DOI", "PMID", "title", "shortTitle", "date", "publicationTitle",
               "journalAbbreviation", "extra", "url")
SKIP_TYPES = ("attachment", "note", "annotation")
FULLTEXT_TYPES = ("application/pdf", "application/epub+zip")

# A DOI anywhere in the text. Prefixed forms (https://doi.org/, doi:,
# http://dx.doi.org/) all contain the bare DOI, so matching the bare form
# covers them; trailing punctuation is stripped in strip_doi. Round and curly
# closers are NOT excluded here: Elsevier and Lancet DOIs contain them
# (10.1016/S0140-6736(14)61375-1), and excluding ')' truncated every one of
# them. strip_doi drops only an unbalanced closer, which is the markdown or
# prose that wrapped the DOI. ']' stays excluded: no DOI carries one, and
# allowing it ran [10.1210/jc.2018-00229](https://doi.org/10.1210/jc.2018-00229)
# together into a single nonsense identifier with balanced parentheses.
DOI_TEXT = re.compile(r"10\.\d{4,9}/[^\s\"'<>|`\]]+")
DOI_PREFIX = re.compile(r"^(?:https?://(?:dx\.)?doi\.org/|doi\s*:\s*)", re.I)
PMID_TEXT = re.compile(r"\bPMID\s*:?\s*(\d{1,9})\b", re.I)
PMCID_TEXT = re.compile(r"\bPMC(\d{4,9})\b")
# Identifiers carry their own digits (10.1152/ajpendo.1979.237.3.E214), so they
# are removed before a reference entry is searched for a publication year.
IDENT_STRIP = re.compile(r"10\.\d{4,9}/\S+|\bPMID\s*:?\s*\d+|\bPMC\d+|https?://\S+", re.I)
YEAR_CITE = re.compile(r"\b(19[5-9]\d|20[0-4]\d)\b")
YEAR_ANY = re.compile(r"\b(1[5-9]\d{2}|20\d{2})\b")
# A publication year is followed by the citation's own punctuation: Vancouver's
# "2019;25(7):1096" or Chicago's "(2025): 841". A year sitting in a sentence --
# "the superseded 2015 wording was kept as distractor C" -- is not one, and
# reading it as one made a false year conflict in the author's own log.
PUB_YEAR = re.compile(r"(?<!\d)(19[5-9]\d|20[0-4]\d)(?!\d)\s*(?:[;:]\s*[A-Za-z]?\d|\)\s*:\s*\d)")

# Reference-entry shapes: "1. ", "12) ", "[3] ", "- ", "| row |".
ENTRY_MARKER = re.compile(r"^\s{0,4}(?:\d{1,3}[.)]|\[\d{1,3}\]|[-*+•])\s+\S")
TABLE_ROW = re.compile(r"^\s*\|")
TABLE_RULE = re.compile(r"^\s*\|[\s:|\-]+\|?\s*$")
HEADING = re.compile(r"^\s{0,3}(#{1,6})\s+(.*)$")
REF_HEADING = re.compile(r"^(?:[\dIVX]+[.)]?\s+)?(references?\b|bibliograph\w*|works cited|"
                         r"literature cited|citations\s*$|sources\s*$)", re.I)
# A markdown-italic journal name in a Vancouver-style entry: *Am J Physiol*. 1979;...
ITALIC = re.compile(r"\*([^*\n]{2,60})\*|_([^_\n]{2,60})_")
JOURNAL_YEAR = re.compile(r"\s*[.,;:]?\s*(?:19|20)\d{2}\b")

STOPWORDS = {"the", "of", "and", "a", "an", "in", "for", "on", "to", "with", "from",
             "by", "at", "as", "is", "are", "its", "their", "or", "vs", "versus"}
# "journal" is NOT a stopword: it carries the j/journal abbreviation pairing.
JOURNAL_STOPWORDS = {"the", "of", "and", "a", "an", "in", "for", "on", "to"}


class LibraryError(Exception):
    """The library could not be read. Always exit code 2."""


# ---------------------------------------------------------------- identifiers

CLOSERS = {")": "(", "]": "[", "}": "{"}


def strip_doi(value):
    """A DOI with its prefix and trailing punctuation removed, case untouched.

    A closing bracket is dropped only when it is unbalanced, so the ')' that
    markdown or prose wrapped round the DOI goes and the ')' inside
    10.1016/S0140-6736(14)61375-1 stays.
    """
    s = DOI_PREFIX.sub("", value.strip().strip("<>").strip()).strip()
    s = s.rstrip(".,;:\"'*_")
    while s and s[-1] in CLOSERS and s.count(s[-1]) > s.count(CLOSERS[s[-1]]):
        s = s[:-1].rstrip(".,;:\"'*_")
    return s


def normalize_doi(value):
    """The form DOIs are compared in: stripped and lower-cased, since a DOI is
    case-insensitive."""
    return strip_doi(value).lower()


def normalize_pmid(value):
    """Digits only, with leading zeros dropped."""
    digits = re.sub(r"\D", "", value)
    return digits.lstrip("0") or digits


def ident(kind, value, display, line):
    """One cited identifier: `value` is what it is matched on, `display` is what
    it looked like in the document (a DOI keeps its own casing)."""
    return {"kind": kind, "value": value, "display": display, "line": line}


def key_of(it):
    return it["kind"] + ":" + it["value"]


def label(it):
    return it["display"]


def paste_form(it):
    """The line written to --out: the bare identifier, nothing round it. A DOI
    keeps the document's casing; a PMID is its digits; a PMCID keeps its prefix,
    which is what makes it a PMCID."""
    return it["value"] if it["kind"] == "pmid" else it["display"]


def sort_key(it):
    return ({"doi": 0, "pmid": 1, "pmcid": 2}[it["kind"]], it["value"])


def distinct(found, kind):
    """The distinct identifiers of one kind in an entry, first occurrence kept.

    One citation yields the same identifier more than once all the time:
    [10.1056/NEJMoa1603827](https://doi.org/10.1056/NEJMoa1603827) gives the DOI
    twice, and a source note's frontmatter repeats it on a `url:` line. Counting
    occurrences instead of values silently switched off every check that asks
    whether an entry carries exactly one DOI and one PMID.
    """
    return list({i["value"]: i for i in found if i["kind"] == kind}.values())


def identifiers_in(lines):
    """Identifiers in [(line_no, text), ...], each tagged with its own line."""
    out = []
    for line_no, text in lines:
        for m in DOI_TEXT.finditer(text):
            display = strip_doi(m.group(0))
            if display:
                out.append(ident("doi", display.lower(), display, line_no))
        for m in PMID_TEXT.finditer(text):
            value = normalize_pmid(m.group(1))
            if value:
                out.append(ident("pmid", value, "PMID " + value, line_no))
        for m in PMCID_TEXT.finditer(text):
            value = m.group(1).lstrip("0") or m.group(1)
            out.append(ident("pmcid", value, "PMC" + value, line_no))
    return out


# -------------------------------------------------------------------- tokens

def tokens(text, minlen=3):
    return [t for t in re.findall(r"[a-z0-9]+", text.lower())
            if t not in STOPWORDS and (len(t) >= minlen or t.isdigit())]


def overlap(wanted, pool):
    """Share of `wanted` tokens present in `pool`."""
    if not wanted:
        return 1.0
    pool = set(pool)
    return sum(1 for t in set(wanted) if t in pool) / len(set(wanted))


def journal_tokens(name):
    s = re.sub(r"\([^)]*\)", " ", name.lower())
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return [t for t in s.split() if t not in JOURNAL_STOPWORDS]


def abbrev_match(a, b):
    """True when two journal names differ only by abbreviation, word for word:
    'n engl j med' against 'new england journal medicine'."""
    if not a or len(a) != len(b):
        return False
    return all(x.startswith(y) or y.startswith(x) for x, y in zip(a, b))


def prefix_overlap(a, b):
    if not a:
        return 1.0
    return sum(1 for t in a if any(t.startswith(u) or u.startswith(t) for u in b)) / len(a)


def journal_candidates(record):
    """Every spelling Zotero holds for the journal, plus the part before a
    ': official journal of ...' or '(New York, N.Y.)' qualifier."""
    out = []
    for value in (record["journal"], record["journal_abbrev"]):
        if not value:
            continue
        out.append(value)
        head = re.split(r"\s*[:(]", value)[0].strip()
        if head and head != value:
            out.append(head)
    return out


def journal_agrees(doc_name, record):
    """Abbreviation is not disagreement: 'N Engl J Med' agrees with 'The New
    England Journal of Medicine'. Silence whenever either reading matches."""
    doc = journal_tokens(doc_name)
    if not doc:
        return True
    for candidate in journal_candidates(record):
        zot = journal_tokens(candidate)
        if not zot:
            continue
        if abbrev_match(doc, zot):
            return True
        if min(prefix_overlap(doc, zot), prefix_overlap(zot, doc)) >= JOURNAL_OVERLAP_MIN:
            return True
    return False


def doc_journal(entry_text):
    """The journal name an entry states, taken only from the Vancouver shape
    '... *J Abbrev*. 2020;12(3):4-5': a short digit-free italic run, past the
    start of the entry, with the year immediately after it. Returns None when
    the entry does not say its journal in a shape this script can trust, which
    is most of the time and is the point."""
    for m in ITALIC.finditer(entry_text):
        name = (m.group(1) or m.group(2)).strip()
        if re.search(r"\d", name) or len(name.split()) > 8 or not re.search(r"[A-Za-z]", name):
            continue
        if m.start() < 20:  # the entry's leading element is its title, not its journal
            continue
        if JOURNAL_YEAR.match(entry_text[m.end():]):
            return name
    return None


def entry_year(entry_text):
    """The one publication year an entry states, or None when it states none or
    more than one.

    Identifiers are stripped first, since DOIs carry years of their own. Then two
    gates, both learnt from false positives on the author's own notes:

    * the entry must mention one year and no other, because an entry that names
      two is discussing two citations ("ATA/AACE 2011 guideline (*Thyroid.*
      2011;21(6):593-646) -- superseded by Ross 2016 (PMID 27521067)" carries the
      detail of one paper and the identifier of another, and both are right);
    * that year must be followed by the citation's own volume-and-page
      punctuation, so a year inside a sentence is never read as a publication
      year.
    """
    text = IDENT_STRIP.sub(" ", entry_text)
    if len({int(y) for y in YEAR_CITE.findall(text)}) != 1:
        return None
    years = {int(m.group(1)) for m in PUB_YEAR.finditer(text)}
    return years.pop() if len(years) == 1 else None


# -------------------------------------------------------------------- library

ITEMS_SQL = """
SELECT i.itemID, i.key, t.typeName
FROM items i JOIN itemTypes t ON t.itemTypeID = i.itemTypeID
WHERE i.itemID NOT IN (SELECT itemID FROM deletedItems)
"""
DATA_SQL = """
SELECT d.itemID, f.fieldName, v.value
FROM itemData d
JOIN fields f ON f.fieldID = d.fieldID
JOIN itemDataValues v ON v.valueID = d.valueID
"""
CREATORS_SQL = """
SELECT c.itemID, cr.lastName, cr.firstName
FROM itemCreators c JOIN creators cr ON cr.creatorID = c.creatorID
ORDER BY c.itemID, c.orderIndex
"""
ATTACH_SQL = "SELECT parentItemID, contentType FROM itemAttachments WHERE parentItemID IS NOT NULL"
COLL_SQL = """
SELECT ci.itemID, c.collectionName
FROM collectionItems ci JOIN collections c ON c.collectionID = ci.collectionID
"""


def open_library(path):
    """Copy the library (and any journal beside it) to a temp directory and open
    the copy. Returns (connection, temp_dir). The real file is only ever read."""
    src = os.path.expanduser(path)
    if not os.path.isfile(src):
        raise LibraryError(f"no Zotero library at {src}; pass --library PATH")
    tmp = tempfile.mkdtemp(prefix="zotero-check-")
    copy = os.path.join(tmp, "zotero.sqlite")
    try:
        shutil.copyfile(src, copy)
        # The rollback journal and the write-ahead log hold committed state the
        # main file may not; -shm is deliberately not copied, since SQLite
        # rebuilds it and a stale one misleads recovery.
        for suffix in ("-journal", "-wal"):
            if os.path.exists(src + suffix):
                shutil.copyfile(src + suffix, copy + suffix)
        conn = sqlite3.connect(copy)
        conn.execute("SELECT COUNT(*) FROM items").fetchone()  # recovers a copied journal
        conn.execute("PRAGMA query_only = ON")
    except (OSError, sqlite3.Error) as exc:
        shutil.rmtree(tmp, ignore_errors=True)
        raise LibraryError(f"could not read the Zotero library {src}: {exc}; "
                           "quit Zotero and retry (the file is copied, never queried in place)")
    except BaseException:
        # Ctrl-C mid-copy must not leave a copy of the user's library on disk.
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    return conn, tmp


def is_fulltext(content_type):
    ct = (content_type or "").lower()
    return ct in FULLTEXT_TYPES or ct.startswith("text/")


def load_library(conn, path):
    """Read every non-trashed regular item into memory.

    This library's `items` table holds a few hundred rows, most of them notes and
    attachments, which leaves some 160 regular records: small enough to read in
    one pass, which keeps the temp copy's life as short as possible.
    """
    try:
        raw = {}
        for item_id, key, type_name in conn.execute(ITEMS_SQL):
            if type_name in SKIP_TYPES:
                continue
            raw[item_id] = {"key": key, "type": type_name, "fields": {},
                            "authors": [], "collections": set(), "fulltext": False}
        for item_id, field, value in conn.execute(DATA_SQL):
            if item_id in raw and field in READ_FIELDS:
                raw[item_id]["fields"][field] = value
        for item_id, last, first in conn.execute(CREATORS_SQL):
            if item_id in raw:
                raw[item_id]["authors"].append((last or "", first or ""))
        for parent, content_type in conn.execute(ATTACH_SQL):
            if parent in raw and is_fulltext(content_type):
                raw[parent]["fulltext"] = True
        for item_id, name in conn.execute(COLL_SQL):
            if item_id in raw:
                raw[item_id]["collections"].add(name)
        collections = sorted({name for (name,) in conn.execute("SELECT collectionName FROM collections")})
    except sqlite3.Error as exc:
        raise LibraryError(f"could not read the Zotero library {os.path.expanduser(path)}: {exc}; "
                           "quit Zotero and retry (the file is copied, never queried in place)")
    return Library(path, [build_record(r) for r in raw.values()], collections)


def read_library(path):
    """Open the library, read it into memory, and leave no temp copy behind."""
    conn, tmp = open_library(path)
    try:
        return load_library(conn, path)
    finally:
        conn.close()
        shutil.rmtree(tmp, ignore_errors=True)


def build_record(r):
    f = r["fields"]
    extra = f.get("extra", "")
    doi = f.get("DOI", "").strip()
    if not doi:  # item types without a DOI field keep it in extra
        m = re.search(r"\bDOI\s*:?\s*(10\.\d{4,9}/\S+)", extra, re.I)
        doi = m.group(1) if m else ""
    pmid = f.get("PMID", "").strip()
    if not pmid:  # Zotero's own convention: "PMID: 12345678" inside extra
        m = re.search(r"\bPMID\s*:?\s*(\d{1,9})\b", extra, re.I)
        pmid = m.group(1) if m else ""
    m = re.search(r"\bPMC(\d{4,9})\b", extra)
    year = YEAR_ANY.search(f.get("date", ""))
    return {
        "key": r["key"], "type": r["type"],
        "title": f.get("title", ""), "short_title": f.get("shortTitle", ""),
        "journal": f.get("publicationTitle", ""), "journal_abbrev": f.get("journalAbbreviation", ""),
        "year": int(year.group(0)) if year else None,
        "doi": normalize_doi(doi) if doi else "", "doi_raw": strip_doi(doi) if doi else "",
        "pmid": normalize_pmid(pmid) if pmid else "",
        "pmcid": (m.group(1).lstrip("0") or m.group(1)) if m else "",
        "authors": r["authors"], "collections": r["collections"], "fulltext": r["fulltext"],
    }


class Library:
    def __init__(self, path, records, collection_names):
        self.path = os.path.expanduser(path)
        self.records = records
        self.collection_names = collection_names
        self.index = {"doi": {}, "pmid": {}, "pmcid": {}}
        for r in records:
            for kind in self.index:
                if r[kind]:
                    self.index[kind].setdefault(r[kind], []).append(r)

    def find(self, it):
        return self.index[it["kind"]].get(it["value"], [])

    def collections_named(self, name):
        low = name.strip().lower()
        return [c for c in self.collection_names if c.lower() == low]

    def first_author(self, record):
        for last, first in record["authors"]:
            if last or first:
                return last or first
        return ""


# ------------------------------------------------------------------- entries

def entries(text):
    """Split a document into citation-bearing units.

    A numbered or bulleted reference line and its wrapped continuation lines are
    one entry; a table row is one entry; a prose paragraph is one entry. Code
    fences and headings are skipped. `reference` marks entries shaped like a
    reference listing, which are the only ones whose title, journal, and year
    are compared: an inline 'PMID 123' in a sentence says nothing about either.
    """
    out, block, started_with_marker = [], [], False
    in_code = False
    ref_level = None

    def flush():
        if block:
            body = "\n".join(t for _, t in block)
            out.append({"start": block[0][0], "lines": list(block), "text": body,
                        "reference": (started_with_marker or ref_level is not None)
                        and len(body.split()) >= MIN_ENTRY_WORDS})
        del block[:]

    for line_no, line in enumerate(text.split("\n"), start=1):
        if line.strip().startswith("```"):
            flush()
            in_code = not in_code
            continue
        if in_code:
            continue
        heading = HEADING.match(line)
        if heading:
            flush()
            level, title = len(heading.group(1)), heading.group(2).strip()
            if ref_level is not None and level <= ref_level:
                ref_level = None
            if ref_level is None and REF_HEADING.match(title):
                ref_level = level
            continue
        if not line.strip():
            flush()
            continue
        if TABLE_ROW.match(line):
            flush()
            if not TABLE_RULE.match(line):
                started_with_marker = True
                block.append((line_no, line))
                flush()
            started_with_marker = False
            continue
        if ENTRY_MARKER.match(line):
            flush()
            started_with_marker = True
        elif not block:
            started_with_marker = False
        block.append((line_no, line))
    flush()
    return out


# -------------------------------------------------------------------- the check

def check(doc_path, library, collection=None, attachment_check=True):
    """Check one document against the library. Returns a report dict."""
    with open(doc_path, encoding="utf-8") as fh:
        text = fh.read()
    errors, warnings = [], []
    seen = set()          # (code, key) so one defect is reported once per document
    missing, matched = {}, set()
    wanted = set(library.collections_named(collection)) if collection else set()

    def err(code, msg, line):
        errors.append({"code": code, "message": msg, "where": f"{doc_path}:{line}"})

    def warn(code, msg, line, key=None):
        if key is not None:
            if (code, key) in seen:
                return
            seen.add((code, key))
        warnings.append({"code": code, "message": msg, "where": f"{doc_path}:{line}"})

    units = entries(text)
    all_idents, by_doi_entry = [], {}
    n_dois = n_pmids = 0

    # Which unresolved identifiers sit in an entry that already resolves to a
    # record? Done document-wide and before any judging, so the answer does not
    # depend on which entry came first. Only a reference entry carrying at most
    # one identifier of each kind counts: there, the DOI and the PMID are two
    # names for one paper. A paragraph of prose cites several papers at once, so
    # one of them being in the library says nothing about the others.
    covered = {}
    for unit in units:
        found = identifiers_in(unit["lines"])
        if not unit["reference"] or any(
                len(distinct(found, k)) > 1 for k in ("doi", "pmid", "pmcid")):
            continue
        hit_keys = sorted({r["key"] for it in found for r in library.find(it)})
        if hit_keys:
            for it in found:
                if not library.find(it):
                    covered.setdefault(key_of(it), hit_keys)

    for unit in units:
        found = identifiers_in(unit["lines"])
        all_idents += found
        n_dois += len(distinct(found, "doi"))
        n_pmids += len(distinct(found, "pmid"))
        records, unresolved = [], []
        for it in found:
            hits = library.find(it)
            if not hits:
                unresolved.append(it)
                continue
            matched.add(key_of(it))
            records += hits
            if collection and not any(c in wanted for h in hits for c in h["collections"]):
                warn("zotero_outside_collection",
                     f"{label(it)} is in the library but not in collection '{collection}' "
                     f"(ZOT:{hits[0]['key']})", it["line"], key=key_of(it))
        unique = {r["key"]: r for r in records}
        conflicted = False
        if unit["reference"]:
            # Only a reference entry pairs one DOI with one PMID deliberately; two
            # identifiers in a sentence of prose may well be two different papers.
            before = len(errors)
            check_identifier_conflict(found, library, err)
            conflicted = len(errors) > before
        for it in unresolved:
            # An entry whose DOI resolves is already in the library, so a PMID the
            # record does not carry is a gap in that record, not a paper to add.
            # The library holds 141 DOIs against 37 PMIDs, so this is the ordinary
            # case, and pasting such a PMID into Add Item by Identifier would
            # create a duplicate item. When the entry already produced a conflict
            # error, that error says the same thing and says it better.
            if conflicted and key_of(it) in covered:
                continue
            if key_of(it) in covered:
                keys = ", ".join("ZOT:" + k for k in covered[key_of(it)])
                warn("zotero_identifier_not_recorded",
                     f"{label(it)} is not recorded on {keys}, which this entry's other identifier "
                     "resolves to; add the identifier to that item rather than a new one",
                     it["line"], key=key_of(it))
            else:
                missing.setdefault(key_of(it), it)
                warn("zotero_missing",
                     f"{label(it)} is not in the Zotero library (--out lists the missing "
                     "identifiers for Zotero's Add Item by Identifier)", it["line"], key=key_of(it))
        if unit["reference"]:
            check_entry_against_records(unit, list(unique.values()), err, warn)
            for it in found:
                if it["kind"] == "doi":
                    by_doi_entry.setdefault(it["value"], []).append((unit, it))
        if attachment_check:
            for record in unique.values():
                if not record["fulltext"]:
                    warn("zotero_no_attachment",
                         f"ZOT:{record['key']} ({short(record)}) has no stored PDF or full-text "
                         "attachment, so the claim cannot be traced to a stored source from Zotero "
                         "alone (--no-attachment-check silences this)", unit["start"], key=record["key"])

    check_duplicate_citations(by_doi_entry, library, warn)
    if not all_idents:
        warn("zotero_no_identifiers",
             "no DOIs, PMIDs, or PMCIDs in the document; nothing could be checked against Zotero", 1)

    missing_list = [paste_form(it) for it in sorted(missing.values(), key=sort_key)]
    return {
        "tool": "research-studio zotero.py", "version": VERSION,
        "document": doc_path, "library": library.path, "collection": collection,
        "result": "fail" if errors else "pass",
        "summary": {
            "errors": len(errors), "warnings": len(warnings),
            "identifiers": len({key_of(i) for i in all_idents}),
            "dois": n_dois, "pmids": n_pmids,
            "matched": len(matched), "missing": len(missing),
            "reference_entries": sum(1 for u in units if u["reference"]),
            "attachment_check": attachment_check,
        },
        "missing_identifiers": missing_list,
        "errors": errors, "warnings": warnings,
        "note": "Mechanical checks only; a pass means the identifiers resolve in Zotero, "
                "not that the sources support the claims.",
    }


def short(record):
    """A one-glance label for a record: 'Smith 2020'."""
    author = record["authors"][0][0] if record["authors"] else ""
    return " ".join(x for x in (author, str(record["year"] or "")) if x) or record["key"]


def check_identifier_conflict(found, library, err):
    """One DOI and one PMID side by side must point at the same paper.

    The document is not assumed to be the wrong side: a Zotero record can hold
    the wrong DOI (one does), so every message names both repairs.
    """
    dois, pmids = distinct(found, "doi"), distinct(found, "pmid")
    if len(dois) != 1 or len(pmids) != 1:
        return  # two references in one entry: too ambiguous to judge
    doi, pmid = dois[0], pmids[0]
    drecs, precs = library.find(doi), library.find(pmid)
    dkeys, pkeys = {r["key"] for r in drecs}, {r["key"] for r in precs}
    if drecs and precs and not (dkeys & pkeys):
        err("zotero_identifier_conflict",
            f"{label(doi)} and {label(pmid)} are cited together but resolve to different Zotero "
            f"items (ZOT:{sorted(dkeys)[0]} and ZOT:{sorted(pkeys)[0]}); correct the document or "
            "the Zotero records", doi["line"])
        return
    if precs and not drecs:
        others = {r["doi_raw"] for r in precs if r["doi"]}
        if others and doi["value"] not in {o.lower() for o in others}:
            err("zotero_identifier_conflict",
                f"{label(pmid)} is ZOT:{sorted(pkeys)[0]} in Zotero, whose DOI field holds "
                f"{sorted(others)[0]}, not the {label(doi)} cited beside it; correct the document "
                "or the Zotero record", doi["line"])
        return
    if drecs and not precs:
        others = {r["pmid"] for r in drecs if r["pmid"]}
        if others and pmid["value"] not in others:
            err("zotero_identifier_conflict",
                f"{label(doi)} is ZOT:{sorted(dkeys)[0]} in Zotero, whose PMID field holds "
                f"{sorted(others)[0]}, not the {label(pmid)} cited beside it; correct the document "
                "or the Zotero record", pmid["line"])


def check_entry_against_records(unit, records, err, warn):
    """Compare one reference entry with the Zotero record(s) it resolves to."""
    if not records:
        return
    years = {r["year"] for r in records if r["year"]}
    stated = entry_year(unit["text"])
    if stated and len(years) == 1:
        zot = years.pop()
        if abs(stated - zot) > YEAR_TOLERANCE:
            err("zotero_year_conflict",
                f"the reference entry says {stated} but ZOT:{records[0]['key']} is dated {zot} "
                f"(tolerance {YEAR_TOLERANCE} year for online-first vs print)", unit["start"])
    if len(records) != 1:
        return  # several records behind one entry: any divergence is ambiguous
    record = records[0]
    entry_tokens = tokens(unit["text"])
    zot_titles = [t for t in (record["title"], record["short_title"]) if t]
    best = max((overlap(tokens(t), entry_tokens) for t in zot_titles), default=1.0)
    longest = max((len(set(tokens(t))) for t in zot_titles), default=0)
    if longest >= MIN_TITLE_TOKENS and best < TITLE_OVERLAP_MIN:
        warn("zotero_title_divergence",
             f"the entry's wording shares little with the Zotero title of ZOT:{record['key']} "
             f"('{record['title'][:70]}'); check it is the right record", unit["start"],
             key=record["key"])
    stated_journal = doc_journal(unit["text"])
    if stated_journal and (record["journal"] or record["journal_abbrev"]) \
            and not journal_agrees(stated_journal, record):
        warn("zotero_journal_divergence",
             f"the entry says '{stated_journal}' but ZOT:{record['key']} is in "
             f"'{record['journal'] or record['journal_abbrev']}'", unit["start"], key=record["key"])


def check_duplicate_citations(by_doi_entry, library, warn):
    """The same DOI in two places that describe different papers.

    A warning, not an error, and gated on the library. Two gates were measured
    against the author's own notes before this was settled:

    * Whole-entry token overlap alone called a paper cited in a prose bullet and
      again in its formal reference entry a contradiction.
    * Adding "the DOI resolves, and exactly one of the places matches that
      record's title" still fired five times across every .md file under
      ~/Documents (13,906 of them on 2026-11-27, and the tree grows daily),
      every one of them the same correct paper written up twice (a ledger row
      plus its reference entry, a source-map row plus a file inventory, two
      memory bullets) and not one a wrong identifier.

    So both gates are kept, and the finding is a warning: prose never matches a
    title, which is indistinguishable from a wrong identifier without reading
    the sentence. One warning per DOI.
    """
    for uses in by_doi_entry.values():
        places = {}
        for unit, it in uses:
            places.setdefault(unit["start"], (unit, it))
        if len(places) < 2:
            continue
        records = library.index["doi"].get(uses[0][1]["value"], [])
        if len(records) != 1:
            continue  # the library cannot say which paper that DOI is
        record = records[0]
        titles = [t for t in (record["title"], record["short_title"]) if t]
        if max((len(set(tokens(t))) for t in titles), default=0) < MIN_TITLE_TOKENS:
            continue  # no title worth comparing
        ordered = sorted(places)
        matching = [s for s in ordered
                    if max(overlap(tokens(t), tokens(places[s][0]["text"])) for t in titles)
                    >= TITLE_OVERLAP_MIN]
        if len(matching) != 1:
            continue  # all of them describe it, or none does: nothing to tell apart
        odd = [s for s in ordered if s not in matching]
        unit, it = places[odd[0]]
        warn("zotero_duplicate_citation",
             f"{label(it)} is cited in {len(ordered)} places and only line {matching[0]} reads like "
             f"ZOT:{record['key']} ('{record['title'][:60]}'); check this one is not a wrong "
             "identifier carried over from another reference", it["line"], key=it["value"])


def check_set(doc_paths, library, collection=None, attachment_check=True):
    """Check several documents against one library: each, then a combined total."""
    reports = [check(p, library, collection, attachment_check) for p in doc_paths]
    missing = []
    for r in reports:
        for m in r["missing_identifiers"]:
            if m not in missing:
                missing.append(m)
    n_err = sum(r["summary"]["errors"] for r in reports)
    combined = {
        "documents": len(reports), "failing_documents": sum(1 for r in reports if r["errors"]),
        "errors": n_err, "warnings": sum(r["summary"]["warnings"] for r in reports),
        "identifiers": sum(r["summary"]["identifiers"] for r in reports),
        "matched": sum(r["summary"]["matched"] for r in reports),
        "missing": len(missing),
        "result": "fail" if n_err else "pass",
    }
    return {"tool": "research-studio zotero.py", "version": VERSION, "library": library.path,
            "collection": collection, "documents": reports, "combined": combined,
            "missing_identifiers": missing,
            "note": "Mechanical checks only; a pass means the identifiers resolve in Zotero, "
                    "not that the sources support the claims."}


# ------------------------------------------------------------------- reporting

def render_findings(items, prefix):
    lines, seen = [], {}
    for f in items:
        seen[f["code"]] = seen.get(f["code"], 0) + 1
        if seen[f["code"]] <= PRINT_CAP:
            lines.append(f"{prefix} {f['where']}  [{f['code']}] {f['message']}")
    for code, n in seen.items():
        if n > PRINT_CAP:
            lines.append(f"{prefix} [{code}] {n - PRINT_CAP} more not shown ({n} total; --json lists all)")
    return lines


def render(report, note=True):
    s = report["summary"]
    lines = [
        f"zotero: {report['result']}  {report['document']}  ({s['identifiers']} identifiers, "
        f"{s['matched']} in library, {s['missing']} missing"
        f"{', collection ' + repr(report['collection']) if report['collection'] else ''})",
        f"errors {s['errors']}, warnings {s['warnings']}, reference entries {s['reference_entries']}",
    ]
    lines += render_findings(report["errors"], "ERROR  ")
    lines += render_findings(report["warnings"], "warning")
    if note:
        lines.append(report["note"])
    return "\n".join(lines)


def render_set(rs):
    c = rs["combined"]
    out = [render(r, note=False) + "\n" for r in rs["documents"]]
    out.append(f"combined: {c['result']}  {c['documents']} documents, {c['failing_documents']} failing, "
               f"errors {c['errors']}, warnings {c['warnings']}, "
               f"{c['identifiers']} identifiers, {c['matched']} in library, {c['missing']} missing")
    out.append(rs["note"])
    return "\n".join(out)


OUT_HEADER = [
    "# Identifiers cited in the document(s) below whose article is not in the Zotero",
    "# library at all. Paste them into Zotero: File > Add Item by Identifier. Zotero",
    "# fetches the authoritative metadata itself, so nothing here is a record: this",
    "# file never carries the document's own (possibly wrong) author, title, journal,",
    "# or year. One bare identifier per line; a bare number is a PubMed ID.",
]


def write_missing(path, missing, doc_paths):
    """Write the list. The "x" mode is the real guard against overwriting an
    existing file; main's earlier os.path.exists check only reports the common
    case sooner, and raises FileExistsError if the file appears in between."""
    with open(path, "x", encoding="utf-8") as fh:
        fh.write("\n".join(OUT_HEADER) + "\n")
        fh.write("# Documents checked: " + ", ".join(doc_paths) + "\n")
        for m in missing:
            fh.write(m + "\n")


def render_lookup(library, record):
    """One pasteable line per record. The DOI keeps Zotero's own casing: matching
    is case-insensitive, but a ledger should carry the source's spelling."""
    return (f"ZOT:{record['key']}  {library.first_author(record) or '-'} {record['year'] or '-'}  "
            f"{record['journal'] or record['journal_abbrev'] or '-'}  "
            f"DOI={record['doi_raw']}  PMID={record['pmid']}")


def lookup(library, query):
    """Identifier or title-word search. Returns matching records, best-known first."""
    q = query.strip()
    as_doi = normalize_doi(q)
    if re.match(r"^10\.\d{4,9}/", as_doi):
        return library.index["doi"].get(as_doi, [])
    if re.match(r"^PMC\d+$", q, re.I):
        return library.index["pmcid"].get(normalize_pmid(q), [])
    if re.match(r"^(?:PMID\s*:?\s*)?\d{1,9}$", q, re.I):
        return library.index["pmid"].get(normalize_pmid(q), [])
    words = tokens(q)
    if not words:
        return []
    hits = []
    for r in library.records:
        haystack = set(tokens(" ".join([r["title"], r["short_title"], r["journal"],
                                        " ".join(a + " " + b for a, b in r["authors"])])))
        if all(w in haystack for w in words):
            hits.append(r)
    return sorted(hits, key=lambda r: (-(r["year"] or 0), r["key"]))


# ------------------------------------------------------------------------ CLI

def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Check a document's DOIs and PMIDs against the Zotero library, which is the "
                    "citation authority. Missing from the library is a warning; a contradiction "
                    "between document and library is an error. The library is copied and the copy "
                    "is read: the real file is never written to or queried in place.")
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", nargs="+", metavar="document",
                      help="verify every identifier cited in these documents")
    mode.add_argument("--lookup", metavar="QUERY",
                      help="print the library records matching a DOI, a PMID, or title words, "
                           "as a line that pastes into a ledger support column")
    ap.add_argument("--library", default=DEFAULT_LIBRARY,
                    help=f"path to zotero.sqlite (default {DEFAULT_LIBRARY})")
    ap.add_argument("--collection", metavar="NAME",
                    help="restrict the match to one Zotero collection; an item in the library but "
                         "outside it is a warning, not an error")
    ap.add_argument("--out", metavar="FILE",
                    help="write the missing identifiers to this NEW path (never overwrites), one "
                         "per line, to paste into Zotero's Add Item by Identifier box")
    ap.add_argument("--no-attachment-check", action="store_true",
                    help="silence zotero_no_attachment. This library stores no PDFs, so the "
                         "warning fires for nearly every matched record; pass this when you are "
                         "checking identifiers rather than auditing stored full texts")
    ap.add_argument("--json", action="store_true", help="print JSON instead of text")
    ap.add_argument("--version", action="version", version=VERSION)
    args = ap.parse_args(argv)

    if args.lookup is not None:
        for flag, value in (("--out", args.out), ("--collection", args.collection),
                            ("--no-attachment-check", args.no_attachment_check)):
            if value:
                print(f"{flag} applies only to --check", file=sys.stderr)
                return 2
    else:
        for d in args.check:
            if not os.path.isfile(d):
                print(f"no such file: {d}", file=sys.stderr)
                return 2
        if args.out and os.path.exists(args.out):
            print(f"refusing to overwrite existing file: {args.out}", file=sys.stderr)
            return 2

    try:
        library = read_library(args.library)
    except LibraryError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    if args.lookup is not None:
        hits = lookup(library, args.lookup)
        if not hits:
            print(f"no match for '{args.lookup}' in {library.path}")
            return 1
        for record in hits:
            print(render_lookup(library, record))
        return 0

    if args.collection and not library.collections_named(args.collection):
        print(f"no collection named '{args.collection}' in {library.path}; "
              f"collections are: {', '.join(library.collection_names) or '(none)'}", file=sys.stderr)
        return 2

    attachment_check = not args.no_attachment_check
    if len(args.check) == 1:
        report = check(args.check[0], library, args.collection, attachment_check)
        text, failed = render(report), bool(report["errors"])
        missing = report["missing_identifiers"]
    else:
        report = check_set(args.check, library, args.collection, attachment_check)
        text = render_set(report)
        failed = report["combined"]["errors"] > 0
        missing = report["missing_identifiers"]

    out_note = ""
    if args.out:
        if missing:
            try:
                write_missing(args.out, missing, args.check)
            except FileExistsError:  # appeared since the check above
                print(f"refusing to overwrite existing file: {args.out}", file=sys.stderr)
                return 2
            out_note = f"wrote {len(missing)} missing identifier(s) to {args.out}"
        else:
            out_note = f"nothing missing from Zotero; {args.out} not written"
    if args.json:
        print(json.dumps(report, indent=2))
        if out_note:
            print(out_note, file=sys.stderr)
    else:
        print(text + ("\n" + out_note if out_note else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
