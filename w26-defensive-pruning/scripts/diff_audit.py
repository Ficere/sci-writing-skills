#!/usr/bin/env python3
"""Step 4: audit an edited full text against the original and the record.

Hard errors: empty revision; deleted numbers; deleted citations; added numbers that
appear in neither the original nor the record (fabrication risk).
Warnings: deleted limitation markers; deleted negation tokens; large edit ratio.
A flagged deletion may be intentional — record it with --ack (JSON with
{"deleted_numbers": [...], "deleted_limitations": [...], "reason": "..."}) if the
material truly makes the sentence redundant; never silently drop a number or a
reported design boundary.

Usage:
  python3 diff_audit.py --original O --revised R --evidence E [--ack ack.json]
       --out-json audit.json --out-md audit.md
Exit 0 = no errors.
"""
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import editlib as E


def render_md(r):
    lines = ["# 改稿核对报告", "",
             f"- 原稿词数（英文/中文）：{r['original']['words_en']} / {r['original']['cjk_chars']}",
             f"- 修订稿词数（英文/中文）：{r['revised']['words_en']} / {r['revised']['cjk_chars']}",
             f"- 改动句子操作数：{len(r['sentence_ops'])}；判定：**{'PASS' if r['ok'] else 'FAIL'}**", "",
             f"## 错误（{len(r['errors'])}）", ""]
    lines += [f"- {x}" for x in r["errors"]] or ["- 无"]
    lines += ["", f"## 警告（{len(r['warnings'])}）", ""]
    lines += [f"- {x}" for x in r["warnings"]] or ["- 无"]
    lines += ["", "## 句子级改动", ""]
    for op in r["sentence_ops"]:
        lines += [f"### {op['op']}", ""]
        for s in op["original"]:
            lines.append(f"- 原：{s}")
        for s in op["revised"]:
            lines.append(f"- 改：{s}")
        lines.append("")
    lines += ["## 必须保留的要素（自动对照）", "",
              f"- 数字：原 {len(r['numbers']['original'])} → 修订 {len(r['numbers']['revised'])}；"
              f"删除 {r['numbers']['deleted']}；新增 {r['numbers']['added']}",
              f"- 引用：原 {len(r['citations']['original'])} → 修订 {len(r['citations']['revised'])}；删除 {r['citations']['deleted']}",
              f"- 限制/边界标记句：原 {len(r['limitation_sentences']['original'])} → 修订 {len(r['limitation_sentences']['revised'])}；"
              f"删除 {r['limitation_sentences']['deleted']}", ""]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--original", required=True)
    ap.add_argument("--revised", required=True)
    ap.add_argument("--evidence", action="append", default=[])
    ap.add_argument("--ack", default="")
    ap.add_argument("--out-json", default="")
    ap.add_argument("--out-md", default="")
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args()
    original = Path(a.original).read_text(encoding="utf-8", errors="replace")
    revised = Path(a.revised).read_text(encoding="utf-8", errors="replace")
    ev_text = "\n".join(Path(p).read_text(encoding="utf-8", errors="replace") for p in a.evidence)
    ack = json.loads(Path(a.ack).read_text(encoding="utf-8")) if a.ack and Path(a.ack).exists() else {}
    ack_nums = set(ack.get("deleted_numbers") or [])
    ack_lims = set(ack.get("deleted_limitations") or [])
    errors, warnings = [], []

    if not revised.strip():
        errors.append("revised text is empty")
    on, rn = E.extract_numbers(original), E.extract_numbers(revised)
    deleted_nums = [x for x in on if x not in rn]
    added_nums = [x for x in rn if x not in on]
    added_unbacked = [x for x in added_nums if x.lower() not in (original + "\n" + ev_text).lower() and x not in ack_nums]
    for x in deleted_nums:
        if x in ack_nums:
            continue
        errors.append(f"number deleted from original: {x!r}")
    for x in added_unbacked:
        errors.append(f"number added but not found in original or record: {x!r}")
    oc, rc = E.extract_citations(original), E.extract_citations(revised)
    deleted_cites = [x for x in oc if x not in rc]
    for x in deleted_cites:
        errors.append(f"citation deleted: {x!r}")

    os_, rs_ = E.split_sentences(original), E.split_sentences(revised)
    ol = [s for s in os_ if E.has_limitation_marker(s)]
    rl = [s for s in rs_ if E.has_limitation_marker(s)]
    # approximate: report original limitation sentences whose numerals/negation vanish entirely
    deleted_lim = []
    for s in ol:
        key = [t for t in E.extract_numbers(s)]
        if not any(t in revised for t in key):
            deleted_lim.append(s)
    for s in deleted_lim:
        tag = s[:60]
        if tag in ack_lims:
            continue
        warnings.append(f"limitation/design marker sentence may have been dropped: {tag!r}")
    oneg, rneg = E.negation_tokens(original), E.negation_tokens(revised)
    if len(rneg) < len(oneg):
        warnings.append(f"negation tokens decreased: {len(oneg)} -> {len(rneg)} (check negative results were not softened)")
    if a.strict:
        errors += warnings
        warnings = []
    wc_o, wc_r = E.word_count_en(original), E.word_count_cjk(original)
    wc_r_en, wc_r_cjk = E.word_count_en(revised), E.word_count_cjk(revised)
    ratio = None
    if wc_o:
        ratio = round(abs(wc_r_en - wc_o) / wc_o, 3)
    ops = E.sentence_diff(original, revised)
    result = {"schema_version": "diff-audit@1.0", "ok": not errors, "errors": errors, "warnings": warnings,
              "original": {"words_en": wc_o, "cjk_chars": wc_r},
              "revised": {"words_en": wc_r_en, "cjk_chars": wc_r_cjk},
              "edit_ratio_words": ratio, "sentence_ops": ops,
              "numbers": {"original": on, "revised": rn, "deleted": deleted_nums, "added": added_nums,
                          "added_unbacked": added_unbacked},
              "citations": {"original": oc, "revised": rc, "deleted": deleted_cites},
              "limitation_sentences": {"original": ol, "revised": rl, "deleted": deleted_lim},
              "negation_tokens": {"original_count": len(oneg), "revised_count": len(rneg)}}
    if a.out_json:
        Path(a.out_json).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out_json).write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if a.out_md:
        Path(a.out_md).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out_md).write_text(render_md(result), encoding="utf-8")
    print(json.dumps({"ok": result["ok"], "errors": errors, "warnings": warnings,
                      "sentence_ops": len(ops)}, ensure_ascii=False))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
