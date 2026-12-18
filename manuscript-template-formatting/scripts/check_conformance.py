#!/usr/bin/env python3
"""Measure the formatted manuscript against the template's spec items.

Usage: python3 check_conformance.py --work /app/work [--output work/formatted.docx]

Checks (with measured values and evidence):
  page size/margins/columns; every template style attribute item; heading/role
  styles exist and are used; caption position & style; table style & three-line
  borders; header/footer text; footer page field; TOC field + updateFields;
  no direct typography left on styled paragraphs.
Writes <work>/conformance_report.json and <work>/format_spec_checklist.md.
Exit 1 if any item fails.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from docx import Document  # type: ignore
from docxlib import extract_model, normalise_text  # noqa: E402
from skilllib import read_json, write_json  # noqa: E402

ENUM_OK = {"pass", "fail", "not_applicable", "manual", "not_verifiable"}


def close(a, b, tol=0.05):
    try:
        return abs(float(a) - float(b)) <= tol
    except Exception:
        return a == b


def body_sequence(docx_path, model):
    doc = Document(str(docx_path))
    seq = []
    pi = -1
    ti = -1
    for child in list(doc.element.body):
        tag = child.tag.split("}")[-1]
        if tag == "p":
            pi += 1
            pm = model["paragraphs"][pi] if pi < len(model["paragraphs"]) else {}
            seq.append({"kind": "p", "id": pm.get("id"), "role": pm.get("role_guess"),
                        "caption_kind": pm.get("caption_kind"), "has_drawing": bool(pm.get("drawing_count")),
                        "fields": pm.get("fields") or [], "text": pm.get("text", "")})
        elif tag == "tbl":
            ti += 1
            tm = model["tables"][ti] if ti < len(model["tables"]) else {}
            seq.append({"kind": "tbl", "id": tm.get("id")})
    return seq


def zip_text(path, patterns):
    out = {}
    try:
        with zipfile.ZipFile(str(path)) as zf:
            for n in zf.namelist():
                if any(re.match(p, n) for p in patterns):
                    out[n] = zf.read(n).decode("utf-8", "replace")
    except Exception:
        pass
    return out


def caption_positions(seq, kind):
    """Return list of {target, position, caption_id, adjacent} for tables/figures."""
    res = []
    want_cap = kind
    if kind == "table":
        targets = [i for i, x in enumerate(seq) if x["kind"] == "tbl"]
        cap_match = lambda x: x["kind"] == "p" and x.get("role") == "caption" and x.get("caption_kind") == "table"
    else:
        targets = [i for i, x in enumerate(seq) if x["kind"] == "p" and x.get("has_drawing")]
        cap_match = lambda x: x["kind"] == "p" and x.get("role") == "caption" and x.get("caption_kind") == "figure"
    for i in targets:
        above = seq[i - 1] if i > 0 and cap_match(seq[i - 1]) else None
        below = seq[i + 1] if i + 1 < len(seq) and cap_match(seq[i + 1]) else None
        if kind == "table":
            if above:
                pos = "above"
            elif below:
                pos = "below"
            else:
                pos = "missing"
        else:
            # figure caption position relative to the figure paragraph
            if below:
                pos = "below"
            elif above:
                pos = "above"
            else:
                pos = "missing"
        res.append({"target": seq[i].get("id"), "position": pos,
                    "caption": (above or below or {}).get("id") if (above or below) else None,
                    "adjacent": bool(above or below)})
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--output", default="")
    args = ap.parse_args()
    work = Path(args.work)
    spec = read_json(work / "template_spec.json", {}) or {}
    apply_rep = read_json(work / "apply_report.json", {}) or {}
    out_path = Path(args.output) if args.output else Path(apply_rep.get("output", work / "formatted.docx"))
    report = {"ok": False, "output": str(out_path), "results": [], "counts": {}, "environment": [], "warnings": []}
    if not out_path.exists():
        report["warnings"].append(f"output not found: {out_path}")
        write_json(work / "conformance_report.json", report)
        print("CONFORMANCE: FAIL output not found")
        return 1
    model = extract_model(out_path)
    role_styles = spec.get("role_styles", {}) or {}
    results = []

    def add(iid, aspect, expected, actual, status, locator="", notes=""):
        results.append({"id": iid, "aspect": aspect, "expected": expected, "actual": actual,
                        "status": status, "locator": locator, "notes": notes})

    sec = model["sections"][0] if model["sections"] else {}
    header_texts = " ".join(s.get("header_text", "") for s in model["sections"])
    footer_texts = " ".join(s.get("footer_text", "") for s in model["sections"])
    footers_xml = zip_text(out_path, [r"word/footer\d*\.xml$"])
    footer_page_field = any(re.search(r"PAGE", x or "") for x in footers_xml.values())
    settings_xml = zip_text(out_path, [r"word/settings\.xml$"])
    update_fields = any("updateFields" in x for x in settings_xml.values())
    seq = body_sequence(out_path, model)

    # precompute caption positions per kind
    cap_pos = {"table": caption_positions(seq, "table"), "figure": caption_positions(seq, "figure")}

    for item in spec.get("items", []):
        iid, aspect, expected, check, locator = item.get("id"), item.get("aspect"), item.get("expected"), \
            item.get("check"), item.get("locator", "")
        if check == "manual":
            add(iid, aspect, expected, None, "manual", locator, "spec extracted from a non-docx template; verify manually")
            continue
        if check == "page_size":
            actual = {"width_cm": sec.get("page_width_cm"), "height_cm": sec.get("page_height_cm"),
                      "orientation": sec.get("orientation")}
            ok = close(actual["width_cm"], expected.get("width_cm")) and \
                close(actual["height_cm"], expected.get("height_cm")) and \
                (expected.get("orientation") in (None, actual.get("orientation")))
            add(iid, aspect, expected, actual, "pass" if ok else "fail", locator)
        elif check == "page_margins":
            actual = {"top_cm": sec.get("margin_top_cm"), "bottom_cm": sec.get("margin_bottom_cm"),
                      "left_cm": sec.get("margin_left_cm"), "right_cm": sec.get("margin_right_cm")}
            ok = all(close(actual[k], expected.get(k)) for k in ("top_cm", "bottom_cm", "left_cm", "right_cm"))
            add(iid, aspect, expected, actual, "pass" if ok else "fail", locator)
        elif check == "page_columns":
            actual = {"columns": sec.get("columns", 1), "space_cm": sec.get("column_space_cm")}
            ok = actual["columns"] == expected.get("columns")
            if expected.get("space_cm") is not None and actual.get("space_cm") is not None:
                ok = ok and close(actual["space_cm"], expected["space_cm"])
            add(iid, aspect, expected, actual, "pass" if ok else "fail", locator)
        elif check == "style_attr":
            m = re.match(r"style\.(.+)\.([a-z_]+)$", iid)
            sid, attr = (m.group(1), item.get("aspect", "").split(":")[-1]) if m else (None, None)
            st = model["styles"].get(sid, {})
            actual = st.get(attr)
            ok = actual is not None and (close(actual, expected) if isinstance(expected, (int, float)) and
                                         not isinstance(expected, bool) else actual == expected)
            add(iid, aspect, expected, actual, "pass" if ok else "fail", locator,
                "style exists but attribute missing" if actual is None else "")
        elif check in ("heading_style_exists", "role_style_exists"):
            sid = expected
            used = sum(1 for p in model["paragraphs"] if p.get("style_id") == sid)
            exists = sid in model["styles"]
            if not exists:
                add(iid, aspect, expected, {"style": sid, "exists": False, "used": used}, "fail", locator)
            elif used == 0:
                add(iid, aspect, expected, {"style": sid, "exists": True, "used": 0}, "not_applicable", locator,
                    "style exists but the manuscript has no paragraph of this role")
            else:
                add(iid, aspect, expected, {"style": sid, "exists": True, "used": used}, "pass", locator)
        elif check == "caption_position":
            kind = "table" if iid.startswith("caption.table") else "figure"
            rows = cap_pos[kind]
            with_cap = [r for r in rows if r["position"] != "missing"]
            if not with_cap:
                add(iid, aspect, expected, {"targets": len(rows), "captions_found": 0}, "not_applicable", locator,
                    "no caption adjacent to any figure/table")
            else:
                ok = all(r["position"] == expected for r in with_cap)
                add(iid, aspect, expected, {"expected": expected, "targets": len(rows),
                                            "with_caption": len(with_cap),
                                            "positions": [r["position"] for r in rows]},
                    "pass" if ok else "fail", locator)
        elif check == "caption_style":
            sid = expected
            kind = "table" if iid.startswith("caption.table") else "figure"
            caps = [p for p in model["paragraphs"] if p.get("role_guess") == "caption" and p.get("caption_kind") == kind]
            if not caps:
                add(iid, aspect, expected, {"captions": 0}, "not_applicable", locator)
            else:
                matched = sum(1 for p in caps if p.get("style_id") == sid)
                add(iid, aspect, expected, {"style": sid, "captions": len(caps), "matched": matched},
                    "pass" if matched == len(caps) else "fail", locator)
        elif check == "table_style":
            tables = model["tables"]
            if not tables:
                add(iid, aspect, expected, {"tables": 0}, "not_applicable", locator)
            else:
                matched = sum(1 for t in tables if (t.get("style") or "") == expected)
                add(iid, aspect, expected, {"style": expected, "tables": len(tables), "matched": matched},
                    "pass" if matched == len(tables) else "fail", locator)
        elif check == "table_borders":
            tables = model["tables"]
            if not tables:
                add(iid, aspect, expected, {"tables": 0}, "not_applicable", locator)
            else:
                good = 0
                details = []
                for t in tables:
                    b = t.get("borders") or {}
                    top = b.get("top", (None, None))[0]
                    bot = b.get("bottom", (None, None))[0]
                    insideV = b.get("insideV", ("nil", None))[0]
                    ok = top not in (None, "nil", "none") and bot not in (None, "nil", "none") and \
                        insideV in ("nil", "none", None)
                    good += 1 if ok else 0
                    details.append({"id": t["id"], "top": top, "bottom": bot, "insideV": insideV})
                add(iid, aspect, expected, {"tables": len(tables), "three_line_ok": good, "details": details},
                    "pass" if good == len(tables) else "fail", locator)
        elif check == "header_text":
            ok = normalise_text(expected) in normalise_text(header_texts)
            add(iid, aspect, expected, normalise_text(header_texts), "pass" if ok else "fail", locator)
        elif check == "footer_text":
            ok = normalise_text(expected) in normalise_text(footer_texts)
            add(iid, aspect, expected, normalise_text(footer_texts), "pass" if ok else "fail", locator)
        elif check == "footer_page_field":
            add(iid, aspect, True, footer_page_field, "pass" if footer_page_field == expected else "fail", locator)
        elif check == "toc_field":
            has_toc = any(any("TOC" in (f or "").upper() for f in p.get("fields") or []) for p in model["paragraphs"])
            add(iid, aspect, True, {"toc_field": has_toc, "update_fields": update_fields},
                "pass" if has_toc == bool(expected) else "fail", locator)
        else:
            add(iid, aspect, expected, None, "not_verifiable", locator, f"unknown check {check!r}")

    # implicit checks
    direct = 0
    direct_ids = []
    for p in model["paragraphs"]:
        if any("TOC" in (f or "").upper() for f in p.get("fields") or []):
            continue
        for r in p.get("runs", []):
            keys = r.get("direct_keys") or []
            if any(k in keys for k in ("font_ascii", "font_eastasia", "size_pt", "color")):
                direct += 1
                if p["id"] not in direct_ids:
                    direct_ids.append(p["id"])
                break
    add("direct_typography", "direct formatting", {"paragraphs_with_direct_typography": 0},
        {"paragraphs_with_direct_typography": direct, "examples": direct_ids[:8]},
        "pass" if direct == 0 else "fail", "run rPr in document.xml",
        "fonts/sizes/colors must come from template styles, not direct run formatting")
    if spec.get("items") and any(i.get("check") == "toc_field" for i in spec["items"]):
        add("update_fields", "toc", {"update_fields": True}, update_fields,
            "pass" if update_fields else "fail", "settings.xml/updateFields",
            "Word must refresh the TOC on open")
    else:
        add("update_fields", "toc", {"update_fields": any(True for _ in [0]) and update_fields}, update_fields,
            "pass" if update_fields else "not_applicable", "settings.xml/updateFields",
            "no TOC in template; field update setting not required")

    # environment: required fonts
    for font, avail in (spec.get("fonts_available") or {}).items():
        report["environment"].append({"font": font, "available": avail})

    counts = {}
    for r in results:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    report["results"] = results
    report["counts"] = counts
    report["ok"] = counts.get("fail", 0) == 0 and (counts.get("pass", 0) > 0 or counts.get("manual", 0) > 0)
    report["route"] = spec.get("route")
    write_json(work / "conformance_report.json", report)

    # markdown checklist
    lines = ["# 模板规格核对清单（format spec checklist）", "",
             f"- 模板：`{spec.get('name','')}`（route={spec.get('route')}）；输出：`{out_path.name}`",
             f"- 结果：**{'PASS' if report['ok'] else 'FAIL'}** — 计数 {json.dumps(counts, ensure_ascii=False)}",
             f"- 环境：必需字体可用性 {json.dumps(spec.get('fonts_available') or {}, ensure_ascii=False)}", "",
             "| 规格项 | 期望 | 实测 | 状态 | 证据定位 | 备注 |", "|---|---|---|---|---|---|"]
    for r in results:
        exp = json.dumps(r["expected"], ensure_ascii=False) if not isinstance(r["expected"], str) else r["expected"]
        act = json.dumps(r["actual"], ensure_ascii=False) if not isinstance(r["actual"], str) else r["actual"]
        st = {"pass": "✅ pass", "fail": "❌ fail", "not_applicable": "— n/a", "manual": "✋ manual",
              "not_verifiable": "❓ unverified"}.get(r["status"], r["status"])
        lines.append(f"| `{r['id']}` | {str(exp)[:120]} | {str(act)[:160]} | {st} | {r.get('locator','')} | {r.get('notes','')} |")
    lines.append("")
    lines.append("> 状态说明：pass=实测与模板一致；fail=不一致；n/a=稿件无该角色/对象；"
                 "manual=模板非 docx，规则由文本抽取需人工核对；unverified=检查器不支持。")
    (work / "format_spec_checklist.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"CONFORMANCE: {'PASS' if report['ok'] else 'FAIL'} {json.dumps(counts, ensure_ascii=False)}")
    for r in results:
        if r["status"] == "fail":
            print(f"  FAIL {r['id']}: expected={r['expected']} actual={r['actual']}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
