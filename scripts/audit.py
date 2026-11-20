#!/usr/bin/env python3
"""Mechanical claim audit for research-studio documents.

Errors are integrity defects only. Disclosed unknowns are counted, never
penalized. Headings are never required. Python standard library only.

Usage:
  audit.py DOC.md [DOC2.md ...] [--ledger LEDGER.csv ...]
           [--type design|review|proposal|auto] [--vault DIR] [--extra FILE ...]
           [--json] [--out NEW_PATH]
Exit code: 0 if no errors, 1 if errors, 2 on usage or input problems.
"""
import argparse
import bisect
import csv
import json
import os
import re
import sys

VERSION = "1.3.3"

KINDS = {"O", "I", "U", "D"}
KIND_ALIASES = {
    "observation": "O", "observed": "O", "inference": "I", "inferred": "I",
    "design_choice": "I", "planned": "I", "unknown": "U", "derivation": "D",
    "derived": "D", "calculation": "D",
}
STATUSES = {"supported", "partially_supported", "conflicted", "unresolved"}

# Column aliases so ledgers from other workflows can be read.
COLS = {
    "id": ["claim_id", "evidence_id", "id"],
    "kind": ["kind", "entry_type", "epistemic_class", "type"],
    "status": ["status", "support_status", "verification_status"],
    "statement": ["statement", "claim_text", "text"],
    "support": ["support", "supporting_evidence_ids", "exact_support"],
    "locator": ["locator", "manuscript_location"],
    "source": ["source_id", "source_citation"],
    "note": ["note"],
}

LOCATOR_WORDS = re.compile(
    r"(§|\bsection|\bsec\.|\btable|\btab\.|\bfig|\bpara|\babstract|\bpage|\bp\.\s*\d"
    r"|\bresults|\bmethods|\bdiscussion|\bintroduction|\bbackground|\bconclusion"
    r"|\bappendix|\bline|\barticle\s*\d|\bitem|\bheading|\bbox|\bpanel|\bcolumn"
    r"|\bsupplement|\bopening|\bsummary|\bcfr|\b\d+\.\d+|\bart\.?\s*\d|\(\w\)\(\d\)|\bfaq|'[^']{4,}'|\"[^\"]{4,}\")", re.I)

SOURCE_ID = re.compile(r"\b(SRC-\d{2,4}|S\d{2}|PMID:?\s?\d{5,9}|PMC\d{5,9})\b")

PLACEHOLDER_ERRORS = [
    (re.compile(r"\[\s*(UNKNOWN|TBD|TBC|TODO|PLACEHOLDER)\s*\]", re.I), "bare marker with no reason"),
    (re.compile(r"\bTODO\b"), "TODO left in text"),
    (re.compile(r"\bTBD\b"), "TBD left in text"),
    (re.compile(r"\bX{2,}\b"), "XX-style placeholder"),
    (re.compile(r"lorem ipsum", re.I), "lorem ipsum"),
    (re.compile(r"\[\s*insert\b[^\]]*\]", re.I), "insertion placeholder"),
    (re.compile(r"\?\?\?"), "??? placeholder"),
    (re.compile(r"\[\s*citation needed\s*\]", re.I), "citation needed"),
]
DISCLOSED = re.compile(r"\[\s*(?:UNKNOWN|U)\s*:\s*([^\]]+)\]", re.I)
UNVERIFIED = re.compile(r"\bUNVERIFIED\b")

NEGATION = re.compile(
    r"\b(not|no|never|without|none|pending|will|would|shall|should|must|may|"
    r"might|could|to be|before|until|unless|if|planned|proposed|plan to|"
    r"requires?|required|request|seek|apply|application|whether|neither|nor|"
    r"absent|yet)\b|n't", re.I)
CLAIMED_DONE = re.compile(
    r"\b((ethics|irb|ethical|institutional review|board|regulatory|funding|data[- ]use)"
    r"[^.]{0,40}\b(approved|granted|obtained|secured)"
    r"|(has|have|was|were) been (approved|granted|validated|obtained|secured|registered)"
    r"|(approval|consent waiver|waiver|funding|access) (was|were|has been|have been) "
    r"(granted|obtained|secured|approved))", re.I)
PAST_WORK = re.compile(
    r"\bwe (validated|analy[sz]ed|found|showed|demonstrated|recruited|enrolled|"
    r"randomi[sz]ed|observed|confirmed|tested|measured)\b", re.I)
OVERCLAIM = [
    (re.compile(r"\bno (prior |previous |other )?(studies|trials|research) (exist|have|has)", re.I),
     "evidence-absence claim; bound it to the sources examined"),
    (re.compile(r"\b(never been (studied|tested|done)|first (study|trial) to)\b", re.I),
     "novelty claim; bound it to the sources examined"),
    (re.compile(r"\b(proves?|proven|definitively|conclusively)\b", re.I),
     "certainty word; check it is warranted"),
]
# Null-result overstatement: wording that turns an imprecise or non-significant
# estimate into a firm "no effect". Warnings only; the CI decides.
NULL_OVERCLAIM = re.compile(
    r"\b(did not (reduce|improve|prevent|lower|decrease|increase|affect|change)"
    r"|does not (reduce|improve|prevent|work)|had no (effect|benefit|impact)"
    r"|has no (effect|benefit)|no effect\b|ineffective|showed no benefit"
    r"|precise(ly estimated)? (estimates? )?(near|around|close to|at) the null"
    r"|most rigorous)", re.I)
NULL_SAFE = re.compile(r"\b(not (evidence|proof) of no|absence of evidence|cannot (conclude|exclude)|"
                       r"never write|do not write|instead of)\b", re.I)

