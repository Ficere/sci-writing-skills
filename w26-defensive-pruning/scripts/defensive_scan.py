#!/usr/bin/env python3
"""Step 2: flag candidate redundant-defensive expressions (never edits).

Usage:
  python3 defensive_scan.py --original /input/materials/original.txt \
      --evidence /input/materials/evidence.md [--evidence more.md] \
      --out-json /app/work/defensive_candidates.json --out-md /app/work/defensive_candidates.md

Each candidate has: sentence_id, sentence, matches[{category, span, default_action, note}],
has_limitation_marker, evidence_overlap. A flagged sentence may still be a necessary
limitation: check the record (evidence.md / evidence.json) before cutting.
"""
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import editlib as E


def render_md(report):
    lines = ["# 候选冗余防御性表达（只作线索，不自动删除）", "",
             f"- 原稿：`{report['original']}`；句数 {report['sentences']}；英文词数 {report['words_en']}；中文字符 {report['cjk_chars']}",
             f"- 候选句 {len(report['candidates'])}；类别计数：{json.dumps(report['by_category'], ensure_ascii=False)}", ""]
    for c in report["candidates"]:
        lines += [f"## {c['sentence_id']}（limitation_marker={c['has_limitation_marker']}, 证据重合={c['evidence_overlap']['ratio']}）", "", f"> {c['sentence']}", ""]
        for m in c["matches"]:
            lines.append(f"- **{m['category']}** · `{m['span']}` → 默认建议 `{m['default_action']}`：{m['note']}")
        if c["evidence_overlap"]["hits"]:
            lines.append(f"- 与证据重合的词/数：{', '.join(c['evidence_overlap']['hits'])}")
        else:
            lines.append("- 与证据无明显字面重合：先确认该疑虑是否由记录支持，再决定删/改写")
        lines += ["", "判断：保留（必要时限定）/ 删除 / 改写为有据主张 / 待核对。记录依据：…", ""]
    lines += ["## 判定规则", "",
              "1. 记录明确写作限制（设计边界、阴性结果、样本量/区间、未报告但已明示的偏倚）→ 保留，可精确化。",
              "2. 记录没有的疑虑/干扰因素/泛化否定 → 删除，或改写为记录支持的具体范围。",
              "3. 先扩大主张再否认的一对 → 只留材料支持的限定主张，删放大与回撤。",
              "4. 同一发现反复弱化 → 合并为一次准确陈述。",
              "5. 原稿已准确、读者可直接读懂 → 保持原样。", ""]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--original", required=True)
    ap.add_argument("--evidence", action="append", default=[])
    ap.add_argument("--out-json", default="")
    ap.add_argument("--out-md", default="")
    a = ap.parse_args()
    original = Path(a.original).read_text(encoding="utf-8", errors="replace")
    ev_text = ""
    for p in a.evidence:
        ev_text += "\n" + Path(p).read_text(encoding="utf-8", errors="replace")
    sents, cands = E.scan_defensive(original)
    for c in cands:
        c["evidence_overlap"] = E.evidence_overlap(c["sentence"], ev_text)
    by_cat = {}
    for c in cands:
        for m in c["matches"]:
            by_cat[m["category"]] = by_cat.get(m["category"], 0) + 1
    report = {"schema_version": "defensive-scan@1.0", "original": str(Path(a.original).resolve()),
              "evidence_files": [str(Path(p).resolve()) for p in a.evidence],
              "sentences": len(sents), "words_en": E.word_count_en(original),
              "cjk_chars": len([ch for ch in original if "\u4e00" <= ch <= "\u9fff"]),
              "candidates": cands, "by_category": by_cat}
    if a.out_json:
        Path(a.out_json).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out_json).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if a.out_md:
        Path(a.out_md).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out_md).write_text(render_md(report), encoding="utf-8")
    print(json.dumps({"sentences": len(sents), "candidates": len(cands), "by_category": by_cat,
                      "word_target_hint": "see case_plan.json"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
