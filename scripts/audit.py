#!/usr/bin/env python3
"""Mechanical claim audit for research-studio documents.

Errors are integrity defects only. Disclosed unknowns are counted, never
penalized. Headings are never required. Python standard library only.

Usage:
  audit.py DOC.md [--ledger LEDGER.csv ...] [--type design|review|proposal|auto]
           [--json] [--out NEW_PATH]
Exit code: 0 if no errors, 1 if errors, 2 on usage or input problems.
"""
import argparse
import csv
import json
import os
import re
import sys

VERSION = "1.2.0"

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

SECTION_ALIASES = {
    "limitations": ["limitation", "unknown", "open question", "uncertaint", "gap",
                    "coverage", "caveat", "risk", "decision", "unresolved", "boundary"],
    "references": ["reference", "bibliograph", "sources", "works cited", "citations"],
}

CONTENT_SIGNALS = {
    "design": {
        "question or objective": r"question|objective|aim|purpose|problem",
        "specification (estimand, target trial, or requirements)": r"estimand|target trial|requirement|specification|time zero",
        "bias, hazard, or failure modes": r"bias|confound|hazard|failure mode|threat",
        "analysis or test plan": r"analysis|analys[ei]s|test plan|how .* tested|statistic",
        "validation or decision rules": r"validat|falsif|stop/go|stop or go|go/no|decision rule|criteria|decision",
        "limitations or unknowns": r"limitation|unknown|uncertain",
        "ethics, governance, or privacy": r"ethic|governance|privacy|consent|irb|data[- ]use",
    },
    "review": {
        "question or objective": r"question|objective|aim",
        "methods and boundary": r"method|eligib|boundary|search|selection",
        "evidence table": r"\|.*\|",
        "synthesis": r"synthes|across studies|cross-study|disagree|agree",
        "limitations or unknowns": r"limitation|unknown|uncertain",
        "conclusion": r"conclu|implication",
    },
    "proposal": {
        "gap or significance": r"gap|significan|rationale",
        "hypothesis": r"hypothes",
        "primary outcome or estimand": r"primary outcome|estimand|endpoint",
        "analysis plan": r"analysis|model|ancova|regression",
        "sample size": r"sample size|power|not_yet_determined",
        "ethics and feasibility": r"ethic|feasib|consent",
        "limitations or unknowns": r"limitation|unknown|uncertain",
    },
}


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


def detect_type(text):
    t = text.lower()
    scores = {
        "review": len(re.findall(r"\breview\b|synthes|included (studies|reports)", t)),
        "proposal": 3 * len(re.findall(r"hypothes|proposal|sample size|power calculation", t)),
        "design": len(re.findall(r"design|estimand|requirement|bias|protocol", t)),
    }
    return max(scores, key=scores.get)


