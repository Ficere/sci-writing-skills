#!/usr/bin/env python3
"""Step 5: audit a drafted discussion against the materials (not a grader).

Errors: empty draft; numerals that appear in neither evidence nor outline
(fabrication risk); draft looks like JSON/self-evaluation instead of prose.
Warnings: defensive-language candidates (check whether the record supports the
caveat); unverified outline items possibly stated as fact; missing design /
negative / limitation content that the record does contain; word count far from
the requested range; keys facts not used.

Usage:
  python3 draft_audit.py --draft draft.txt --evidence-json evidence.json \
    --evidence-md evidence.md --outline outline.md --word-range 350 500 \
    --out-json audit.json --out-md audit.md [--strict]
"""
import argparse, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import draftlib as D

STOP = set("""我们 本研究 结果 显示 提示 表明 记录 可以 可能 需要 进行 以及 通过 对于 相关 显著 差异 影响 作用 分析 讨论
这一 这个 这些 其中 同时 此外 然而 但是 因此 所以 由于 如果 是否 还有 其他 因素 过程 研究 数据 结论 方法 样本
患者 对象 组间 两组 处理 对照 观察 发现 水平 时间 情况 可能 进一步 后续 建议 未来 应该 需要""".split())


def key_terms(text: str):
    """Distinctive content units: CJK bigrams (stable across wording) + alpha tokens."""
    terms = []
    for m in re.finditer(r"[\u4e00-\u9fff]{2,}", text or ""):
        w = m.group(0)
        for i in range(len(w) - 1):
            bg = w[i:i + 2]
            if bg not in STOP:
                terms.append(bg)
    for m in re.finditer(r"[A-Za-z][A-Za-z0-9\-]{2,}", text or ""):
        terms.append(m.group(0))
    out = []
    for t in terms:
        if t not in out:
            out.append(t)
    return out[:20]