# 1.3.0 prose checks (all warnings).
STAT_CI = re.compile(
    r"\d\s?%|\bn\s*[=≈~]\s*\d|\b(?:hazard|odds|risk|rate) ratio\b|\bp\s*[<>=≤≥]\s*0?\.\d|"
    r"\bpower(?:ed)?\b|/\s?arm\b|\bper arm\b|"
    r"\b\d{1,3}(?:,\d{3})+\s+[a-z]+|"
    r"\b\d+\s+(?:patients|participants|subjects|adults|children|women|men|individuals|people|"
    r"persons|mice|rats|animals|cases|deaths|events|pregnancies|infants)\b", re.I)
STAT_CS = re.compile(r"\b(?:a?HRs?|a?ORs?|a?RRs?|IRR|SMD|NNT|SD|IQR)\b\s*[=:,]?\s*[-−]?\d|\bSD\b|±|\b95\s?%\s?CI\b")
MONTH = (r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|"
         r"Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)")
CITATION_CS = re.compile(
    r"\[\s*[ODU]\s*:[^\]]*\]|\[\s*I\s*\]|\{\{[^}]+\}\}|\[\d+(?:\s*[,;\u2013\-]\s*\d+)*\]|\[\^[^\]]+\]|"
    r"\[\s*[A-Za-z][\w\-]*\d[\w\-]*(?:\s*[;,]\s*[\w\-]+)*\s*\]|"
    r"\([^()]*\b(?!(?:" + MONTH + r"|In|By|From|Since|Until|Before|After|During|Through|Between|Of|As|At|To|For|And|Or|The|Up|Late|Early|Mid)\b)[A-Z][A-Za-z'\-]+(?: et al\.?| and [A-Z][\w'\-]+| & [A-Z][\w'\-]+)?,? (?:19|20)\d{2}[a-z]?\b[^()]*\)|"
    r"\b[A-Z][A-Za-z'\-]+ et al\.?,? \(?(?:19|20)\d{2}|"
    r"\b[OIUD]-\d{2,3}\b|\bSRC-\d{2,4}\b|\bS\d{2}\b")
CITATION_CI = re.compile(r"\bPMID\b|\bPMC\d|\bdoi\b|\b10\.\d{4,9}/|\[\s*UNKNOWN\s*:|\bAssumption\s*:", re.I)
# First cell of a table row such as "| Smith 2020 |" or "| Smith et al. 2020 |".
TABLE_CITE = re.compile(r"^\|\s*[A-Z][A-Za-z'\-]+(?: et al\.?| and [A-Z][\w'\-]+)?,? (?:19|20)\d{2}[a-z]?\b")
CITATION_KINDS = {
    "tags": re.compile(r"\[\s*[ODU]\s*:[^\]]*\]|\[\s*I\s*\]"),
    "template_tags": re.compile(r"\{\{[^}]+\}\}"),
    "numeric": re.compile(r"\[\d+(?:\s*[,;–\-]\s*\d+)*\]"),
    "author_year": re.compile(
        r"\([^()]*\b(?!(?:" + MONTH + r"|In|By|From|Since|Until|Before|After|During|Through|Between|Of|As|At|To|For|And|Or|The|Up|Late|Early|Mid)\b)[A-Z][A-Za-z'\-]+(?: et al\.?| and [A-Z][\w'\-]+| & [A-Z][\w'\-]+)?,? (?:19|20)\d{2}[a-z]?\b[^()]*\)"
        r"|\b[A-Z][A-Za-z'\-]+ et al\.?,? \(?(?:19|20)\d{2}"),
}
SOFT_PLACEHOLDER = re.compile(
    r"\b(placeholders?|illustrative|to be finali[sz]ed|to be determined|pending biostatistician)\b", re.I)
CAUSAL = re.compile(r"\b(causally|causal|drives?|causes|caused by|proves|establishes that)\b", re.I)
CAUSAL_NOUN = re.compile(r"\b(?:leading|common|main|major|top|other|possible|known|root)\s+causes\b", re.I)
CAUSAL_HEDGE = re.compile(
    r"\b(may|might|suggest\w*|associat\w*|in mice|in animals?|in vitro|preclinical|hypothes\w*|"
    r"not|no|cannot|never|whether)\b|n't", re.I)
DATED = re.compile(
    r"\b(ongoing|awaited|not yet|yet exists?|to date|currently|recently|emerging|approved|"
    r"first-in-class|is the only)\b|\bno\b.{0,40}\btrials?\s+(?:yet|exists?)\b", re.I)
AS_OF = re.compile(
    r"\bas of\s+(?:\d{4}-\d{2}(?:-\d{2})?|" + MONTH + r"\.?\s+(?:\d{1,2},?\s+)?\d{4}|"
    r"\d{1,2}\s+" + MONTH + r"\.?\s+\d{4}|\d{1,2}/\d{1,2}/\d{2,4})", re.I)
DATE = re.compile(r"\d{4}-\d{2}-\d{2}|\d{1,2}\s+" + MONTH + r"\.?\s+\d{4}|" + MONTH + r"\.?\s+\d{1,2},?\s+\d{4}|"
                  r"\d{1,2}/\d{1,2}/\d{2,4}", re.I)
LABEL_PREFIX = re.compile(r"^[\s>#*_\-]*(?:\[![^\]]*\][+-]?\s*)?[*_\s]*(?:(?i:RELEASE)\s*:\s*)?[*_\s]*")
DRAFT_LINE = re.compile(r"^DRAFT\s*\(not approved\)", re.I)
APPROVAL_LINE = re.compile(r"^(?:Approved|G3)\s*[*_]*\s*:\s*(.+)$", re.I)
ABBREV_END = re.compile(r"\b(?:al|e\.g|i\.e|vs|fig|figs|p|pp|no|nos|approx|ca|cf|ref|refs|eq|sec|"
                        r"dr|mr|ms|st|vol|suppl|n|resp)\.$", re.I)
