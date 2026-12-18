#!/usr/bin/env python3
"""Validate the claim list + evidence table and build the numbered reference list.

Usage: python3 check_claims.py --work /app/work [--claims work/claims.json]

Hard gates (exit 1):
  - case_id; writing_task (genre recommended, word_limit honoured later in draft check)
  - claims non-empty, unique ids C01…; text/draft_sentence/type/strength/status enums
  - strength_rationale complete and its deterministic grade equals `strength` (grade_evidence.py)
  - evidence: source_id exists; block exists in that source; quote is VERBATIM there;
    support_scope enum; note explains why it supports (≥10 chars)
  - status consistent with evidence scopes; unsupported claims need evidence_gap and in_draft=false
  - numbers on the claim/sentence must occur in the cited source texts
  - wording must not overclaim relative to strength/design (language_audit.py errors)
Writes:
  claims_validation.json, references.json (numbered [1]..[N] from cited sources),
  reference_map.json ({source_id: number}), evidence_grades.json, language_report.json
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from grade_evidence import grade_from_rationale, validate_rationale, explain  # noqa: E402
from language_audit import audit_claims  # noqa: E402
from skilllib import find_quote, norm_key, norm_text, read_json, truncate, write_json  # noqa: E402

TYPES = {"empirical", "mechanistic", "comparative", "review", "background", "methodological", "clinical"}
STRENGTHS = {"strong", "moderate", "weak", "insufficient"}
STATUSES = {"supported", "partially_supported", "contradicted", "unsupported"}
SCOPES = {"supports", "partially_supports", "contradicts", "context"}
STOP = set("the of and to in a is are was were be been being for on with as by at from that this these those it its "
           "we our they their than then which who whom whose not no but or an can could may might should would will "
           "have has had do does did into between among within without using used use shown show shows results result "
           "study studies data figure table fig et al".split())


def tokens(s):
    return [t for t in re.findall(r"[a-z0-9]+|[\u4e00-\u9fff]", norm_key(s)) if t not in STOP]


def num_tokens(s):
    out = []
    for m in re.finditer(r"(?<![\w.])(\d+(?:\.\d+)?(?:\s*[%％])?|\d+(?:\.\d+)?\s*(?:pp|ms|min|h|°C|K|mg|kg|mL|μL|nm|mm|cm|km|Hz|kHz|MHz|GHz|eV|mV|mA|dB|fold|倍|例|人|天|周|月|年))",
                         str(s or "")):
        raw = m.group(1).strip()
        if re.fullmatch(r"\d+", raw) and len(raw) < 2:
            continue
        out.append(raw)
    return out


def suggest(blocks, quote, source_id, k=3):
    qt = set(tokens(quote))
    if not qt:
        return []
    scored = []
    for b in blocks:
        if source_id and b["source_id"] != source_id:
            continue
        bt = set(tokens(b["text"]))
        sc = len(qt & bt) / (len(qt) + 1e-9)
        if sc > 0.1:
            scored.append((sc, b))
    scored.sort(key=lambda x: -x[0])
    return [(b["id"], b.get("page"), truncate(b["text"], 90)) for _, b in scored[:k]]


def build_references(sources, blocks, cited_source_ids):
    src_by_id = {s["source_id"]: s for s in sources}
    refs = []
    mapping = {}
    for i, sid in enumerate(sorted(cited_source_ids), 1):
        s = src_by_id.get(sid, {})
        title = s.get("title") or ""
        stem = Path(s.get("name", "")).stem
        title_real = bool(title) and title != stem and len(title) > 6
        authors = s.get("authors") or ""
        year = s.get("year")
        venue = s.get("venue") or ""
        doi = s.get("doi")
        missing = []
        if not title_real:
            missing.append("title")
        if not authors:
            missing.append("authors")
        if not year:
            missing.append("year")
        if not venue:
            missing.append("venue")
        if not doi:
            missing.append("doi")
        complete = title_real and bool(year) and bool(doi or authors or venue)
        entry = {
            "ref_number": i, "ref_id": f"R{i:02d}", "source_id": sid, "file": s.get("name"),
            "sha256": s.get("sha256"),
            "title": title if title_real else "",
            "authors": authors, "year": year, "venue": venue, "doi": doi,
            "metadata_status": "complete" if complete else "incomplete",
            "missing_fields": missing,
            "needs_manual_check": not complete,
            "design_hints": s.get("study_design_hints") or [],
            "citation": format_citation(authors, year, title if title_real else "", venue, doi),
        }
        refs.append(entry)
        mapping[sid] = i
    return refs, mapping


def format_citation(authors, year, title, venue, doi):
    a = (authors or "Unknown authors").strip().rstrip(".,")
    parts = [f"{a}. ({year or 'n.d.'}). {title or '[title missing]'}."]
    if venue:
        parts.append(f"{venue.strip().rstrip('.')}.")
    if doi:
        parts.append(f"https://doi.org/{doi}")
    return " ".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--claims", default="")
    args = ap.parse_args()
    work = Path(args.work)
    claims_path = Path(args.claims) if args.claims else work / "claims.json"
    claims = read_json(claims_path, {}) or {}
    meta = read_json(work / "source_meta.json", {}) or {}
    sources = read_json(work / "sources.json", []) or []
    blocks = read_json(work / "blocks.json", []) or []
    errors, warnings = [], []
    stats = {"claims": 0, "evidence": 0, "strengths": {}, "statuses": {}, "sources_cited": []}

    def err(code, msg):
        errors.append({"code": code, "message": msg})

    def warn(code, msg):
        warnings.append({"code": code, "message": msg})

    if not claims:
        err("claims_missing", f"{claims_path} missing/unreadable. Write claims.json following templates/claims.template.json")
        write_json(work / "claims_validation.json", {"ok": False, "errors": errors, "warnings": warnings, "stats": stats})
        print("RESULT: FAIL claims_missing")
        return 1
    case_id = str(claims.get("case_id") or "")
    if not case_id:
        err("case_id", "claims.case_id is required")
    elif meta.get("case_id") and case_id != meta["case_id"]:
        err("case_id_mismatch", f"claims.case_id={case_id!r} != input case_id={meta['case_id']!r}")
    wt = claims.get("writing_task") or {}
    if not str(wt.get("genre") or "").strip():
        warn("writing_task_genre", "writing_task.genre is empty (e.g. introduction/results/discussion/abstract/review)")
    if wt.get("word_limit") in (None, "", 0):
        warn("word_limit_missing", "writing_task.word_limit not set; if task.md/case.json gives a length limit, record it")
    elif not isinstance(wt.get("word_limit"), (int, float)) or wt["word_limit"] <= 0:
        err("word_limit", "writing_task.word_limit must be a positive number")
    if not str(wt.get("audience") or "").strip():
        warn("audience", "writing_task.audience is empty; state who reads the draft")

    clist = claims.get("claims") or []
    if not isinstance(clist, list) or not clist:
        err("claims_empty", "claims[] must contain at least one claim")
        clist = []
    ids = []
    src_by_id = {s["source_id"]: s for s in sources}
    blocks_by_src = {}
    for b in blocks:
        blocks_by_src.setdefault(b["source_id"], []).append(b)
    cited = set()
    for i, c in enumerate(clist):
        cid = str(c.get("id") or f"C{i+1:02d}")
        ids.append(cid)
        ctx = f"claim {cid}"
        text = str(c.get("text") or "").strip()
        ds = str(c.get("draft_sentence") or "").strip()
        if not text:
            err("claim_text", f"{ctx}: text is required (the claim, one sentence)")
        if not ds:
            err("claim_draft_sentence", f"{ctx}: draft_sentence is required (the exact sentence that will appear in draft.md)")
        ctype = str(c.get("type") or "").lower()
        if ctype not in TYPES:
            err("claim_type", f"{ctx}: type={ctype!r} not in {sorted(TYPES)}")
        strength = str(c.get("strength") or "").lower()
        if strength not in STRENGTHS:
            err("claim_strength", f"{ctx}: strength={strength!r} not in {sorted(STRENGTHS)}")
        status = str(c.get("status") or "").lower()
        if status not in STATUSES:
            err("claim_status", f"{ctx}: status={status!r} not in {sorted(STATUSES)}")
        stats["strengths"][strength] = stats["strengths"].get(strength, 0) + 1
        stats["statuses"][status] = stats["statuses"].get(status, 0) + 1
        rationale = c.get("strength_rationale") or {}
        rprobs = validate_rationale(rationale)
        for p in rprobs:
            err("rationale", f"{ctx}: {p}")
        if not rprobs:
            g, sc = grade_from_rationale(rationale)
            if g != strength:
                err("strength_mismatch", f"{ctx}: strength={strength!r} but grade_evidence.py suggests {g!r} (score {sc}). "
                    f"Either add stronger/weaker facts to strength_rationale (design_grade/replication/consistency/sample) "
                    f"or change strength to {g!r}. {explain(rationale)}")
        evidence = c.get("evidence") or []
        if not isinstance(evidence, list):
            err("claim_evidence", f"{ctx}: evidence must be a list")
            evidence = []
        scopes = []
        if status != "unsupported" and not evidence:
            err("claim_no_evidence", f"{ctx}: status={status} requires >=1 evidence item with a verbatim quote")
        if status == "unsupported":
            if not str(c.get("evidence_gap") or "").strip():
                err("evidence_gap", f"{ctx}: unsupported claim needs evidence_gap (what evidence is missing)")
            if c.get("in_draft", True) is not False:
                err("unsupported_in_draft", f"{ctx}: unsupported claims must set in_draft=false and not appear in the draft")
        for ei, e in enumerate(evidence):
            ectx = f"{ctx} evidence[{ei}]"
            sid = str(e.get("source_id") or "")
            blk = str(e.get("block") or "")
            quote = str(e.get("quote") or "")
            scope = str(e.get("support_scope") or "").lower()
            note = str(e.get("note") or "").strip()
            if scope not in SCOPES:
                err("support_scope", f"{ectx}: support_scope={scope!r} not in {sorted(SCOPES)}")
            scopes.append(scope)
            if not sid or sid not in src_by_id:
                err("evidence_source_unknown", f"{ectx}: source_id={sid!r} not in sources.json "
                    f"(have {sorted(src_by_id)})")
                continue
            cited.add(sid)
            if not quote:
                err("evidence_quote", f"{ectx}: quote is required (verbatim sentence from the source)")
                continue
            if len(note) < 10:
                err("evidence_note", f"{ectx}: note must explain why this quote supports the claim (>=10 chars)")
            sblocks = blocks_by_src.get(sid, [])
            res = find_quote(sblocks, quote, start_block=blk or None)
            if not res.get("ok"):
                sug = suggest(sblocks, quote, sid)
                hint = "; ".join(f"{x[0]} p.{x[1]} {x[2]}" for x in sug) if sug else "no close block"
                err("evidence_quote_not_found", f"{ectx}: quote not verbatim in {sid} at {blk or '-'} -> {res.get('reason')}. "
                    f"Copy an exact sentence from the source. Similar blocks: {hint}")
            else:
                if blk and res.get("block_id") and not res.get("spans_blocks") and res["block_id"] != blk:
                    warn("evidence_block_loose", f"{ectx}: quote found at {res['block_id']} but block={blk}")
                e.setdefault("locator", f"{sid} p.{res.get('page')} "
                                        f"{('§' + res['section']) if res.get('section') else ''} [{res.get('block_id')}]")
            stats["evidence"] += 1
        # status vs scopes
        if status == "supported" and ("supports" not in scopes or "contradicts" in scopes):
            err("status_scope", f"{ctx}: status=supported needs >=1 supports and no contradicts "
                f"(scopes={scopes}); use partially_supported/contradicted and record the conflict")
        if status == "partially_supported" and not ({"supports", "partially_supports"} & set(scopes)):
            err("status_scope", f"{ctx}: status=partially_supported needs at least one supports/partially_supports quote")
        if status == "contradicted" and "contradicts" not in scopes:
            err("status_scope", f"{ctx}: status=contradicted needs a quote with support_scope=contradicts")
        # numbers grounded
        cited_sids = {e.get("source_id") for e in evidence if e.get("source_id") in blocks_by_src}
        all_src_text = " ".join(norm_text(b["text"]) for b in blocks if b["source_id"] in cited_sids)
        if not all_src_text:
            all_src_text = " ".join(norm_text(b["text"]) for b in blocks)
        for nt in num_tokens(f"{text} {ds}"):
            num = re.sub(r"[^\d.%]", "", nt)
            if num and num not in all_src_text:
                err("number_ungrounded", f"{ctx}: number {nt!r} does not occur in the cited sources; "
                    f"cite a source that reports it or remove the number")
    if len(ids) != len(set(ids)):
        err("claim_ids", f"duplicate claim ids: {ids}")
    # language audit
    lang = audit_claims(claims)
    for f in lang["flags"]:
        if f["severity"] == "error":
            err(f["rule"], f"claim {f['claim_id']}: {f['matched']} in {f['sentence']!r} -> {f['suggestion']}")
        else:
            warn(f["rule"], f"claim {f['claim_id']}: {f['matched']} -> {f['suggestion']}")
    # conflicts
    conflicts = claims.get("conflicts") or []
    for ci, cf in enumerate(conflicts):
        for ei, e in enumerate(cf.get("sources") or []):
            sid = str(e.get("source_id") or "")
            if sid not in blocks_by_src:
                err("conflict_source", f"conflicts[{ci}].sources[{ei}]: unknown source {sid!r}")
                continue
            if e.get("quote") and not find_quote(blocks_by_src[sid], e["quote"], start_block=e.get("block") or None).get("ok"):
                err("conflict_quote", f"conflicts[{ci}].sources[{ei}]: quote not verbatim in {sid}")
    has_contra = any(x == "contradicts" for c in clist for x in
                     [str((e or {}).get("support_scope") or "").lower() for e in (c.get("evidence") or [])])
    if has_contra and not conflicts:
        warn("conflict_unrecorded", "some evidence has support_scope=contradicts but conflicts[] is empty; record the conflict")
    if not isinstance(claims.get("uncertainties", []), list):
        warn("uncertainties", "uncertainties should be a list of strings")

    # references from cited sources
    refs, mapping = build_references(sources, blocks, cited)
    stats["sources_cited"] = sorted(cited)
    for r in refs:
        if r["needs_manual_check"]:
            warn("reference_incomplete", f"reference {r['ref_number']} ({r['source_id']}) missing metadata: "
                                         f"{r['missing_fields']}; mark in uncertainties and verify manually")
    write_json(work / "references.json", refs)
    write_json(work / "reference_map.json", {"source_id_to_number": mapping,
                                             "note": "use [number] citation markers in draft.md (e.g. [1] or [1,2])"})
    write_json(work / "evidence_grades.json", {"grades": [{"claim_id": c.get("id"), "stem": grade_from_rationale(
        c.get("strength_rationale") or {}), **explain(c.get("strength_rationale") or {})} for c in clist]})
    write_json(work / "language_report.json", lang)
    stats["claims"] = len(clist)
    ok = not errors
    write_json(work / "claims_validation.json", {"ok": ok, "errors": errors, "warnings": warnings, "stats": stats,
                                                "references": [{"n": r["ref_number"], "source_id": r["source_id"],
                                                                "metadata_status": r["metadata_status"]} for r in refs]})
    print(f"RESULT: {'PASS' if ok else 'FAIL'} ({stats['claims']} claims, {stats['evidence']} evidence items, "
          f"{len(refs)} references; strengths={stats['strengths']}, statuses={stats['statuses']})")
    if warnings:
        print(f"WARNINGS ({len(warnings)}):")
        for w in warnings[:20]:
            print(f"  - [{w['code']}] {w['message']}")
    if errors:
        print(f"ERRORS ({len(errors)}):")
        for e in errors[:40]:
            print(f"  - [{e['code']}] {e['message']}")
        print("Fix claims.json and re-run check_claims.py. Do not edit the validator.")
    else:
        print("REFERENCE MAP:", mapping, "-> use [n] markers in draft.md")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
