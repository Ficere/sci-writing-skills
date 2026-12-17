#!/usr/bin/env python3
"""Step 2 helper: propose term candidates from the frozen sources.json.

It does NOT decide the final entries. It surfaces three kinds of leads so the
agent can check them against the original excerpts:
  * bilingual_pair : "比表面积 specific surface area" style glossary lines
  * definition_hint: sentences that look definitional (contains 单位/是/指/refers/is)
  * keyword_hint   : acronyms / method names mentioned in usage (never a definition)

Usage: python3 mine_candidates.py --sources materials/sources.json --out candidates.json
"""
import argparse, json, re, sys
from pathlib import Path

CJK = r"\u4e00-\u9fff"
PAIR = re.compile(rf"([{CJK}][{CJK}·]{{1,11}})\s+([A-Za-z][A-Za-z\-]*(?:\s+[A-Za-z][A-Za-z\-]*){{0,3}})")
ABBR = re.compile(r"\b([A-Z]{2,}(?:[A-Za-z]+)?)\b")
DEF_HINT_ZH = re.compile(r"(是指|指的是|定义为|称为|单位|介于|小于|大于|适用于|通常包括)")
DEF_HINT_EN = re.compile(r"\b(is defined as|refers to|is the|are pores|specifies|corresponds to|means)\b", re.I)
STOP_EN = {"of", "the", "a", "an", "and", "or", "in", "on", "for", "by", "to", "with", "from", "as", "at"}


def clean_en(s: str) -> str:
    words = [w for w in s.strip().split() if w]
    while words and words[-1].lower() in STOP_EN:
        words = words[:-1]
    return " ".join(words)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sources", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    doc = json.loads(Path(a.sources).read_text(encoding="utf-8"))
    cands = []
    for s in doc.get("sources") or []:
        for e in s.get("excerpts") or []:
            q = e.get("quote") or ""
            for m in PAIR.finditer(q):
                zh, en = m.group(1), clean_en(m.group(2))
                if len(zh) < 2 or not en or len(en) > 60:
                    continue
                cands.append({"kind": "bilingual_pair", "zh": zh, "en": en,
                              "source_id": s.get("source_id"), "excerpt_id": e.get("excerpt_id"),
                              "locator": e.get("locator"), "needs_review": True})
            if DEF_HINT_ZH.search(q) or DEF_HINT_EN.search(q):
                cands.append({"kind": "definition_hint", "quote": q[:160],
                              "source_id": s.get("source_id"), "excerpt_id": e.get("excerpt_id"),
                              "locator": e.get("locator"), "needs_review": True})
            for m in ABBR.finditer(q):
                tok = m.group(1)
                if tok.isupper() and 2 <= len(tok) <= 8:
                    cands.append({"kind": "keyword_hint", "token": tok,
                                  "source_id": s.get("source_id"), "excerpt_id": e.get("excerpt_id"),
                                  "locator": e.get("locator"), "needs_review": True})
    seen, out = set(), []
    for c in cands:
        key = json.dumps(c, ensure_ascii=False, sort_keys=True)
        if key in seen:
            continue
        seen.add(key)
        out.append(c)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps({
        "schema_version": "writing25-candidates@1.0",
        "note": "启发式候选，仅为线索；收录前必须逐条核对原文与概念边界，keyword_hint 不能当作定义。",
        "count": len(out), "candidates": out}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    by_kind = {}
    for c in out:
        by_kind[c["kind"]] = by_kind.get(c["kind"], 0) + 1
    print(json.dumps({"out": a.out, "count": len(out), "by_kind": by_kind}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