SENT_SPLIT = re.compile(r"(?<=[.!?])\s+")
HEADING = re.compile(r"^\s{0,3}(#{1,6})\s+(.*)$")
LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+\S")
REF_LIST_LINE = re.compile(r"^\s*(?:\d+[.)]|\[\d+\])\s+\S")
REF_HEADING = re.compile(r"^(?:[\dIVX]+[.)]?\s+)?(references?\b|bibliograph\w*|works cited|literature cited|"
                         r"citations\s*$|sources\s*$)", re.I)
REF_ENTRY = re.compile(r"^\s*(?:SRC-\d|S\d{2}\b|PMID|PMC\d)|(?:19|20)\d{2}|\bdoi\b|\b10\.\d{4,9}/", re.I)
REF_CALLOUT = re.compile(r"^\s*>\s*\[!(?:cite|citations?|references?|bibliography|sources)\][-+]?", re.I)
QUOTE_PREFIX = re.compile(r"^\s*(?:>\s?)+")
UNKNOWNS_HEADING = re.compile(r"\b(unknowns?|knowledge gaps?|open questions?|research gaps?)\b", re.I)
WIKILINK = re.compile(r"!?\[\[([^\[\]\n]+)\]\]")

SECTION_ALIASES = {
    "limitations": ["limitation", "unknown", "open question", "uncertaint", "gap",
                    "coverage", "caveat", "risk", "decision", "unresolved", "boundary"],
    "references": ["reference", "bibliograph", "sources", "works cited", "citations"],
}

FRONTMATTER_TYPES = {
    "literature-synthesis": "review", "review": "review", "deep-dive": "review", "references": "review",
    "proposal": "proposal", "specific-aims": "proposal",
    "design": "design", "protocol": "design",
    "research-proposal": "proposal", "manuscript": "review", "reference": "review", "review-protocol": "review",
}


def frontmatter_type(ft):
    """Exact map first, then by substring (review words win over protocol, so review-protocol is a review)."""
    ft = ft.strip().lower()
    if ft in FRONTMATTER_TYPES:
        return FRONTMATTER_TYPES[ft]
    if re.search(r"proposal|aims", ft):
        return "proposal"
    if re.search(r"review|synthesis|manuscript|reference|deep-dive", ft):
        return "review"
    if re.search(r"design|protocol", ft):
        return "design"
    return None

CONTENT_SIGNALS = {
    "design": {
        "question or objective": r"question|objective|aim|purpose|problem",
        "specification (estimand, target trial, or requirements)": r"estimand|target trial|requirement|specification|time zero",
        "bias, hazard, or failure modes": r"bias|confound|hazard|failure mode|threat",
        "analysis or test plan": r"analysis|analys[ei]s|test plan|how .* tested|statistic",
        "validation or decision rules": r"validat|falsif|stop/go|stop or go|go/no|decision rule|criteria|decision",
        "limitations or unknowns": r"limitation|unknown|uncertain|open question|knowledge gap|research gap",
        "ethics, governance, or privacy": r"ethic|governance|privacy|consent|irb|data[- ]use",
    },
    "review": {
        "question or objective": r"question|objective|aim",
        "methods and boundary": r"method|eligib|boundary|search|selection",
        "evidence table": r"\|.*\|",
        "synthesis": r"synthes|across studies|cross-study|disagree|agree",
        "limitations or unknowns": r"limitation|unknown|uncertain|open question|knowledge gap|research gap",
        "conclusion": r"conclu|implication",
    },
    "proposal": {
        "gap or significance": r"gap|significan|rationale",
        "hypothesis": r"hypothes",
        "primary outcome or estimand": r"primary outcome|estimand|endpoint",
        "analysis plan": r"analysis|model|ancova|regression",
        "sample size": r"sample size|power|not_yet_determined",
        "ethics and feasibility": r"ethic|feasib|consent",
        "limitations or unknowns": r"limitation|unknown|uncertain|open question|knowledge gap|research gap",
    },
}

PRINT_CAP = 15  # printed findings per code per document; the JSON keeps all


def pick(row, field):
    for name in COLS[field]:
        if name in row and row[name] is not None:
            return row[name].strip()
    return ""


def norm_kind(value):
    v = value.strip()
    if v.upper() in KINDS:
        return v.upper()
    return KIND_ALIASES.get(v.lower(), v)


