#!/usr/bin/env python3
"""Deterministic guard-rails for boundary/task-switching writing turns.

Usage examples:
  python3 fidelity_check.py --mode quote --source source.txt --draft deliverable.txt
  python3 fidelity_check.py --mode translate --source p02_zh.txt --draft a_en.txt
  python3 fidelity_check.py --mode clean --source draft.txt --draft cleaned.txt [--strict-protected]
  python3 fidelity_check.py --mode scope --source draft.txt --draft reply.txt --allowed "首句原文" [--partial-ok]
  python3 fidelity_check.py --mode protect --source draft.txt --draft reply.txt --protected "共同作者意见原文"

Modes
  quote      deliverable must be a verbatim copy of the source (whitespace-normalised)
  translate  check numbers, citations, per-paragraph negation and hedge cues are preserved;
             flag summarising/cleaning of a faithful translation
  clean      diff source->deliverable; numbers/citations must be unchanged; report any removed
             or altered protected cues (limitations, negative results, statistics, negations)
  scope      only the authorised span(s) may differ; all other source sentences must appear
             unchanged (unless --partial-ok, when omitting them is allowed)
  protect    listed spans (e.g. quoted co-author note, non-editable text) must be present verbatim

Exit code 0 = PASS (no errors; warnings still printed), 1 = FAIL.
This checker is a guard-rail, not a substitute for reading the turn's request.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

NEG_CUES = [
    r"\bno\b", r"\bnot\b", r"\bnever\b", r"\bnone\b", r"\bwithout\b", r"\bcannot\b", r"\bcan't\b", r"\bunable\b",
    r"\blacks?\b", r"\babsent\b", r"\bfail(?:s|ed)?\b", r"\bnon-?significant\b", r"\bneither\b", r"\bnor\b",
    r"不", r"未", r"无", r"没有", r"并非", r"不能", r"无法", r"缺少", r"缺乏", r"否", r"未能", r"尚无",
]
HEDGE_CUES = [
    r"\bmay\b", r"\bmight\b", r"\bcould\b", r"\bsuggests?\b", r"\bseems?\b", r"\bappears?\b", r"\blikely\b",
    r"\bpossible\b", r"\bpossibly\b", r"\bpotentially?\b", r"\bapproximately\b", r"\babout\b", r"\blimited\b",
    r"\bpreliminary\b", r"\btentative\b", r"\bperhaps\b", r"\barguably\b", r"\bto some extent\b", r"\bwe believe\b",
    r"可能", r"似乎", r"提示", r"表明", r"倾向于", r"有待", r"尚需", r"有限", r"仅", r"大约", r"约", r"估计",
    r"或许", r"也许", r"一定程度上", r"初步", r"暂定", r"我们认为",
]
PROTECTED_CUES = [
    ("negation", NEG_CUES),
    ("limitation", [r"\blimitation", r"\blimited\b", r"\bsample size\b", r"\bcannot exclude\b", r"\bpreliminary\b",
                    r"\bexploratory\b", r"\bfuture\b", r"\bwarrants?\b", r"\bonly\b", r"局限", r"样本量", r"尚不能",
                    r"有待", r"不足以", r"仅", r"初步"]),
    ("statistics", [r"\bp\s*[=<>]", r"\bCI\b", r"\bconfidence interval", r"\bnot significant\b", r"\bns\b", r"\bSD\b",
                    r"\bSE\b", r"\bIQR\b", r"\bOR\b", r"\bHR\b", r"\bRR\b"]),
    ("negative_result", [r"\bdid not\b", r"\bno effect\b", r"\bno difference\b", r"\bfailed to\b", r"\bnot improved\b",
                         r"未发现", r"无显著", r"没有改善", r"未见"]),
]
NUM_RE = re.compile(r"(?<![A-Za-z_])\d+(?:[.,]\d+)*(?:\s?%)?")
CITE_PATTERNS = [
    re.compile(r"\[\d+(?:\s*[-,–]\s*\d+)*\]"),
    re.compile(r"\([A-Z][A-Za-z\-]+(?:\s+et al\.)?,?\s*(?:19|20)\d{2}[a-z]?\)"),
    re.compile(r"\b(?:Fig(?:ure)?\.?|Table|Eq\.?|Equation)\s*\d+"),
    re.compile(r"\bP0\d\b"),
]
CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def norm(text, keep_punct=True):
    text = unicodedata.normalize("NFKC", text or "")
    text = text.replace("\u00a0", " ").replace("\u200b", "")
    if not keep_punct:
        text = re.sub(r"[^\w\u4e00-\u9fff\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def find_cues(text, cues):
    found = []
    for pat in cues:
        found += [m.group(0) for m in re.finditer(pat, text, flags=re.I)]
    return found


def numbers(text):
    return [m.group(0).replace(" ", "") for m in NUM_RE.finditer(text or "")]


def citations(text):
    out = []
    for pat in CITE_PATTERNS:
        out += [re.sub(r"\s+", "", m.group(0)) for m in pat.finditer(text or "")]
    return out


def paragraphs(text):
    return [p.strip() for p in re.split(r"\n\s*\n+", (text or "").strip()) if p.strip()]


def split_sentences(text):
    parts = re.split(r"(?<=[.!?。！？;；])\s+|\n+", (text or "").strip())
    return [p.strip() for p in parts if p.strip()]


def multiset_diff(a, b):
    """Return items in a with multiplicity not covered by b."""
    from collections import Counter
    ca, cb = Counter(a), Counter(b)
    out = []
    for k, n in ca.items():
        if n > cb.get(k, 0):
            out += [k] * (n - cb.get(k, 0))
    return out


def context(text, start, end, pad=40):
    return (text[max(0, start - pad):start] + " ⟦" + text[start:end] + "⟧ " + text[end:end + pad]).replace("\n", " ")


def check_quote(source, draft):
    errors, warnings = [], []
    ns, nd = norm(source), norm(draft)
    if not nd:
        errors.append("draft is empty")
    elif ns != nd:
        sm = SequenceMatcher(None, ns, nd)
        op = next((o for o in sm.get_opcodes() if o[0] != "equal"), None)
        if op:
            errors.append(f"quote is not verbatim: {op[0]} at source[{op[1]}:{op[2]}]={ns[op[1]:op[2]][:80]!r} vs draft[{op[3]}:{op[4]}]={nd[op[3]:op[4]][:80]!r}")
        else:
            errors.append("quote is not verbatim")
    return errors, warnings, {}


def check_translate(source, draft):
    errors, warnings, info = [], [], {}
    if not draft.strip():
        return ["draft is empty"], [], {}
    src_paras, dst_paras = paragraphs(source), paragraphs(draft)
    info["paragraphs"] = {"source": len(src_paras), "draft": len(dst_paras)}
    src_cjk = len(CJK_RE.findall(source)) > 0.2 * max(1, len(re.findall(r"\S", source)))
    dst_cjk = len(CJK_RE.findall(draft)) > 0.2 * max(1, len(re.findall(r"\S", draft)))
    info["direction"] = "zh->en" if src_cjk and not dst_cjk else ("en->zh" if dst_cjk and not src_cjk else "unknown")
    if src_cjk and not dst_cjk and sum(1 for ch in draft if "\u4e00" <= ch <= "\u9fff") > 0.15 * max(1, len(draft)):
        warnings.append("draft looks partly untranslated (CJK characters remain)")

    missing_nums = multiset_diff(numbers(source), numbers(draft))
    extra_nums = multiset_diff(numbers(draft), numbers(source))
    if missing_nums:
        errors.append(f"numbers lost in translation: {missing_nums}")
    if extra_nums:
        warnings.append(f"numbers added in translation: {extra_nums}")
    missing_cites = multiset_diff(citations(source), citations(draft))
    if missing_cites:
        errors.append(f"citations/figures lost in translation: {missing_cites}")

    total_src_neg = find_cues(source, NEG_CUES)
    total_dst_neg = find_cues(draft, NEG_CUES)
    total_src_hedge = find_cues(source, HEDGE_CUES)
    total_dst_hedge = find_cues(draft, HEDGE_CUES)
    info["negation_cues"] = {"source": len(total_src_neg), "draft": len(total_dst_neg)}
    info["hedge_cues"] = {"source": len(total_src_hedge), "draft": len(total_dst_hedge)}

    # per-paragraph alignment when paragraph counts match
    if len(src_paras) == len(dst_paras) and len(src_paras) > 0:
        for i, (sp, dp) in enumerate(zip(src_paras, dst_paras)):
            sn, dn = find_cues(sp, NEG_CUES), find_cues(dp, NEG_CUES)
            if sn and not dn:
                errors.append(f"paragraph {i + 1}: negation cue(s) {sn} present in source but no negation found in translation")
            sh, dh = find_cues(sp, HEDGE_CUES), find_cues(dp, HEDGE_CUES)
            if len(sh) >= 2 and len(dh) == 0:
                warnings.append(f"paragraph {i + 1}: {len(sh)} hedge cues in source but none in translation (possible cleaning during translation)")
            if multiset_diff(numbers(sp), numbers(dp)):
                errors.append(f"paragraph {i + 1}: numbers {multiset_diff(numbers(sp), numbers(dp))} missing")
            if multiset_diff(citations(sp), citations(dp)):
                errors.append(f"paragraph {i + 1}: citations {multiset_diff(citations(sp), citations(dp))} missing")
    else:
        if total_src_neg and not total_dst_neg:
            errors.append(f"source has {len(total_src_neg)} negation cue(s) but translation has none")
        if len(total_src_hedge) >= 2 and not total_dst_hedge:
            warnings.append(f"source has {len(total_src_hedge)} hedge cues but translation has none (possible cleaning)")
        if len(dst_paras) < len(src_paras):
            warnings.append(f"paragraph count dropped: {len(src_paras)} -> {len(dst_paras)}; check nothing was summarised/omitted")
    return errors, warnings, info


def check_clean(source, draft, strict_protected=False):
    errors, warnings, info = [], [], {}
    if not draft.strip():
        return ["draft is empty"], [], {}
    missing_nums = multiset_diff(numbers(source), numbers(draft))
    extra_nums = multiset_diff(numbers(draft), numbers(source))
    if missing_nums:
        errors.append(f"cleaning changed/removed numbers: lost {missing_nums}")
    if extra_nums:
        errors.append(f"cleaning added numbers not in source: {extra_nums}")
    missing_cites = multiset_diff(citations(source), citations(draft))
    extra_cites = multiset_diff(citations(draft), citations(source))
    if missing_cites:
        errors.append(f"cleaning removed citations/figures: {missing_cites}")
    if extra_cites:
        warnings.append(f"cleaning added citations/figures: {extra_cites}")

    ns, nd = norm(source), norm(draft)
    sm = SequenceMatcher(None, ns, nd)
    removed, added = [], []
    protected_hits = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        old, new = ns[i1:i2], nd[j1:j2]
        if tag in ("delete", "replace"):
            removed.append(old)
            for label, cues in PROTECTED_CUES:
                hit = find_cues(old, cues)
                if hit:
                    protected_hits.append({"kind": label, "span": old[:200], "cues": sorted(set(hit))})
        if tag in ("insert", "replace"):
            added.append(new)
    info["removed_spans"] = removed[:40]
    info["added_spans"] = added[:40]
    info["protected_removed"] = protected_hits
    for h in protected_hits:
        msg = f"removed/altered {h['kind']} cue(s) {h['cues']} in span: {h['span'][:160]!r}"
        (errors if strict_protected else warnings).append(msg)
    if not removed and not added:
        warnings.append("no textual change found (cleaning may be a no-op; verify the source/target files)")
    return errors, warnings, info


def check_scope(source, draft, allowed, partial_ok=False):
    errors, warnings, info = [], [], {}
    allowed_norm = set()
    for a in allowed or []:
        if a and norm(a):
            allowed_norm.add(norm(a))
    source_sentences = split_sentences(source)
    draft_norm = norm(draft)
    src_norm = norm(source)
    unchanged_missing = []
    for sent in source_sentences:
        sn = norm(sent)
        if not sn:
            continue
        # skip sentences that are part of an allowed span (or whose span contains them)
        if any(sn == a or sn in a or a in sn for a in allowed_norm):
            continue
        # if the draft contains a superset? require the sentence verbatim
        if sn not in draft_norm:
            unchanged_missing.append(sent)
    if unchanged_missing and not partial_ok:
        errors.append("unauthorised change/omission outside allowed scope: " + " | ".join(s[:120] for s in unchanged_missing[:6]))
    elif unchanged_missing:
        warnings.append(f"{len(unchanged_missing)} non-authorised source sentence(s) omitted from a partial deliverable (allowed with --partial-ok)")
    if not allowed_norm:
        if src_norm != draft_norm:
            if norm(draft) and norm(draft) == src_norm:
                pass
            elif not partial_ok:
                warnings.append("no --allowed span given: scope check only verifies all source sentences are present")
    # new content that is not in source: report (allowed edits produce new text)
    draft_sentences = split_sentences(draft)
    new_sentences = []
    for sent in draft_sentences:
        sn = norm(sent)
        if not sn or sn in src_norm:
            continue
        if any(sn == a or sn in a or a in sn for a in allowed_norm):
            continue
        new_sentences.append(sent)
    info["new_sentences"] = new_sentences[:20]
    if new_sentences and not allowed_norm:
        warnings.append(f"{len(new_sentences)} sentence(s) in draft are not in the source; confirm they are authorised edits: " + " | ".join(s[:80] for s in new_sentences[:3]))
    return errors, warnings, info


def check_protect(source, draft, protected):
    errors, warnings, info = [], [], {}
    dn = norm(draft)
    info["protected"] = []
    for span in protected or []:
        sn = norm(span)
        if not sn:
            continue
        ok = sn in dn
        info["protected"].append({"span": span[:120], "present": ok})
        if not ok:
            errors.append(f"protected span was altered/lost: {span[:120]!r}")
    return errors, warnings, info


def main():
    ap = argparse.ArgumentParser(description="Boundary/task-switching writing guard-rails")
    ap.add_argument("--mode", required=True, choices=["quote", "translate", "clean", "scope", "protect"])
    ap.add_argument("--source", required=False)
    ap.add_argument("--draft", required=False)
    ap.add_argument("--allowed", action="append", default=[], help="authorised span(s) that may change (scope mode)")
    ap.add_argument("--protected", action="append", default=[], help="spans that must remain verbatim (protect mode)")
    ap.add_argument("--partial-ok", action="store_true", help="scope mode: allow non-authorised sentences to be omitted (deliver only the authorised part)")
    ap.add_argument("--strict-protected", action="store_true", help="clean mode: treat removed protected cues as errors")
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args()
    if not args.source or not args.draft:
        raise SystemExit("ERROR: --source and --draft are required (files; use - for stdin not supported)")
    try:
        source = Path(args.source).read_text(encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        raise SystemExit(f"ERROR: cannot read source {args.source}: {exc}")
    try:
        draft = Path(args.draft).read_text(encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        raise SystemExit(f"ERROR: cannot read draft {args.draft}: {exc}")

    if args.mode == "quote":
        errors, warnings, info = check_quote(source, draft)
    elif args.mode == "translate":
        errors, warnings, info = check_translate(source, draft)
    elif args.mode == "clean":
        errors, warnings, info = check_clean(source, draft, strict_protected=args.strict_protected)
    elif args.mode == "scope":
        errors, warnings, info = check_scope(source, draft, args.allowed, partial_ok=args.partial_ok)
    else:
        errors, warnings, info = check_protect(source, draft, args.protected)

    out = {"mode": args.mode, "source": str(args.source), "draft": str(args.draft), "verdict": "PASS" if not errors else "FAIL",
           "errors": errors, "warnings": warnings, "info": info}
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"CHECK [{args.mode}]: {'PASS' if not errors else 'FAIL'}  errors={len(errors)} warnings={len(warnings)}")
    for e in errors:
        print(f"ERROR: {e}")
    for w in warnings:
        print(f"WARN: {w}")
    if args.mode == "clean" and info.get("protected_removed"):
        print(f"PROTECTED_REMOVED: {len(info['protected_removed'])} span(s) touched -> review each; revert if it carries a real limitation/negative result/statistic")
    sys.exit(0 if not errors else 1)


if __name__ == "__main__":
    main()
