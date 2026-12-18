#!/usr/bin/env python3
"""Validate draft.md against the claim list: mapping, citations, numbers, wording, length.

Usage: python3 validate_draft.py --work /app/work [--draft work/draft.md]

Hard gates (exit 1):
  - claims_validation.json is PASS; draft.md exists, no TODO/[citation] placeholders
  - every in-draft claim's draft_sentence appears verbatim in draft.md
  - sentences with evidence carry [n] citation markers whose numbers map exactly to the
    claim's evidence sources (no missing citation, no unrelated citation)
  - numbers in a claim sentence occur in that claim's cited source texts
  - wording does not overclaim relative to strength/design (language_audit)
  - every draft sentence containing numeric facts is covered by a claim; mapped ratio >= 0.5
  - all [n] markers resolve to the reference list; every reference is cited at least once
  - unsupported claims must not be asserted in the draft
  - word count within 80%-115% of writing_task.word_limit (if given)
  - required_sections / required_terms (if given) appear in the draft
Writes <work>/draft_validation.json.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from language_audit import audit_claim  # noqa: E402
from skilllib import norm_text, read_json, read_text, split_sentences, truncate, word_count, write_json  # noqa: E402

PLACEHOLDER_RE = re.compile(r"\[(?:citation|cite|ref|source|insert)[^\]]*\]|\bTBD\b|\bTODO\b|待补|待引用", re.I)
MARKER_RE = re.compile(r"\[(\d+(?:\s*[,;–\-]\s*\d+)*)\]")


def num_tokens(s):
    out = []
    for m in re.finditer(r"(?<![\w.])(\d+(?:\.\d+)?(?:\s*[%％])?|\d+(?:\.\d+)?\s*(?:pp|ms|min|h|°C|K|mg|kg|mL|μL|nm|mm|cm|km|Hz|kHz|MHz|GHz|eV|mV|mA|dB|fold|倍|例|人|天|周|月|年))",
                         str(s or "")):
        raw = m.group(1).strip()
        if re.fullmatch(r"\d+", raw) and len(raw) < 2:
            continue
        out.append(raw)
    return out


def parse_markers(text):
    nums = []
    for m in MARKER_RE.finditer(text or ""):
        inner = m.group(1)
        for part in re.split(r"[,;]", inner):
            part = part.strip()
            if not part:
                continue
            rng = re.match(r"^(\d+)\s*[–\-]\s*(\d+)$", part)
            if rng:
                a, b = int(rng.group(1)), int(rng.group(2))
                nums.extend(range(min(a, b), max(a, b) + 1))
            elif part.isdigit():
                nums.append(int(part))
    return nums


def substantive(s):
    s = (s or "").strip()
    if not s:
        return False
    cjk = len(re.findall(r"[\u4e00-\u9fff]", s))
    latin = len(re.findall(r"[A-Za-z]+", s))
    return cjk >= 8 or latin >= 5


def body_text_and_headings(md):
    """Split markdown into body (before a References heading) and headings; ignore fenced code."""
    body_lines, headings = [], []
    in_refs = False
    in_code = False
    for line in (md or "").splitlines():
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        m = re.match(r"^\s{0,3}(#{1,6})\s+(.*)$", line)
        if m:
            h = m.group(2).strip()
            headings.append(h)
            if re.match(r"^(references?|bibliography|参考文献)\s*$", h, re.I):
                in_refs = True
            continue
        if not in_refs:
            body_lines.append(line)
    return "\n".join(body_lines), headings


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--draft", default="")
    args = ap.parse_args()
    work = Path(args.work)
    draft_path = Path(args.draft) if args.draft else work / "draft.md"
    claims = read_json(work / "claims.json", {}) or {}
    cv = read_json(work / "claims_validation.json", {}) or {}
    refs = read_json(work / "references.json", []) or []
    rmap = (read_json(work / "reference_map.json", {}) or {}).get("source_id_to_number", {}) or {}
    blocks = read_json(work / "blocks.json", []) or []
    errors, warnings = [], []
    stats = {}

    def err(code, msg):
        errors.append({"code": code, "message": msg})

    def warn(code, msg):
        warnings.append({"code": code, "message": msg})

    if not cv.get("ok"):
        err("claims_not_valid", "claims_validation.json is not PASS: run check_claims.py and fix claims.json first")
    if not draft_path.exists():
        err("draft_missing", f"{draft_path} not found. Write the draft (markdown) with exact claim sentences.")
        write_json(work / "draft_validation.json", {"ok": False, "errors": errors, "warnings": warnings, "stats": stats})
        print("RESULT: FAIL draft_missing")
        return 1
    md = read_text(draft_path)
    if not md.strip():
        err("draft_empty", "draft.md is empty")
    if PLACEHOLDER_RE.search(md):
        err("placeholder", f"draft contains placeholder text: {truncate(PLACEHOLDER_RE.search(md).group(0), 40)!r}")
    body, headings = body_text_and_headings(md)
    norm_body = norm_text(body)
    wt = claims.get("writing_task") or {}
    wc = word_count(body)
    stats["words"] = wc
    stats["word_limit"] = wt.get("word_limit")
    if isinstance(wt.get("word_limit"), (int, float)) and wt["word_limit"] > 0:
        lo, hi = 0.8 * wt["word_limit"], 1.15 * wt["word_limit"]
        if not (lo <= wc <= hi):
            err("word_count", f"draft body has {wc} words vs word_limit {wt['word_limit']}: outside {int(lo)}-{int(hi)}")
    else:
        warn("word_limit_missing", "writing_task.word_limit not set; length cannot be checked")

    # sentence units for mapping
    body_sentences = []
    for para in re.split(r"\n\s*\n", body):
        para = para.strip()
        if not para:
            continue
        if para.startswith(("|", "-", "*", ">")) and "\n" in para:
            for line in para.splitlines():
                for s in split_sentences(line):
                    body_sentences.append(s)
            continue
        for s in split_sentences(para):
            if s:
                body_sentences.append(s)
    # remove heading-only fragments already excluded
    norm_sents = [(s, norm_text(s)) for s in body_sentences]
    exemptions = {norm_text(x) for x in (claims.get("substantive_exemptions") or []) if str(x).strip()}

    blocks_by_src = {}
    for b in blocks:
        blocks_by_src.setdefault(b["source_id"], []).append(b)
    src_text = {sid: norm_text(" ".join(b["text"] for b in bs)) for sid, bs in blocks_by_src.items()}
    num_to_src = {v: k for k, v in rmap.items()}
    all_src_text = norm_text(" ".join(b["text"] for b in blocks))

    clist = claims.get("claims") or []
    mapped_norm = set()
    mapped_count = 0
    claims_in_draft = 0
    used_markers = set()
    stats["strengths"] = {}
    for c in clist:
        cid = str(c.get("id"))
        ds = norm_text(c.get("draft_sentence") or "")
        status = str(c.get("status") or "").lower()
        if status == "unsupported":
            if ds and ds in norm_body:
                err("unsupported_in_draft", f"claim {cid}: unsupported claim sentence appears in the draft; remove it or "
                                            f"add supporting evidence and re-grade")
            continue
        if c.get("in_draft", True) is False:
            continue
        if not ds:
            continue
        if ds not in norm_body:
            best, score = None, 0.0
            for _, ns in norm_sents:
                a = set(re.findall(r"[a-z0-9]+|[\u4e00-\u9fff]", ds))
                b = set(re.findall(r"[a-z0-9]+|[\u4e00-\u9fff]", ns))
                if not a or not b:
                    continue
                sc = len(a & b) / len(a | b)
                if sc > score:
                    best, score = ns, sc
            err("claim_sentence_missing", f"claim {cid}: draft_sentence not found verbatim in draft.md. "
                f"Closest draft sentence (similarity {score:.2f}): {truncate(best or '', 160)!r}. "
                f"Keep claims.json draft_sentence identical to the draft text.")
            continue
        claims_in_draft += 1
        mapped_norm.add(ds)
        # sentence text from draft (for markers/language)
        sentence = next((s for s, ns in norm_sents if ns == ds), c.get("draft_sentence"))
        mapped_count += 1
        ev = c.get("evidence") or []
        ev_sids = sorted({e.get("source_id") for e in ev if e.get("source_id")})
        markers = parse_markers(sentence)
        marker_sids = sorted({num_to_src.get(n) for n in markers if num_to_src.get(n)})
        for n in markers:
            if n not in num_to_src:
                err("marker_unknown", f"claim {cid}: citation [{n}] is not in the reference list (1..{len(refs)})")
            else:
                used_markers.add(n)
        if ev and not markers:
            err("missing_citation", f"claim {cid}: sentence with evidence must carry [n] citation markers "
                f"(sources {ev_sids} -> numbers {[rmap.get(s) for s in ev_sids]}): {truncate(sentence, 140)!r}")
        elif ev and marker_sids != ev_sids:
            err("citation_mismatch", f"claim {cid}: markers cite sources {marker_sids} but evidence table lists {ev_sids}. "
                f"Add the missing [n] marker(s) or fix the evidence table.")
        # numbers grounded in cited sources
        text_all = " ".join(src_text.get(s, "") for s in ev_sids) or all_src_text
        for nt in num_tokens(sentence):
            num = re.sub(r"[^\d.%]", "", nt)
            if num and num not in text_all:
                err("number_ungrounded", f"claim {cid}: number {nt!r} in the draft sentence does not occur in its cited "
                    f"sources ({ev_sids}); cite the source reporting it or remove it")
        # language audit on the actual draft sentence
        c2 = dict(c)
        c2["draft_sentence"] = sentence
        c2["text"] = ""
        for f in audit_claim(c2):
            if f["severity"] == "error":
                err(f["rule"], f"claim {cid}: {f['matched']} in draft sentence -> {f['suggestion']}")
            else:
                warn(f["rule"], f"claim {cid}: {f['matched']} -> {f['suggestion']}")
        stats["strengths"][str(c.get("strength"))] = stats["strengths"].get(str(c.get("strength")), 0) + 1

    # all markers in draft + every reference used
    all_markers = parse_markers(body)
    for n in all_markers:
        if not (1 <= n <= len(refs)):
            err("marker_out_of_range", f"draft uses [{n}] but the reference list has {len(refs)} entries")
        else:
            used_markers.add(n)
    total_refs = {r["ref_number"] for r in refs}
    unused = sorted(total_refs - used_markers)
    if unused:
        err("unused_reference", f"reference(s) {unused} are never cited in draft.md; cite them or remove from the evidence table")

    # unmapped sentences
    unmapped = []
    subst_total = subst_mapped = 0
    for s, ns in norm_sents:
        if ns in exemptions:
            continue
        if not substantive(s):
            continue
        subst_total += 1
        if any(ns == m or m in ns or ns in m for m in mapped_norm if m):
            subst_mapped += 1
            continue
        unmapped.append(s)
        if num_tokens(s):
            err("unmapped_numeric_sentence", f"draft sentence with numeric facts is not mapped to any claim: {truncate(s, 150)!r}. "
                f"Add it to claims.json (draft_sentence + verbatim evidence) or remove the numeric assertion.")
    ratio = (subst_mapped / subst_total) if subst_total else 1.0
    stats.update({"sentences": len(norm_sents), "substantive_sentences": subst_total,
                  "mapped_sentences": subst_mapped, "mapped_ratio": round(ratio, 3),
                  "unmapped_sentences": len(unmapped), "references": len(refs),
                  "markers": sorted(used_markers), "claims_in_draft": claims_in_draft})
    if subst_total and ratio < 0.5:
        err("mapped_ratio", f"only {ratio:.0%} of substantive sentences are mapped to claims ({subst_mapped}/{subst_total}); "
            f"map at least 50% (aim >=80%). Unmapped examples: {[truncate(x, 80) for x in unmapped[:4]]}")
    elif subst_total and ratio < 0.8:
        warn("mapped_ratio", f"mapped ratio {ratio:.0%} ({subst_mapped}/{subst_total}); aim for >=80% mapped claims")
    stats["unmapped_examples"] = [truncate(x, 140) for x in unmapped[:12]]

    # required sections / terms
    norm_all = norm_text(md).lower()
    for sec in wt.get("required_sections") or []:
        if norm_text(sec).lower() not in norm_all:
            err("required_section", f"required section/term not found in draft: {sec!r}")
    for term in wt.get("required_terms") or []:
        if norm_text(term).lower() not in norm_all:
            err("required_term", f"required term not found in draft: {term!r}")
    if not headings and wt.get("require_heading"):
        warn("headings", "draft has no markdown headings; use sections matching the requested genre")

    ok = not errors
    write_json(work / "draft_validation.json", {"ok": ok, "errors": errors, "warnings": warnings, "stats": stats,
                                                "unmapped_sentences": unmapped[:20]})
    print(f"RESULT: {'PASS' if ok else 'FAIL'} (words={wc}, claims_in_draft={claims_in_draft}, "
          f"mapped={subst_mapped}/{subst_total} ({ratio:.0%}), refs={len(refs)}, markers={sorted(used_markers)})")
    if warnings:
        print(f"WARNINGS ({len(warnings)}):")
        for w in warnings[:20]:
            print(f"  - [{w['code']}] {w['message']}")
    if errors:
        print(f"ERRORS ({len(errors)}):")
        for e in errors[:40]:
            print(f"  - [{e['code']}] {e['message']}")
        print("Fix claims.json/draft.md and re-run check_claims.py -> validate_draft.py. Do not edit the validator.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