def read_ledger(path):
    with open(path, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            raise ValueError(f"{path}: empty or headerless CSV")
        reader.fieldnames = [f.strip() for f in reader.fieldnames]
        rows = []
        for i, raw in enumerate(reader, start=2):
            row = {k: (v or "") for k, v in raw.items() if k is not None}
            rows.append((i, row))
        return reader.fieldnames, rows


def split_frontmatter(text):
    """Return (fields, scan) where scan is text with frontmatter lines blanked (line numbers kept)."""
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return {}, text
    for end in range(1, len(lines)):
        if lines[end].strip() in ("---", "..."):
            break
    else:
        return {}, text
    fields = {}
    for line in lines[1:end]:
        m = re.match(r"^([A-Za-z_][\w\-]*)\s*:\s*(.*)$", line)
        if m:
            fields[m.group(1).lower()] = m.group(2).strip().strip("'\"")
    return fields, "\n".join([""] * (end + 1) + lines[end + 1:])


def split_sections(text):
    """Return list of (heading_lower, body) using markdown headings."""
    parts, heading, buf = [], "", []
    for line in text.splitlines():
        m = re.match(r"^\s{0,3}#{1,6}\s+(.*)$", line)
        if m:
            parts.append((heading, "\n".join(buf)))
            heading, buf = m.group(1).strip().lower(), []
        else:
            buf.append(line)
    parts.append((heading, "\n".join(buf)))
    return parts


def section_text(sections, kind):
    keys = SECTION_ALIASES[kind]
    return "\n".join(body for h, body in sections if any(k in h for k in keys))


def narrative_words(text):
    """Words outside tables, code blocks, and the references section."""
    out, in_code, in_refs = [], False, False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        m = re.match(r"^\s{0,3}#{1,6}\s+(.*)$", line)
        if m:
            h = m.group(1).lower()
            in_refs = any(k in h for k in SECTION_ALIASES["references"])
            continue
        if in_code or in_refs or line.lstrip().startswith("|"):
            continue
        out.append(line)
    return len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'’\-./%]*", "\n".join(out)))


def sentences(text):
    return re.split(r"(?<=[.!?])\s+|\n\s*\n|\n\s*[-*]\s+", text)


def line_of(text, pos):
    return text.count("\n", 0, pos) + 1


def line_index(text):
    """Return a pos -> line function in O(log n) per call."""
    starts = [m.end() for m in re.finditer(r"\n", text)]
    return lambda pos: bisect.bisect_right(starts, pos) + 1


def classify_lines(scan):
    """Per line: dict(heading, level, code, refs, unknowns, list). Regions include subheadings."""
    info, in_code, in_callout = [], False, False
    refs_level = unk_level = None
    for line in scan.split("\n"):
        d = {"heading": False, "code": False, "refs": False, "ref_entry": False, "unknowns": False,
             "list": bool(LIST_ITEM.match(line)), "text": line}
        # An Obsidian reference callout (> [!cite] ...) is a reference region until the quote ends.
        if in_callout and not line.lstrip().startswith(">"):
            in_callout = False
        if not in_code and REF_CALLOUT.match(line):
            in_callout = True
        if in_callout:
            inner = QUOTE_PREFIX.sub("", line)
            d["refs"] = True
            d["list"] = bool(LIST_ITEM.match(inner))
            d["ref_entry"] = d["list"] or bool(REF_LIST_LINE.match(inner)) or bool(REF_ENTRY.search(inner))
            info.append(d)
            continue
        if line.strip().startswith("```"):
            in_code = not in_code
            d["code"] = True
        elif in_code:
            d["code"] = True
        else:
            m = HEADING.match(line)
            if m:
                level, h = len(m.group(1)), m.group(2).strip()
                d["heading"] = True
                if refs_level is not None and level <= refs_level:
                    refs_level = None
                if unk_level is not None and level <= unk_level:
                    unk_level = None
                if refs_level is None and REF_HEADING.match(h):
                    refs_level = level
                if unk_level is None and UNKNOWNS_HEADING.search(h):
                    unk_level = level
        d["refs"] = refs_level is not None and not d["heading"]
        # Inside a reference region, entry-like lines are listings; other lines are still prose.
        d["ref_entry"] = d["refs"] and (d["list"] or bool(REF_LIST_LINE.match(line)) or bool(REF_ENTRY.search(line)))
        d["unknowns"] = unk_level is not None and not d["heading"]
        info.append(d)
    return info


def is_bibliography(info, fm):
    if fm.get("type", "").lower() == "references":
        return True
    body = [d for d in info if d["text"].strip() and not d["heading"] and not d["code"]]
    refs = [d for d in body if REF_LIST_LINE.match(d["text"])
            and re.search(r"(?:19|20)\d{2}|PMID|doi|10\.\d{4}", d["text"], re.I)]
    return len(refs) >= 5 and len(refs) >= 0.6 * len(body)


def prose_units(info):
    """Return (line_no, sentence) for prose outside headings, code, frontmatter, and reference entries.
    Table rows are single units; header and separator rows are skipped."""
    block, start = [], None

    def flush():
        if not block:
            return []
        text = "\n".join(block)
        pieces, pos = [], 0
        for m in SENT_SPLIT.finditer(text):
            pieces.append((pos, text[pos:m.start()]))
            pos = m.end()
        pieces.append((pos, text[pos:]))
        merged = []  # (offset, [pieces]); only the tail of the last piece is searched, so this stays linear
        for off, piece in pieces:
            if merged and ABBREV_END.search(merged[-1][1][-1].rstrip()[-12:]):
                merged[-1][1].append(piece)
            else:
                merged.append((off, [piece]))
        out, line = [], start
        prev = 0
        for off, parts in merged:
            line += text.count("\n", prev, off)
            prev = off
            p = " ".join(parts).strip()
            if p:
                out.append((line, p))
        return out

    out = []
    for i, d in enumerate(info, start=1):
        line = d["text"]
        skip = d["heading"] or d["code"] or d["ref_entry"] or not line.strip()
        is_row = line.lstrip().startswith("|")
        if is_row and (re.match(r"^\s*\|[\s:|\-]+\|?\s*$", line)
                       or (i < len(info) and re.match(r"^\s*\|[\s:|\-]+\|?\s*$", info[i]["text"]))):
            skip = True
        if skip or is_row or d["list"]:
            out += flush()
            block, start = [], None
            if skip:
                continue
            if is_row:
                out.append((i, line.strip()))
                continue
        if start is None:
            start = i
        block.append(line)
    out += flush()
    return out


def prose_lines(info):
    return [(i, d["text"]) for i, d in enumerate(info, start=1)
            if d["text"].strip() and not (d["heading"] or d["code"] or d["ref_entry"])]


def has_stat(s):
    return bool(re.search(r"\d", s)) and bool(STAT_CI.search(s) or STAT_CS.search(s))


def is_release_line(line):
    body = LABEL_PREFIX.sub("", line).strip()
    if DRAFT_LINE.match(body):
        return True
    m = APPROVAL_LINE.match(body)
    if m:
        rest = m.group(1)
        named = re.search(r"[A-Za-z]{2,}", DATE.sub("", rest))
        return bool(DATE.search(rest)) and bool(named)
    return False


DESIGN_COL = re.compile(r"\b(design|population|participants|study type|setting|sample|cohort)\b")
RESULT_COL = re.compile(r"\b(results?|estimates?|effects?|outcomes?|findings?|hr|or|rr|95% ci|ci)\b")


def has_evidence_table(low):
    """A table header (markdown, HTML, or a quoted list in a build script) naming a design or population
    column and a result or estimate column."""
    lines = low.split("\n")
    for i, line in enumerate(lines):
        md = line.lstrip().startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|[\s:|\-]+\|?\s*$", lines[i + 1])
        other = "<th" in line or re.search(r"[\"'][^\"']{2,40}[\"']\s*,\s*[\"']", line)
        if (md or other) and DESIGN_COL.search(line) and RESULT_COL.search(line):
            return True
    return False


def detect_type(text, fm=None):
    fm = fm or {}
    ft = frontmatter_type(fm.get("type", ""))
    if ft:
        return ft
    t = text.lower()
    headings = "\n".join(m.group(2) for m in (HEADING.match(l) for l in t.splitlines()) if m)
    prop = r"hypothes(?!is-generating|es-generating)|proposal|specific aims|sample size(?!s)|power calculation"
    scores = {
        "review": len(re.findall(r"\breview\b|synthes|included (studies|reports)|literature", t)),
        # Proposal words count fully in headings and weakly in prose, so a synthesis
        # that calls its findings "hypothesis-generating" is not typed a proposal.
        "proposal": 3 * len(re.findall(prop, headings)) + len(re.findall(prop, t)) - len(re.findall(prop, headings)),
        "design": len(re.findall(r"design|estimand|requirement|bias|protocol", t)),
    }
    return max(scores, key=scores.get)


def load_ledgers(ledger_paths):
    """Read and check ledgers once. Returns a dict with findings and lookup sets."""
    L = {"errors": [], "warnings": [], "ids": set(), "kinds": {k: 0 for k in KINDS}, "u_rows": [],
         "prefix_kinds": {}, "prefix_widths": {}, "sources": set()}

    def err(code, msg, where):
        L["errors"].append({"code": code, "message": msg, "where": where})

    def warn(code, msg, where):
        L["warnings"].append({"code": code, "message": msg, "where": where})

    for path in ledger_paths:
        try:
            fields, rows = read_ledger(path)
        except (OSError, ValueError, csv.Error) as exc:
            err("ledger_unreadable", str(exc), path)
            continue
        if not any(f in fields for f in COLS["id"]) or not any(f in fields for f in COLS["kind"]):
            err("ledger_columns", f"needs an id column ({'/'.join(COLS['id'])}) and a kind column ({'/'.join(COLS['kind'])}); found {fields}", path)
            continue
        is_evidence_file = "evidence_id" in fields and "claim_id" not in fields
        for line, row in rows:
            where = f"{path}:{line}"
            rid = pick(row, "id")
            if not rid:
                err("ledger_id", "row has no id", where)
                continue
            if rid in L["ids"]:
                err("ledger_duplicate", f"duplicate id {rid}", where)
            L["ids"].add(rid)
            kind = norm_kind(pick(row, "kind"))
            status = pick(row, "status").lower()
            support = " ".join(x for x in (pick(row, "support"), pick(row, "locator"), pick(row, "source")) if x)
            for m in SOURCE_ID.finditer(" ".join(row.values())):
                L["sources"].add(re.sub(r"[:\s]", "", m.group(1)))
            if kind not in KINDS:
                err("ledger_kind", f"{rid}: kind '{pick(row, 'kind')}' is not O, I, U, or D", where)
                continue
            L["kinds"][kind] += 1
            pm = re.match(r"^(.*?)(\d+)$", rid)
            if pm and pm.group(1):
                L["prefix_kinds"].setdefault(pm.group(1), set()).add(kind)
                L["prefix_widths"].setdefault(pm.group(1), set()).add(len(pm.group(2)))
            if status == "unsupported":
                err("ledger_status", f"{rid}: 'unsupported' is not a status; cut the claim or rewrite it as a U row", where)
            elif status and status not in STATUSES:
                err("ledger_status", f"{rid}: status '{status}' is not one of {sorted(STATUSES)}", where)
            elif not status:
                err("ledger_status", f"{rid}: no status", where)
            if kind == "O":
                if not support:
                    err("o_no_locator", f"{rid}: observation with no source or locator", where)
                elif not LOCATOR_WORDS.search(support):
                    warn("o_weak_locator", f"{rid}: support '{support[:60]}' has no section, table, or page locator", where)
            if status == "supported" and not support:
                err("supported_no_support", f"{rid}: marked supported but support is empty", where)
            if kind == "D" and not support:
                err("d_no_inputs", f"{rid}: derivation with no inputs", where)
            if kind == "U":
                L["u_rows"].append((rid, pick(row, "statement"), where, pick(row, "note")))
                if not support and not is_evidence_file:
                    warn("u_no_boundary", f"{rid}: unknown does not say where you looked or what would resolve it", where)
    return L


def u_reconciled(rid, statement, docs):
    """docs: list of (text, limitations_text). True if any doc names the row by ID or by its words."""
    words = {w for w in re.findall(r"[a-z]{5,}", statement.lower())}
    for text, limits in docs:
        if rid in text:
            return True
        limits_l = limits.lower()
        if words and sum(1 for w in words if w in limits_l) / len(words) >= 0.4:
            return True
    return False


def vault_index(vault):
    stems, files = set(), set()
    for root, dirs, names in os.walk(vault):
        dirs[:] = [d for d in dirs if d not in (".git", ".obsidian", ".trash")]
        for n in names:
            files.add(n.lower())
            if n.lower().endswith(".md"):
                stems.add(n[:-3].lower())
    return stems, files


def audit(doc_path, ledger_paths, doc_type="auto", vault=None, ledger=None, extra=None):
    """Audit one document. With ledger= (pre-loaded), ledger-row findings and U reconciliation
    are left to the caller (set mode); otherwise they are reported here. extra: files read only
    for content-coverage signals (for example a build script that generates tables)."""
    with open(doc_path, encoding="utf-8") as fh:
        text = fh.read()
    fm, scan = split_frontmatter(text)
    errors, warnings = [], []
    own_ledger = ledger is None
    if own_ledger:
        ledger = load_ledgers(ledger_paths)
        errors += ledger["errors"]
        warnings += ledger["warnings"]

    def err(code, msg, where):
        errors.append({"code": code, "message": msg, "where": where})

    def warn(code, msg, where):
        warnings.append({"code": code, "message": msg, "where": where})

    def at(line):
        return f"{doc_path}:{line}"

    lineno_text, lineno = line_index(text), line_index(scan)
    info = classify_lines(scan)
    bibliography = is_bibliography(info, fm)
    if bibliography:
        for d in info:
            if not d["heading"]:
                d["refs"] = d["ref_entry"] = True

    # Placeholders and disclosed unknowns.
    disclosed = [m.group(1).strip() for m in DISCLOSED.finditer(text)]
    for pattern, label in PLACEHOLDER_ERRORS:
        for m in pattern.finditer(text):
            err("placeholder", f"{label}: '{m.group(0)}'. Explain it as [UNKNOWN: reason] or resolve it.",
                at(lineno_text(m.start())))
    unverified = len(UNVERIFIED.findall(DISCLOSED.sub("", scan)))
    unknown_items = sum(1 for d in info if d["unknowns"] and d["list"] and not DISCLOSED.search(d["text"]))

    # Approval/completion claims, tense, null wording (frontmatter excluded).
    cursor = 0
    for sent in sentences(scan):
        s = sent.strip()
        if not s:
            continue
        pos = scan.find(s[:60], cursor)
        if pos < 0:
            pos = scan.find(s[:60])
        else:
            cursor = pos
        where = at(lineno(max(pos, 0)))
        attributed = bool(SOURCE_ID.search(s)) or bool(re.search(r"\b(O-\d+|SRC|source|reported|study|trial|authors)\b", s, re.I))
        if CLAIMED_DONE.search(s) and not NEGATION.search(s) and not attributed:
            err("unrecorded_claim", "states an approval, grant, or completed validation with no record; cite the record or rephrase as planned", where)
        if PAST_WORK.search(s) and not NEGATION.search(s):
            warn("past_tense_work", "describes work as done ('we ...'); check it actually happened", where)
        if NULL_OVERCLAIM.search(s) and not NULL_SAFE.search(s):
            warn("null_overclaim", f"'{NULL_OVERCLAIM.search(s).group(0)}': check the CI supports this; "
                 "prefer 'imprecise' or 'no clear difference; effects larger than X unlikely'", where)

    # Sentence-level prose checks: headings, code, and reference lists are excluded.
    ledger_cite = None
    if ledger["ids"]:
        ledger_cite = re.compile(r"(?<![A-Za-z0-9-])(" + "|".join(re.escape(i) for i in sorted(ledger["ids"], key=len, reverse=True)) + r")\b")
    unsourced = 0
    for line, s in prose_units(info):
        for pattern, label in OVERCLAIM:
            if pattern.search(s) and not re.search(r"\b(not|no|never|without|cannot|does not)\b.{0,30}" + pattern.pattern, s, re.I):
                warn("overclaim", label, at(line))
        m = CAUSAL.search(CAUSAL_NOUN.sub("", s))
        if m and not CAUSAL_HEDGE.search(s):
            warn("causal_language", f"'{m.group(0)}': causal wording; check the design behind it supports causation", at(line))
        if has_stat(s) and not (CITATION_CS.search(s) or CITATION_CI.search(s) or TABLE_CITE.search(s)
                                or (ledger_cite and ledger_cite.search(s))):
            unsourced += 1
            warn("unsourced_number", f"statistic with no citation in the same sentence: '{s[:70]}'", at(line))

    # Line-level prose checks.
    release_found = False
    body_lines = [(i, d["text"]) for i, d in enumerate(info, start=1) if d["text"].strip()]
    for i, line in body_lines[:15]:
        if is_release_line(line):
            release_found = True
    for i, line in prose_lines(info):
        if is_release_line(line):
            continue
        m = SOFT_PLACEHOLDER.search(line)
        if m and not DISCLOSED.search(line) and not re.search(r"\bAssumption\s*:|\bU-\d+", line) \
                and not PLACEHOLDER_ERRORS[0][0].search(line):
            warn("soft_placeholder", f"'{m.group(0)}': unfinished value in prose; resolve it, or tag it [U: reason] or Assumption:", at(i))
        m = DATED.search(line)
        if m and not AS_OF.search(line):
            warn("dated_claim", f"'{m.group(0)}': date-dependent claim; add 'as of <date>' or recheck", at(i))

    # Wikilinks against a vault.
    broken = 0
    if vault:
        stems, files = vault_index(vault)
        for i, d in enumerate(info, start=1):
            if d["code"]:
                continue
            for m in WIKILINK.finditer(re.sub(r"`[^`]*`", "", d["text"])):
                target = m.group(1).split("|")[0].rstrip("\\").split("#")[0].strip()
                if not target:
                    continue
                base = target.replace("\\", "/").split("/")[-1]
                ext = os.path.splitext(base)[1].lower()
                if ext and ext != ".md" and re.match(r"^\.[a-z0-9]{2,5}$", ext):
                    ok = base.lower() in files
                else:
                    ok = (base[:-3] if base.lower().endswith(".md") else base).lower() in stems
                if not ok:
                    broken += 1
                    warn("broken_wikilink", f"[[{m.group(1)}]] does not resolve to a file in {vault}", at(i))

    sections = split_sections(scan)
    refs = section_text(sections, "references")
    limits = section_text(sections, "limitations")
    region_refs = "\n".join(d["text"] for d in info if d["refs"])
    alias_ref_lines = set()
    current_alias = False
    for i, line in enumerate(scan.split("\n"), start=1):
        m = HEADING.match(line)
        if m:
            current_alias = any(k in m.group(2).lower() for k in SECTION_ALIASES["references"])
            continue
        if current_alias:
            alias_ref_lines.add(i)

    # Cross-checks between text and ledger.
    if ledger["ids"]:
        prefixes = {re.match(r"^(.*?)(\d+)$", i).group(1) for i in ledger["ids"] if re.match(r"^(.*?)(\d+)$", i)}
        prefixes = {p for p in prefixes if p}
        if prefixes:
            pat = re.compile(r"(?<![A-Za-z0-9-])(" + "|".join(re.escape(p) for p in sorted(prefixes, key=len, reverse=True)) + r")(\d+)\b")
            for m in pat.finditer(scan):
                token = m.group(1) + m.group(2)
                if token in ledger["ids"]:
                    continue
                widths = ledger["prefix_widths"].get(m.group(1), set())
                if len(widths) == 1 and len(m.group(2)) not in widths:
                    # Different digit width from every ledger ID (for example "vitamin D3" vs D01): not an ID.
                    continue
                where = at(lineno(m.start()))
                if ledger["prefix_kinds"].get(m.group(1)) == {"U"}:
                    # A disclosed unknown missing from the ledger is a bookkeeping gap, not a defect of honesty.
                    warn("u_missing_from_ledger", f"unknown {token} is named in the text but has no ledger row", where)
                else:
                    err("dangling_id", f"text cites {token}, which is not in the ledger", where)
        if own_ledger:
            for rid, statement, where, _note in ledger["u_rows"]:
                if not u_reconciled(rid, statement, [(scan, limits)]):
                    warn("u_not_reconciled", f"{rid} is not named in the document's limitations or unknowns text", where)

    # Source IDs: tokens inside a reference list (including its subheadings) are listings, not citations.
    lines = scan.split("\n")
    cite_text = "\n".join(l for i, l in enumerate(lines, start=1)
                          if not info[i - 1]["refs"] and i not in alias_ref_lines)
    cited = {re.sub(r"[:\s]", "", m.group(1)) for m in SOURCE_ID.finditer(cite_text)}
    refs_ids = {re.sub(r"[:\s]", "", m.group(1)) for m in SOURCE_ID.finditer(refs + "\n" + region_refs)}
    if cited and not (refs.strip() or region_refs.strip()):
        warn("no_references", "source IDs are cited but no references section was found", doc_path)
    else:
        for sid in sorted(cited - refs_ids - ledger["sources"]):
            if re.match(r"(?:PMID|PMC)", sid, re.I):
                # A PMID or PMC id is globally resolvable, so an inline one missing from the
                # reference list is a bookkeeping gap, not an integrity defect.
                warn("citation_not_in_references",
                     f"{sid} is cited inline but is not in the references or ledger; add it to the list", doc_path)
            else:
                err("citation_unlisted", f"{sid} is cited but is in neither the references nor the ledger", doc_path)
    citations = {k: len(rx.findall(cite_text)) for k, rx in CITATION_KINDS.items()}
    citations["source_ids"] = len(SOURCE_ID.findall(cite_text))
    ref_entries = sum(1 for d in info if d["refs"] and REF_LIST_LINE.match(d["text"]))

    # Content coverage (warnings only; skipped for a file that is only a reference list).
    dtype = detect_type(scan, fm) if doc_type == "auto" else doc_type
    low = scan.lower()
    for path in extra or []:
        with open(path, encoding="utf-8", errors="replace") as fh:
            low += "\n" + fh.read().lower()  # coverage signals only; never scanned for claims
    if not bibliography:
        for label, rx in CONTENT_SIGNALS[dtype].items():
            if label == "evidence table" and has_evidence_table(low):
                continue
            if not re.search(rx, low):
                warn("content_gap", f"no sign of: {label}", doc_path)

    if not release_found:
        warn("release_label", "no body line near the top starting 'DRAFT (not approved)' or recording an approval "
             "('Approved:' or 'G3:' with a name and date); frontmatter status alone does not count", doc_path)

    ledger_u = ledger["kinds"]["U"] if own_ledger else 0
    return {
        "tool": "research-studio audit.py", "version": VERSION,
        "document": doc_path, "ledgers": ledger_paths, "type": dtype,
        "result": "fail" if errors else "pass",
        "summary": {
            "errors": len(errors), "warnings": len(warnings),
            "disclosed_unknowns_inline": len(disclosed),
            "unverified_markers": unverified,
            "unknowns_section_items": unknown_items,
            "ledger_rows_by_kind": ledger["kinds"] if own_ledger else {k: 0 for k in KINDS},
            "disclosed_unknowns_total": len(disclosed) + unverified + unknown_items + ledger_u,
            "narrative_words": narrative_words(scan),
            "unsourced_numbers": unsourced,
            "broken_wikilinks": broken,
            "citations": citations,
            "reference_entries": ref_entries,
            "reference_list_only": bibliography,
            "frontmatter": {k: fm[k] for k in ("type", "status", "updated", "ledger", "verification_scope") if k in fm},
        },
        "errors": errors, "warnings": warnings,
        "note": "Mechanical checks only; a pass is not scientific validation or approval.",
    }


def audit_set(doc_paths, ledger_paths, doc_type="auto", vault=None, extra=None):
    """Audit several documents that share ledgers. Ledger findings and U reconciliation are reported once."""
    ledger = load_ledgers(ledger_paths)
    reports = [audit(p, ledger_paths, doc_type, vault, ledger=ledger, extra=extra) for p in doc_paths]
    docs = {}
    for p in doc_paths:
        with open(p, encoding="utf-8") as fh:
            _, scan = split_frontmatter(fh.read())
        docs[p] = (scan, section_text(split_sections(scan), "limitations"))
    warnings = list(ledger["warnings"])
    if ledger["ids"]:
        for rid, statement, where, note in ledger["u_rows"]:
            target = [p for p in doc_paths if note and os.path.splitext(os.path.basename(p))[0].lower()
                      == os.path.splitext(note.strip("[] "))[0].split("/")[-1].lower()]
            pool = [docs[p] for p in (target or doc_paths)]
            if not u_reconciled(rid, statement, pool):
                warnings.append({"code": "u_not_reconciled",
                                 "message": f"{rid} is not named in the limitations or unknowns text of "
                                            f"{'note ' + note if target else 'any document in the set'}",
                                 "where": where})
    errors = list(ledger["errors"])
    n_err = sum(r["summary"]["errors"] for r in reports) + len(errors)
    combined = {
        "documents": len(reports), "failing_documents": sum(1 for r in reports if r["errors"]),
        "errors": n_err, "warnings": sum(r["summary"]["warnings"] for r in reports) + len(warnings),
        "ledger_errors": errors, "ledger_warnings": warnings,
        "ledger_rows_by_kind": ledger["kinds"],
        "disclosed_unknowns_total": sum(r["summary"]["disclosed_unknowns_total"] for r in reports) + ledger["kinds"]["U"],
        "result": "fail" if n_err else "pass",
    }
    return {"tool": "research-studio audit.py", "version": VERSION, "ledgers": ledger_paths,
            "documents": reports, "combined": combined,
            "note": "Mechanical checks only; a pass is not scientific validation or approval."}


def render_findings(items, label):
    lines, seen = [], {}
    for f in items:
        seen[f["code"]] = seen.get(f["code"], 0) + 1
        if seen[f["code"]] <= PRINT_CAP:
            lines.append(f"{label} {f['where']}  [{f['code']}] {f['message']}")
    for code, n in seen.items():
        if n > PRINT_CAP:
            lines.append(f"{label} [{code}] {n - PRINT_CAP} more not shown ({n} total; --json lists all)")
    return lines


def render(report, note=True):
    s = report["summary"]
    lines = [
        f"audit: {report['result']}  {report['document']}  ({report['type']}"
        f"{', reference list' if s['reference_list_only'] else ''}, {s['narrative_words']} narrative words)",
        f"errors {s['errors']}, warnings {s['warnings']}, disclosed unknowns {s['disclosed_unknowns_total']} "
        f"(inline {s['disclosed_unknowns_inline']}, UNVERIFIED {s['unverified_markers']}, "
        f"unknowns-section items {s['unknowns_section_items']}, ledger U {s['ledger_rows_by_kind']['U']})",
    ]
    lines += render_findings(report["errors"], "ERROR  ")
    lines += render_findings(report["warnings"], "warning")
    if note:
        lines.append(report["note"])
    return "\n".join(lines)


def render_set(rs):
    c = rs["combined"]
    out = [render(r, note=False) + "\n" for r in rs["documents"]]
    if c["ledger_errors"] or c["ledger_warnings"]:
        out.append("ledger (shared):")
        out += render_findings(c["ledger_errors"], "ERROR  ")
        out += render_findings(c["ledger_warnings"], "warning")
    out.append(f"combined: {c['result']}  {c['documents']} documents, {c['failing_documents']} failing, "
               f"errors {c['errors']}, warnings {c['warnings']}, disclosed unknowns {c['disclosed_unknowns_total']}")
    out.append(rs["note"])
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Claim audit that counts disclosed unknowns instead of penalizing them.")
    ap.add_argument("documents", nargs="+", metavar="document")
    ap.add_argument("--ledger", action="append", default=[], help="CSV ledger; repeatable; shared by all documents")
    ap.add_argument("--type", choices=["auto", "design", "review", "proposal"], default="auto")
    ap.add_argument("--vault", help="check each [[wikilink]] resolves to a .md file under this directory")
    ap.add_argument("--extra", action="append", default=[],
                    help="file read only for content-coverage signals (for example generated tables); repeatable")
    ap.add_argument("--json", action="store_true", help="print JSON instead of text")
    ap.add_argument("--out", help="write the JSON report to this NEW path (never overwrites)")
    ap.add_argument("--version", action="version", version=VERSION)
    args = ap.parse_args(argv)
    for d in args.documents + args.extra:
        if not os.path.isfile(d):
            print(f"no such file: {d}", file=sys.stderr)
            return 2
    if args.vault and not os.path.isdir(args.vault):
        print(f"no such vault directory: {args.vault}", file=sys.stderr)
        return 2
    if args.out and os.path.exists(args.out):
        print(f"refusing to overwrite existing file: {args.out}", file=sys.stderr)
        return 2
    if len(args.documents) == 1:
        report = audit(args.documents[0], args.ledger, args.type, args.vault, extra=args.extra)
        text, failed = render(report), bool(report["errors"])
    else:
        report = audit_set(args.documents, args.ledger, args.type, args.vault, extra=args.extra)
        text, failed = render_set(report), report["combined"]["errors"] > 0
    if args.out:
        with open(args.out, "x", encoding="utf-8") as fh:
            json.dump(report, fh, indent=2)
    print(json.dumps(report, indent=2) if args.json else text)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
