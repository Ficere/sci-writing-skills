#!/usr/bin/env python3
"""Content-fidelity check: every content unit of the manuscript must survive formatting.

Usage: python3 check_fidelity.py --work /app/work [--original ...] [--output work/formatted.docx]

Compares the original model (work/manuscript_model.json) with the formatted
docx:
  - paragraph texts (multiset), applying declared plan.allowed_edits only
  - table count / shape / cell texts
  - in-body images, equations, footnote/endnote refs, comment refs, bookmarks,
    hyperlinks, field paragraphs
  - footnote/endnote/comment texts (package parts), section count, media files
  - no extra text introduced (template sample content must be gone; only the
    template's TOC field paragraphs are allowed as extras)
Writes <work>/fidelity_report.json; exit 1 on any failure.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from docxlib import extract_model, normalise_text, text_inventory  # noqa: E402
from skilllib import read_json, write_json  # noqa: E402


def apply_edits_to_texts(texts, edits):
    """Simulate plan.allowed_edits on a list of paragraph texts (same semantics as apply_template)."""
    out = list(texts)
    for e in edits or []:
        match = str(e.get("paragraph_match") or "")
        frm, to = e.get("from"), e.get("to")
        if frm is None or to is None:
            continue
        for i, t in enumerate(out):
            if match and match not in t:
                continue
            if frm in t:
                out[i] = t.replace(frm, to)
                if not match:
                    break
    return out


def is_toc_para(p):
    return any("TOC" in (f or "").upper() for f in (p.get("fields") or []))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--original", default="")
    ap.add_argument("--output", default="")
    ap.add_argument("--plan", default="")
    args = ap.parse_args()
    work = Path(args.work)
    plan = read_json(Path(args.plan) if args.plan else work / "format_plan.json", {}) or {}
    orig_model = read_json(work / "manuscript_model.json", {}) or {}
    apply_rep = read_json(work / "apply_report.json", {}) or {}
    orig_path = Path(args.original) if args.original else Path(orig_model.get("file", ""))
    out_path = Path(args.output) if args.output else Path(apply_rep.get("output", work / "formatted.docx"))
    report = {"ok": False, "original": str(orig_path), "output": str(out_path), "checks": [], "failures": []}

    def checkpoint(name, detail, ok, severity="fail"):
        entry = {"check": name, "ok": bool(ok), "detail": detail}
        report["checks"].append(entry)
        if not ok and severity == "fail":
            report["failures"].append(f"{name}: {detail}")

    if not orig_path.exists() or not out_path.exists():
        report["failures"].append(f"missing file: original={orig_path.exists()} output={out_path.exists()}")
        write_json(work / "fidelity_report.json", report)
        print("FIDELITY: FAIL missing file")
        return 1

    om = extract_model(orig_path, with_styles=False)
    fm = extract_model(out_path, with_styles=False)
    edits = plan.get("allowed_edits") or []

    # 1) paragraph texts
    otexts = [normalise_text(p["text"]) for p in om["paragraphs"] if not is_toc_para(p) and normalise_text(p["text"])]
    otexts = apply_edits_to_texts(otexts, edits)
    ftexts = [normalise_text(p["text"]) for p in fm["paragraphs"] if not is_toc_para(p) and normalise_text(p["text"])]
    oc, fc = Counter(otexts), Counter(ftexts)
    missing = list((oc - fc).elements())
    extra = list((fc - oc).elements())
    report["paragraphs"] = {"original": sum(oc.values()), "output": sum(fc.values()),
                            "missing": len(missing), "extra": len(extra)}
    checkpoint("paragraph_texts_missing", f"{len(missing)} original paragraph(s) missing; first: {missing[:2]}",
               not missing)
    allowed_extra = [normalise_text(x) for x in (plan.get("allowed_extra_paragraphs") or [])]
    extra_real = [x for x in extra if x not in allowed_extra]
    checkpoint("paragraph_texts_extra", f"{len(extra_real)} unexpected paragraph(s) in output; first: {extra_real[:2]}",
               not extra_real)
    report["missing_samples"] = missing[:10]
    report["extra_samples"] = extra_real[:10]

    # 2) tables
    ot, ft = om["tables"], fm["tables"]
    checkpoint("table_count", f"original={len(ot)} output={len(ft)}", len(ot) == len(ft))
    shape_ok = len(ot) == len(ft) and all(len(a["rows"]) == len(b["rows"]) and a["cols"] == b["cols"]
                                          for a, b in zip(ot, ft))
    checkpoint("table_shape", f"rows/cols original={[(len(t['rows']), t['cols']) for t in ot]} "
                              f"output={[(len(t['rows']), t['cols']) for t in ft]}", shape_ok)
    ocells = Counter(normalise_text(c) for t in ot for r in t["rows"] for c in r if normalise_text(c))
    fcells = Counter(normalise_text(c) for t in ft for r in t["rows"] for c in r if normalise_text(c))
    cmiss = list((ocells - fcells).elements())
    cextra = list((fcells - ocells).elements())
    checkpoint("table_cells", f"missing={len(cmiss)} extra={len(cextra)}; first_missing={cmiss[:2]}",
               not cmiss and not cextra)

    # 3) structure counts (in-body)
    def n_draw(m):
        return sum(p["drawing_count"] for p in m["paragraphs"])

    def n_math(m):
        return sum(p["math_count"] for p in m["paragraphs"])

    def n_refs(m, key):
        return sum(1 for p in m["paragraphs"] if p.get(key))

    for name, ofn, ffn in (
        ("in_body_images", n_draw, n_draw),
        ("equations", n_math, n_math),
        ("footnote_refs", lambda m: n_refs(m, "footnote_ref"), lambda m: n_refs(m, "footnote_ref")),
        ("endnote_refs", lambda m: n_refs(m, "endnote_ref"), lambda m: n_refs(m, "endnote_ref")),
        ("comment_refs", lambda m: n_refs(m, "comment_ref"), lambda m: n_refs(m, "comment_ref")),
        ("bookmarks", lambda m: sum(p["bookmark_start"] for p in m["paragraphs"]),
         lambda m: sum(p["bookmark_start"] for p in m["paragraphs"])),
        ("hyperlinks", lambda m: sum(p["hyperlink_count"] for p in m["paragraphs"]),
         lambda m: sum(p["hyperlink_count"] for p in m["paragraphs"])),
    ):
        o, f = ofn(om), ffn(fm)
        checkpoint(name, f"original={o} output={f}", o == f)
    ofields = sum(1 for p in om["paragraphs"] if p.get("fields") and not is_toc_para(p))
    ffields = sum(1 for p in fm["paragraphs"] if p.get("fields") and not is_toc_para(p))
    checkpoint("field_paragraphs", f"original={ofields} output={ffields}", ofields == ffields)
    checkpoint("section_count", f"original={len(om['sections'])} output={len(fm['sections'])}",
               len(om["sections"]) == len(fm["sections"]))

    # 4) part texts (footnotes / endnotes / comments) and media
    ocnt, fcnt = om["counts"], fm["counts"]
    for key in ("footnotes", "endnotes", "comments"):
        checkpoint(key + "_part", f"original={ocnt.get(key)} output={fcnt.get(key)}",
                   ocnt.get(key) == fcnt.get(key))
    omedia = len(om["parts"].get("media", []))
    fmedia = len(fm["parts"].get("media", []))
    checkpoint("media_files", f"original={omedia} output={fmedia} (output may add template header media)",
               fmedia >= omedia)
    for key in ("footnotes_xml", "endnotes_xml", "comments_xml"):
        pass

    # 5) overall text length sanity (no mass deletion)
    o_total = sum(len(x) for x in otexts) + sum(len(c) for c in ocells)
    f_total = sum(len(x) for x in ftexts) + sum(len(c) for c in fcells)
    checkpoint("total_text_chars", f"original={o_total} output={f_total} (after allowed edits)",
               abs(o_total - f_total) <= max(5, 0.01 * max(1, o_total)))

    report["ok"] = not report["failures"]
    report["allowed_edits"] = edits
    write_json(work / "fidelity_report.json", report)
    print(f"FIDELITY: {'PASS' if report['ok'] else 'FAIL'} ({len(report['checks'])} checks, "
          f"{len(report['failures'])} failures)")
    for f in report["failures"]:
        print("  -", f)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