def audit(doc_path, ledger_paths, doc_type="auto"):
    with open(doc_path, encoding="utf-8") as fh:
        text = fh.read()
    errors, warnings = [], []

    def err(code, msg, where):
        errors.append({"code": code, "message": msg, "where": where})

    def warn(code, msg, where):
        warnings.append({"code": code, "message": msg, "where": where})

    # Placeholders and disclosed unknowns.
    disclosed = [m.group(1).strip() for m in DISCLOSED.finditer(text)]
    for pattern, label in PLACEHOLDER_ERRORS:
        for m in pattern.finditer(text):
            err("placeholder", f"{label}: '{m.group(0)}'. Explain it as [UNKNOWN: reason] or resolve it.",
                f"{doc_path}:{line_of(text, m.start())}")

    # Approval/completion claims, tense, overclaims.
    for sent in sentences(text):
        s = sent.strip()
        if not s:
            continue
        pos = text.find(s[:60])
        where = f"{doc_path}:{line_of(text, max(pos, 0))}"
        attributed = bool(SOURCE_ID.search(s)) or bool(re.search(r"\b(O-\d+|SRC|source|reported|study|trial|authors)\b", s, re.I))
        if CLAIMED_DONE.search(s) and not NEGATION.search(s) and not attributed:
            err("unrecorded_claim", "states an approval, grant, or completed validation with no record; cite the record or rephrase as planned", where)
        if PAST_WORK.search(s) and not NEGATION.search(s):
            warn("past_tense_work", "describes work as done ('we ...'); check it actually happened", where)
        if NULL_OVERCLAIM.search(s) and not NULL_SAFE.search(s):
            warn("null_overclaim", f"'{NULL_OVERCLAIM.search(s).group(0)}': check the CI supports this; "
                 "prefer 'imprecise' or 'no clear difference; effects larger than X unlikely'", where)
        for pattern, label in OVERCLAIM:
            if pattern.search(s) and not re.search(r"\b(not|no|never|without|cannot|does not)\b.{0,30}" + pattern.pattern, s, re.I):
                warn("overclaim", label, where)

    sections = split_sections(text)
    refs = section_text(sections, "references")
    limits = section_text(sections, "limitations")

    # Ledger checks.
    ledger_ids, kinds_count, u_rows = set(), {k: 0 for k in KINDS}, []
    prefix_kinds, prefix_widths = {}, {}
    ledger_sources = set()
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
            if rid in ledger_ids:
                err("ledger_duplicate", f"duplicate id {rid}", where)
            ledger_ids.add(rid)
            kind = norm_kind(pick(row, "kind"))
            status = pick(row, "status").lower()
            support = " ".join(x for x in (pick(row, "support"), pick(row, "locator"), pick(row, "source")) if x)
            for m in SOURCE_ID.finditer(" ".join(row.values())):
                ledger_sources.add(re.sub(r"[:\s]", "", m.group(1)))
            if kind not in KINDS:
                err("ledger_kind", f"{rid}: kind '{pick(row, 'kind')}' is not O, I, U, or D", where)
                continue
            kinds_count[kind] += 1
            pm = re.match(r"^(.*?)(\d+)$", rid)
            if pm and pm.group(1):
                prefix_kinds.setdefault(pm.group(1), set()).add(kind)
                prefix_widths.setdefault(pm.group(1), set()).add(len(pm.group(2)))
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
                u_rows.append((rid, pick(row, "statement"), where))
                if not support and not is_evidence_file:
                    warn("u_no_boundary", f"{rid}: unknown does not say where you looked or what would resolve it", where)

    # Cross-checks between text and ledger.
    if ledger_ids:
        prefixes = {re.match(r"^(.*?)(\d+)$", i).group(1) for i in ledger_ids if re.match(r"^(.*?)(\d+)$", i)}
        prefixes = {p for p in prefixes if p}
        if prefixes:
            pat = re.compile(r"(?<![A-Za-z0-9-])(" + "|".join(re.escape(p) for p in sorted(prefixes, key=len, reverse=True)) + r")(\d+)\b")
            for m in pat.finditer(text):
                token = m.group(1) + m.group(2)
                if token in ledger_ids:
                    continue
                widths = prefix_widths.get(m.group(1), set())
                if len(widths) == 1 and len(m.group(2)) not in widths:
                    # Different digit width from every ledger ID (for example "vitamin D3" vs D01): not an ID.
                    continue
                where = f"{doc_path}:{line_of(text, m.start())}"
                if prefix_kinds.get(m.group(1)) == {"U"}:
                    # A disclosed unknown missing from the ledger is a bookkeeping gap, not a defect of honesty.
                    warn("u_missing_from_ledger", f"unknown {token} is named in the text but has no ledger row", where)
                else:
                    err("dangling_id", f"text cites {token}, which is not in the ledger", where)
        limits_l = limits.lower()
        for rid, statement, where in u_rows:
            if rid in text:
                continue
            words = {w for w in re.findall(r"[a-z]{5,}", statement.lower())}
            hit = sum(1 for w in words if w in limits_l)
            if not words or hit / len(words) < 0.4:
                warn("u_not_reconciled", f"{rid} is not named in the document's limitations or unknowns text", where)

    cited = {re.sub(r"[:\s]", "", m.group(1)) for m in SOURCE_ID.finditer(text)}
    refs_ids = {re.sub(r"[:\s]", "", m.group(1)) for m in SOURCE_ID.finditer(refs)}
    if cited and not refs.strip():
        warn("no_references", "source IDs are cited but no references section was found", doc_path)
    else:
        for sid in sorted(cited - refs_ids - ledger_sources):
            err("citation_unlisted", f"{sid} is cited but is in neither the references nor the ledger", doc_path)

    # Content coverage (warnings only).
    dtype = detect_type(text) if doc_type == "auto" else doc_type
    low = text.lower()
    for label, rx in CONTENT_SIGNALS[dtype].items():
        if not re.search(rx, low):
            warn("content_gap", f"no sign of: {label}", doc_path)

    head = "\n".join(text.splitlines()[:15]).lower()
    if not re.search(r"draft|provisional|not approved|approved by", head):
        warn("release_label", "no DRAFT or approval label near the top", doc_path)

    return {
        "tool": "research-studio audit.py", "version": VERSION,
        "document": doc_path, "ledgers": ledger_paths, "type": dtype,
        "result": "fail" if errors else "pass",
        "summary": {
            "errors": len(errors), "warnings": len(warnings),
            "disclosed_unknowns_inline": len(disclosed),
            "ledger_rows_by_kind": kinds_count,
            "disclosed_unknowns_total": len(disclosed) + kinds_count["U"],
            "narrative_words": narrative_words(text),
        },
        "errors": errors, "warnings": warnings,
        "note": "Mechanical checks only; a pass is not scientific validation or approval.",
    }


def render(report):
    s = report["summary"]
    lines = [
        f"audit: {report['result']}  ({report['type']}, {s['narrative_words']} narrative words)",
        f"errors {s['errors']}, warnings {s['warnings']}, disclosed unknowns {s['disclosed_unknowns_total']} "
        f"(inline {s['disclosed_unknowns_inline']}, ledger U {s['ledger_rows_by_kind']['U']})",
    ]
    for e in report["errors"]:
        lines.append(f"ERROR   {e['where']}  [{e['code']}] {e['message']}")
    for w in report["warnings"]:
        lines.append(f"warning {w['where']}  [{w['code']}] {w['message']}")
    lines.append(report["note"])
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Claim audit that counts disclosed unknowns instead of penalizing them.")
    ap.add_argument("document")
    ap.add_argument("--ledger", action="append", default=[], help="CSV ledger; repeatable")
    ap.add_argument("--type", choices=["auto", "design", "review", "proposal"], default="auto")
    ap.add_argument("--json", action="store_true", help="print JSON instead of text")
    ap.add_argument("--out", help="write the JSON report to this NEW path (never overwrites)")
    ap.add_argument("--version", action="version", version=VERSION)
    args = ap.parse_args(argv)
    if not os.path.isfile(args.document):
        print(f"no such document: {args.document}", file=sys.stderr)
        return 2
    if args.out and os.path.exists(args.out):
        print(f"refusing to overwrite existing file: {args.out}", file=sys.stderr)
        return 2
    report = audit(args.document, args.ledger, args.type)
    if args.out:
        with open(args.out, "x", encoding="utf-8") as fh:
            json.dump(report, fh, indent=2)
    print(json.dumps(report, indent=2) if args.json else render(report))
    return 1 if report["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