def sentences_with(text):
    return D.split_sentences(text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--draft", required=True)
    ap.add_argument("--evidence-json", default="")
    ap.add_argument("--evidence-md", default="")
    ap.add_argument("--outline", default="")
    ap.add_argument("--word-range", nargs=2, type=int, default=None)
    ap.add_argument("--out-json", default="")
    ap.add_argument("--out-md", default="")
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args()
    draft = Path(a.draft).read_text(encoding="utf-8", errors="replace")
    ev_json = json.loads(Path(a.evidence_json).read_text(encoding="utf-8")) if a.evidence_json and Path(a.evidence_json).exists() else None
    ev_md = Path(a.evidence_md).read_text(encoding="utf-8", errors="replace") if a.evidence_md and Path(a.evidence_md).exists() else ""
    outline = Path(a.outline).read_text(encoding="utf-8", errors="replace") if a.outline and Path(a.outline).exists() else ""
    ledger = D.build_ledger(ev_json, ev_md, outline)
    errors, warnings = [], []
    wc = D.word_count_cjk(draft)

    if not draft.strip():
        errors.append("draft is empty")
    if re.match(r"^\s*[\[{]", draft) or "```json" in draft or re.search(r"(?m)^\s*(自评|来源表|运行记录)\s*[:：]", draft):
        errors.append("draft looks like JSON / self-evaluation / source table; the deliverable must be the discussion body only")
    if wc < 100:
        errors.append(f"draft is very short for a discussion ({wc} units)")

    # numerals must come from the record or the outline
    record_text = draft + "\n" + outline
    rec_nums = set(D.extract_numbers("\n".join([ev_md] + [v for _, v in D._flatten(ev_json)] if ev_json else [ev_md]) + "\n" + outline))
    draft_nums = D.extract_numbers(draft)
    unknown_nums = [n for n in draft_nums if n not in rec_nums]
    for n in unknown_nums:
        errors.append(f"number not found in evidence/outline: {n!r}")

    # word range
    if a.word_range:
        lo, hi = a.word_range
        if wc < lo * 0.8 or wc > hi * 1.2:
            warnings.append(f"word count {wc} is far from requested range {lo}-{hi} (units: CJK chars + alphanumeric tokens)")
        elif wc < lo or wc > hi:
            warnings.append(f"word count {wc} is slightly outside requested range {lo}-{hi}")

    # defensive-language candidates
    sents, cands = D.scan_defensive(draft)
    for c in cands:
        cats = sorted({m["category"] for m in c["matches"]})
        warnings.append(f"{c['sentence_id']} defensive-language candidate {cats}: {c['sentence'][:70]}")

    # outline items with unverified status must not appear as established defects.
    # Only terms that are NOT already in the record are distinctive to the open question.
    ev_text = "\n".join([ev_md] + ([v for _, v in D._flatten(ev_json)] if ev_json else []))
    outline_issues = []
    for it in ledger.get("outline") or []:
        if it["status"] != "unverified":
            continue
        terms = [t for t in key_terms(it["item"]) if t not in ev_text]
        for s in sentences_with(draft):
            hit = [t for t in terms if t in s]
            if len(hit) >= 2 and not any(m in s for m in D.UNVERIFIED_MARKERS + D.SUGGESTION_MARKERS):
                outline_issues.append({"item": it["item"], "draft_sentence": s, "matched_terms": hit})
                break
    for oi in outline_issues:
        warnings.append("unverified outline item may be asserted as fact: " + oi["item"][:60])

    # required content from the record: design boundaries, negative results, limitations
    def mentions_any(text, markers):
        return [m for m in markers if m in (text or "")]

    ev_text = "\n".join([ev_md] + ([v for _, v in D._flatten(ev_json)] if ev_json else []))
    design_in_record = mentions_any(ev_text, D.DESIGN_MARKERS)
    design_in_draft = mentions_any(draft, D.DESIGN_MARKERS)
    if design_in_record and not design_in_draft:
        warnings.append(f"design/limitation information in the record may be missing from the draft (record has e.g. {design_in_record[:3]})")
    neg_in_record = mentions_any(ev_text, D.NEGATIVE_MARKERS)
    neg_in_draft = mentions_any(draft, D.NEGATIVE_MARKERS)
    if neg_in_record and not neg_in_draft:
        warnings.append("negative results in the record may be missing from the draft")
    # key numbers from facts are used
    key_nums = []
    for f in ledger.get("facts") or []:
        for n in D.extract_numbers(f["text"]):
            if n not in key_nums:
                key_nums.append(n)
    missing_nums = [n for n in key_nums if n not in draft]
    if key_nums and len(missing_nums) == len(key_nums):
        warnings.append("none of the record's fact numerals appear in the draft")

    if a.strict:
        errors += warnings
        warnings = []
    result = {"schema_version": "draft-audit@1.0", "ok": not errors, "errors": errors, "warnings": warnings,
              "word_units": wc, "word_range": a.word_range, "draft_numbers": draft_nums,
              "record_numbers": sorted(rec_nums), "unknown_numbers": unknown_nums,
              "defensive_candidates": len(cands), "unverified_outline_hits": outline_issues,
              "record_has": {"design": design_in_record[:6], "negative": neg_in_record[:6]},
              "draft_has": {"design": design_in_draft[:6], "negative": neg_in_draft[:6]},
              "ledger_counts": {k: len(v) for k, v in ledger.items() if isinstance(v, list)}}
    if a.out_json:
        Path(a.out_json).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out_json).write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if a.out_md:
        lines = ["# 讨论初稿核对报告", "", f"- 字数（CJK 字 + 英文/数字词元）：**{wc}**；目标：{a.word_range}",
                 f"- 判定：**{'PASS' if result['ok'] else 'FAIL'}**", "",
                 f"## 错误（{len(errors)}）", ""]
        lines += [f"- {x}" for x in errors] or ["- 无"]
        lines += ["", f"## 警告（{len(warnings)}）", ""]
        lines += [f"- {x}" for x in warnings] or ["- 无"]
        lines += ["", "## 记录里的数字", "", ", ".join(sorted(rec_nums)) or "（无）", "",
                  "## 使用前必须人工回读", "",
                  "- 每条警告是否对应研究记录里的事实/限制；无依据的防御性表达删除或改写为有据范围。",
                  "- 提纲中标为待核实/可能的问题，不得写成研究已存在的缺陷；只能作为明确标注的开放问题或不写。",
                  "- 设计边界（非随机、样本量/功效、单中心等）、阴性结果、明确限制必须保留。",
                  "- 不得写入材料中没有的数字、机制、引文或未来工作。"]
        Path(a.out_md).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out_md).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"ok": result["ok"], "errors": errors, "warnings": warnings,
                      "word_units": wc}, ensure_ascii=False))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
