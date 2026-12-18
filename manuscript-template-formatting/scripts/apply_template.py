#!/usr/bin/env python3
"""Apply the target template's styles/page setup to the manuscript WITHOUT changing content.

Usage: python3 apply_template.py --work /app/work [--plan work/format_plan.json]
           [--template /input/template.docx] [--manuscript /input/manuscript.docx]
           [--out work/formatted.docx]

Route A (docx template, primary): the MANUSCRIPT document stays the base so
every content part survives verbatim (images, equations, footnotes, endnotes,
comments, hyperlinks, bookmarks, fields, section breaks). The template's styles
(+ docDefaults), numbering definitions (id-remapped), body-section page setup,
headers/footers and TOC field are imported into it; roles are mapped to the
template's own styles (Normal, Heading 1..n, Title, Caption, Reference…), direct
typography is stripped so the template styles govern, tables get the template's
style + three-line borders, captions are moved to the template's table/figure
caption positions, and Word is told to update fields.

Route B (no docx template: PDF/text spec): the manuscript is the base; section
margins/columns and Normal font/size from the regex-extracted spec are applied,
roles map to standard style names, direct formatting is stripped.

`work/format_plan.json` (optional; defaults = auto):
  {"case_id": "…",
   "role_overrides": {"p0007": "heading:2", "p0012": "caption:table"},
   "caption_positions": {"table": "above", "figure": "below"},
   "table_style": "Three Line", "three_line_table": true,
   "allowed_edits": [{"paragraph_match": "…", "from": "…", "to": "…", "reason": "…"}],
   "output_name": "manuscript_formatted.docx",
   "expected_preserved": ["…"]}
Writes <work>/formatted.docx and <work>/apply_report.json.
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from docx import Document  # type: ignore
from docx.oxml import OxmlElement, parse_xml  # type: ignore
from docx.oxml.ns import nsdecls, qn  # type: ignore
from docx.oxml.xmlchemy import BaseOxmlElement  # type: ignore

from docxlib import extract_model, para_text, parse_sectPr  # noqa: E402
from skilllib import read_json, read_text, sha256_file, write_json  # noqa: E402

PPR_STRIP = {"spacing", "ind", "jc", "outlineLvl", "keepNext", "keepLines", "widowControl",
             "contextualSpacing", "tabs", "pageBreakBefore", "rPr", "snapToGrid"}
RUN_STRIP_ALL = {"rFonts", "sz", "szCs", "color", "highlight", "spacing", "w", "kern",
                 "position", "shd", "lang", "eastAsianLayout"}
RUN_STRIP_STYLE_ROLE = {"b", "bCs", "i", "iCs", "rStyle", "caps", "smallCaps", "strike", "dstrike"}


def norm_role(value):
    v = str(value or "").strip().lower()
    m = re.search(r"heading[\s:_-]*(\d)|标题[\s:_-]*(\d)", v)
    if m:
        return f"heading:{next(g for g in m.groups() if g)}"
    if v.startswith("caption"):
        if "table" in v or "表" in v:
            return "caption:table"
        if "figure" in v or "fig" in v or "图" in v:
            return "caption:figure"
        return "caption:other"
    if v in ("title", "subtitle", "reference", "toc", "body", "other"):
        return v
    if v in ("references", "bibliography"):
        return "reference"
    if v in ("normal", "text", "paragraph"):
        return "body"
    return ""


def get_pstyle(p_el):
    pPr = p_el.find(qn("w:pPr"))
    if pPr is None:
        return ""
    ps = pPr.find(qn("w:pStyle"))
    return (ps.get(qn("w:val")) or "") if ps is not None else ""


def set_pstyle(p_el, style_id):
    if not style_id:
        return
    pPr = p_el.find(qn("w:pPr"))
    if pPr is None:
        pPr = OxmlElement("w:pPr")
        p_el.insert(0, pPr)
    ps = pPr.find(qn("w:pStyle"))
    if ps is None:
        ps = OxmlElement("w:pStyle")
        pPr.insert(0, ps)
    ps.set(qn("w:val"), style_id)


def strip_ppr(p_el):
    pPr = p_el.find(qn("w:pPr"))
    if pPr is None:
        return 0
    removed = 0
    for child in list(pPr):
        tag = child.tag.split("}")[-1]
        if tag in PPR_STRIP:
            pPr.remove(child)
            removed += 1
    return removed


def strip_run_formatting(p_el, style_role=False):
    removed = 0
    for r in p_el.iter(qn("w:r")):
        rPr = r.find(qn("w:rPr"))
        if rPr is None:
            continue
        for child in list(rPr):
            tag = child.tag.split("}")[-1]
            if tag in RUN_STRIP_ALL or (style_role and tag in RUN_STRIP_STYLE_ROLE):
                rPr.remove(child)
                removed += 1
    return removed


def style_name_map(doc):
    return {s.style_id: s.name for s in doc.styles}


def find_style_id_by_names(spec_styles, candidates):
    for cand in candidates:
        c = cand.lower().replace(" ", "")
        for sid, s in spec_styles.items():
            if sid.lower().replace(" ", "") == c or (s.get("name") or "").lower().replace(" ", "") == c:
                return sid
    return ""


def resolve_target(role, spec, role_styles, man_style_ids, man_style_names):
    """Return target style_id (template styles first, then manuscript styles)."""
    def pick(role_key, fallback_names, template_names):
        sid = role_styles.get(role_key, "") if role_styles else ""
        if sid:
            if not template_names or sid in template_names:
                return sid
        sid2 = find_style_id_by_names(spec.get("styles", {}), fallback_names)
        if sid2:
            return sid2
        for cand in fallback_names:
            if cand in man_style_ids:
                return cand
            for mid, nm in man_style_names.items():
                if (nm or "").lower() == cand.lower():
                    return mid
        return ""

    if role.startswith("heading:"):
        lvl = role.split(":")[1]
        names = [f"Heading {lvl}", f"Heading{lvl}", f"标题 {lvl}", f"标题{lvl}", f"Heading{lvl}"]
        return pick(f"heading{lvl}", names, man_style_ids if False else None) or \
            find_style_id_by_names(spec.get("styles", {}), names) or ""
    if role == "caption:table":
        return pick("table_caption", ["Table Caption", "Caption", "表题注", "题注"], None) or \
            resolve_target("body", spec, role_styles, man_style_ids, man_style_names)
    if role == "caption:figure":
        return pick("figure_caption", ["Figure Caption", "Caption", "图题注", "题注"], None) or \
            resolve_target("body", spec, role_styles, man_style_ids, man_style_names)
    if role == "caption:other":
        return pick("caption", ["Caption", "题注"], None)
    if role == "title":
        return pick("title", ["Title", "标题"], None)
    if role == "subtitle":
        return pick("subtitle", ["Subtitle", "副标题"], None)
    if role == "reference":
        return pick("reference", ["Bibliography", "References", "Reference", "参考文献"], None)
    if role == "toc":
        return pick("toc", ["TOC 1", "TOC Heading", "toc 1"], None)
    # body / other
    return pick("normal", ["Normal", "正文", "Body Text"], None) or "Normal"


def apply_text_edit(par, e):
    frm, to = e.get("from"), e.get("to")
    if frm is None or to is None:
        return False
    for r in par.runs:
        if frm in r.text:
            r.text = r.text.replace(frm, to)
            return True
    full = par.text
    if frm in full:
        new = full.replace(frm, to)
        if par.runs:
            par.runs[0].text = new
            for r in par.runs[1:]:
                r.text = ""
            return True
        par.add_run(new)
        return True
    return False


def set_update_fields(doc):
    try:
        settings = doc.settings.element
        if settings.find(qn("w:updateFields")) is None:
            uf = parse_xml(f'<w:updateFields {nsdecls("w")} w:val="true"/>')
            settings.append(uf)
            return True
    except Exception:
        pass
    return False


def three_line_borders(tbl_el, header_row=True):
    """Apply academic three-line table borders: top/bottom 1.5pt, header 0.75pt, no verticals."""
    tblPr = tbl_el.find(qn("w:tblPr"))
    if tblPr is None:
        tblPr = OxmlElement("w:tblPr")
        tbl_el.insert(0, tblPr)
    old = tblPr.find(qn("w:tblBorders"))
    if old is not None:
        tblPr.remove(old)
    bd = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="12" w:space="0" w:color="auto"/>'
        '<w:left w:val="nil"/>'
        '<w:bottom w:val="single" w:sz="12" w:space="0" w:color="auto"/>'
        '<w:right w:val="nil"/>'
        '<w:insideH w:val="nil"/>'
        '<w:insideV w:val="nil"/>'
        '</w:tblBorders>')
    look = tblPr.find(qn("w:tblLook"))
    if look is not None:
        look.addprevious(bd)
    else:
        tblPr.append(bd)
    rows = tbl_el.findall(qn("w:tr"))
    if header_row and rows:
        for tc in rows[0].findall(qn("w:tc")):
            tcPr = tc.find(qn("w:tcPr"))
            if tcPr is None:
                tcPr = OxmlElement("w:tcPr")
                tc.insert(0, tcPr)
            oldb = tcPr.find(qn("w:tcBorders"))
            if oldb is not None:
                tcPr.remove(oldb)
            tcb = parse_xml(f'<w:tcBorders {nsdecls("w")}><w:bottom w:val="single" w:sz="6" w:space="0" w:color="auto"/></w:tcBorders>')
            anchor = None
            for tag in ("shd", "noWrap", "tcMar", "textDirection", "tcFitText", "vAlign", "hideMark"):
                anchor = tcPr.find(qn(f"w:{tag}"))
                if anchor is not None:
                    break
            if anchor is not None:
                anchor.addprevious(tcb)
            else:
                tcPr.append(tcb)


def resolve_table_style(doc, wanted):
    if not wanted:
        return ""
    w = re.sub(r"\s+", "", str(wanted)).lower()
    for s in doc.styles:
        try:
            if str(s.type).split()[0] != "TABLE":
                continue
            if re.sub(r"\s+", "", s.style_id).lower() == w or re.sub(r"\s+", "", s.name).lower() == w:
                return s.style_id
        except Exception:
            continue
    return ""


def format_tables(doc, target_style, three_line):
    target_style = resolve_table_style(doc, target_style)
    count = 0
    for tbl in doc.tables:
        el = tbl._tbl
        if target_style:
            tblPr = el.find(qn("w:tblPr"))
            if tblPr is None:
                tblPr = OxmlElement("w:tblPr")
                el.insert(0, tblPr)
            ts = tblPr.find(qn("w:tblStyle"))
            if ts is None:
                ts = OxmlElement("w:tblStyle")
                tblPr.insert(0, ts)
            ts.set(qn("w:val"), target_style)
        if three_line:
            three_line_borders(el)
        count += 1
    return count


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--plan", default="")
    ap.add_argument("--template", default="")
    ap.add_argument("--manuscript", default="")
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    work = Path(args.work)
    plan_path = Path(args.plan) if args.plan else work / "format_plan.json"
    plan = read_json(plan_path, {}) or {}
    spec = read_json(work / "template_spec.json", {}) or {}
    model_file = read_json(work / "manuscript_model.json", {}) or {}
    if not spec:
        print("ERROR: template_spec.json missing. Run analyze_template.py first.")
        return 1
    template = Path(args.template) if args.template else Path(spec.get("file", ""))
    man_file = Path(args.manuscript) if args.manuscript else Path(model_file.get("file", ""))
    if not man_file.exists():
        print("ERROR: manuscript not found. Run extract_manuscript.py first or pass --manuscript.")
        return 1
    out = Path(args.out) if args.out else work / "formatted.docx"
    template_route = "docx" if template.suffix.lower() in (".docx", ".dotx") and template.exists() else "text"
    warnings = []
    report = {"route": None, "template": str(template) if template.exists() else None,
              "template_route": template_route, "manuscript": str(man_file), "output": str(out),
              "role_overrides_used": 0, "style_changes": {}, "paragraphs": 0,
              "direct_formatting_removed": 0, "tables_formatted": 0, "captions_moved": [],
              "section_breaks_removed": 0, "toc_reinserted": 0, "allowed_edits": [],
              "update_fields": False, "warnings": []}

    # ---------------- load manuscript -----------------
    is_docx = man_file.suffix.lower() in (".docx", ".dotx")
    if is_docx:
        man = Document(str(man_file))
        model = extract_model(man_file)
    else:
        # rebuild a docx from extracted blocks (lossy, recorded)
        from skilllib import make_blocks  # noqa: E402
        man = Document()
        blocks = read_json(work / "blocks.json", []) or []
        for b in blocks:
            man.add_paragraph(b["text"])
        tmp = work / "_manuscript_from_text.docx"
        man.save(str(tmp))
        model = extract_model(tmp)
        warnings.append("manuscript was not .docx: rebuilt from extracted text (formatting of the original file "
                        "cannot be preserved beyond text); recorded as limitation")

    man_style_ids = {s.style_id for s in man.styles}
    man_style_names = {s.style_id: s.name for s in man.styles}
    role_styles = spec.get("role_styles", {}) or {}
    overrides = {str(k): norm_role(v) for k, v in (plan.get("role_overrides") or {}).items()}

    # ---------------- prepare manuscript XML (roles, direct formatting) -----------------
    paras = model["paragraphs"]
    man_paras = list(man.paragraphs)
    if len(man_paras) != len(paras):
        warnings.append(f"paragraph count mismatch model={len(paras)} docx={len(man_paras)}; roles assigned by index up to min")
    n = min(len(man_paras), len(paras))
    for i in range(n):
        par, pm = man_paras[i], paras[i]
        role = overrides.get(pm["id"]) or norm_role(pm.get("role_guess", "body")) or "body"
        if pm["id"] in overrides:
            report["role_overrides_used"] += 1
        target = resolve_target(role, spec, role_styles, man_style_ids, man_style_names)
        if not target:
            target = "Normal" if template_route != "docx" else ""
        set_pstyle(par._p, target)
        if template_route == "docx" and target and target not in spec.get("styles", {}):
            warnings.append(f"target style {target!r} for role {role} is not defined in the template; "
                            f"paragraph {pm['id']} may fall back to Normal")
        report["style_changes"][role] = report["style_changes"].get(role, 0) + 1
        report["paragraphs"] += 1
        report["direct_formatting_removed"] += strip_ppr(par._p)
        style_role = role.startswith("heading") or role in ("title", "subtitle", "caption:table",
                                                             "caption:figure", "caption:other", "reference", "toc")
        report["direct_formatting_removed"] += strip_run_formatting(par._p, style_role=style_role)

    # table cell paragraphs: set Normal (or template normal), strip font family/size only; keep bold/alignment
    normal_style = resolve_target("body", spec, role_styles, man_style_ids, man_style_names) or "Normal"
    for tbl in man.tables:
        for row in tbl.rows:
            for cell in row.cells:
                for par in cell.paragraphs:
                    set_pstyle(par._p, normal_style)
                    report["direct_formatting_removed"] += strip_run_formatting(par._p, style_role=False)

    # allowed edits
    for e in plan.get("allowed_edits") or []:
        match = str(e.get("paragraph_match") or "")
        applied = 0
        for par in man.paragraphs:
            if match and match not in par.text:
                continue
            if apply_text_edit(par, e):
                applied += 1
                if not match:
                    break
        report["allowed_edits"].append({"paragraph_match": match, "from": e.get("from"), "to": e.get("to"),
                                        "reason": e.get("reason", ""), "applied": applied})
        if applied == 0:
            warnings.append(f"allowed_edit not applied (source text not found): {e.get('from')!r}")

    # table formatting (style + three-line)
    table_style = plan.get("table_style") or spec.get("table_style") or ""
    three_line = plan.get("three_line_table")
    if three_line is None:
        three_line = template_route == "docx" and bool(spec.get("table_borders"))
    report["tables_formatted"] = format_tables(man, table_style, bool(three_line))

    # caption movement (on manuscript body before copying)
    roles_by_el = {}
    p_els = [c for c in list(man.element.body) if c.tag == qn("w:p")]
    for el, pm in zip(p_els, paras):
        roles_by_el[id(el)] = pm
    cap_pos = plan.get("caption_positions") or {}
    desired_table = cap_pos.get("table") or (spec.get("captions", {}).get("table", {}) or {}).get("position") or "above"
    desired_fig = cap_pos.get("figure") or (spec.get("captions", {}).get("figure", {}) or {}).get("position") or "below"

    def caption_kind(el):
        pm = roles_by_el.get(id(el))
        if not pm or pm.get("role_guess") != "caption":
            return None
        return pm.get("caption_kind")

    body_children = [c for c in list(man.element.body) if c.tag != qn("w:sectPr")]
    for i, child in enumerate(list(body_children)):
        if child.tag == qn("w:tbl"):
            want = desired_table
            cap = None
            idx = body_children.index(child) if child in body_children else -1
            if idx < 0:
                continue
            if idx > 0 and caption_kind(body_children[idx - 1]) == "table":
                cap = body_children[idx - 1]
            elif idx + 1 < len(body_children) and caption_kind(body_children[idx + 1]) == "table":
                cap = body_children[idx + 1]
            if cap is not None:
                if want == "above" and (idx == 0 or body_children[idx - 1] is not cap):
                    child.addprevious(cap)
                    body_children.remove(cap)
                    body_children.insert(body_children.index(child), cap)
                    report["captions_moved"].append({"kind": "table", "to": "above", "caption": para_text(cap)[:80]})
                elif want == "below" and (idx + 1 >= len(body_children) or body_children[idx + 1] is not cap):
                    child.addnext(cap)
                    body_children.remove(cap)
                    body_children.insert(body_children.index(child) + 1, cap)
                    report["captions_moved"].append({"kind": "table", "to": "below", "caption": para_text(cap)[:80]})
        elif child.tag == qn("w:p") and any(x.tag.split("}")[-1] in ("drawing", "pict") for x in child.iter()):
            want = desired_fig
            idx = body_children.index(child) if child in body_children else -1
            if idx < 0:
                continue
            cap = None
            if idx > 0 and caption_kind(body_children[idx - 1]) == "figure":
                cap = body_children[idx - 1]
            elif idx + 1 < len(body_children) and caption_kind(body_children[idx + 1]) == "figure":
                cap = body_children[idx + 1]
            if cap is not None:
                if want == "below" and (idx + 1 >= len(body_children) or body_children[idx + 1] is not cap):
                    child.addnext(cap)
                    body_children.remove(cap)
                    body_children.insert(body_children.index(child) + 1, cap)
                    report["captions_moved"].append({"kind": "figure", "to": "below", "caption": para_text(cap)[:80]})
                elif want == "above" and (idx == 0 or body_children[idx - 1] is not cap):
                    child.addprevious(cap)
                    body_children.remove(cap)
                    body_children.insert(body_children.index(child), cap)
                    report["captions_moved"].append({"kind": "figure", "to": "above", "caption": para_text(cap)[:80]})

    # ---------------- build output document (manuscript base; import template formatting) -----------------
    if template_route == "docx":
        tpl = Document(str(template))
        # 1) numbering merge (template abstractNum/num appended with remapped ids)
        num_map = {}
        try:
            man_num = man.part.numbering_part.element
            tpl_num = tpl.part.numbering_part.element
            existing_abs = [int(x.get(qn("w:abstractNumId"))) for x in man_num.findall(qn("w:abstractNum"))]
            existing_num = [int(x.get(qn("w:numId"))) for x in man_num.findall(qn("w:num"))]
            next_abs = (max(existing_abs) + 1) if existing_abs else 0
            next_num = (max(existing_num) + 1) if existing_num else 1
            abs_map = {}
            for an in tpl_num.findall(qn("w:abstractNum")):
                old = int(an.get(qn("w:abstractNumId")))
                new = next_abs
                next_abs += 1
                abs_map[old] = new
                el = copy.deepcopy(an)
                el.set(qn("w:abstractNumId"), str(new))
                man_num.append(el)
            for nm in tpl_num.findall(qn("w:num")):
                old = int(nm.get(qn("w:numId")))
                new = next_num
                next_num += 1
                num_map[old] = new
                el = copy.deepcopy(nm)
                el.set(qn("w:numId"), str(new))
                an = el.find(qn("w:abstractNumId"))
                if an is not None:
                    try:
                        ov = int(an.get(qn("w:val")))
                        if ov in abs_map:
                            an.set(qn("w:val"), str(abs_map[ov]))
                    except Exception:
                        pass
                man_num.append(el)
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"numbering definitions not merged: {type(exc).__name__}: {exc}")
        # 2) styles: replace template-named styles with template definitions; keep manuscript-only styles
        man_styles_el = man.styles.element
        tpl_styles_el = tpl.styles.element
        man_styles_by_id = {st.get(qn("w:styleId")): st for st in man_styles_el.findall(qn("w:style"))}
        copied_styles = 0
        for st in tpl_styles_el.findall(qn("w:style")):
            sid = st.get(qn("w:styleId"))
            new_el = copy.deepcopy(st)
            for nid in new_el.iter(qn("w:numId")):
                v = nid.get(qn("w:val"))
                if v is not None:
                    try:
                        iv = int(v)
                        if iv in num_map:
                            nid.set(qn("w:val"), str(num_map[iv]))
                    except Exception:
                        pass
            if sid in man_styles_by_id:
                man_styles_el.replace(man_styles_by_id[sid], new_el)
            else:
                man_styles_el.append(new_el)
            copied_styles += 1
        tpl_dd = tpl_styles_el.find(qn("w:docDefaults"))
        man_dd = man_styles_el.find(qn("w:docDefaults"))
        if tpl_dd is not None:
            new_dd = copy.deepcopy(tpl_dd)
            if man_dd is not None:
                man_styles_el.replace(man_dd, new_dd)
            else:
                man_styles_el.insert(0, new_dd)
        report["styles_imported"] = copied_styles
        # 3) section page setup from the template's body section
        tpl_sect = tpl.element.body.find(qn("w:sectPr"))
        SECT_ORDER = ["footnotePr", "endnotePr", "type", "pgSz", "pgMar", "paperSrc", "pgBorders", "lnNumType",
                      "pgNumType", "cols", "formProt", "vAlign", "noEndnote", "titlePg", "textDirection", "bidi",
                      "rtlGutter", "docGrid", "printerSettings", "sectPrChange"]

        def put_sect_child(ms, tag, tel):
            mel = ms.find(qn(f"w:{tag}"))
            if mel is not None:
                ms.remove(mel)
            if tel is None:
                return
            newel = copy.deepcopy(tel)
            pos = SECT_ORDER.index(tag) if tag in SECT_ORDER else len(SECT_ORDER)
            inserted = False
            for existing in list(ms):
                etag = existing.tag.split("}")[-1]
                epos = SECT_ORDER.index(etag) if etag in SECT_ORDER else len(SECT_ORDER)
                if epos > pos:
                    existing.addprevious(newel)
                    inserted = True
                    break
            if not inserted:
                ms.append(newel)

        if tpl_sect is not None:
            for sec in man.sections:
                ms = sec._sectPr
                for tag in ("pgSz", "pgMar", "paperSrc", "pgBorders", "lnNumType", "pgNumType", "cols",
                            "vAlign", "titlePg", "textDirection", "docGrid", "bidi", "rtlGutter"):
                    put_sect_child(ms, tag, tpl_sect.find(qn(f"w:{tag}")))
        report["template_page"] = parse_sectPr(tpl_sect) if tpl_sect is not None else {}
        # 4) headers/footers: copy the template's body-section header/footer content into manuscript sections
        tpl_sec = tpl.sections[-1] if tpl.sections else None
        for cand in reversed(tpl.sections):
            try:
                if (cand.header.paragraphs and any(p.text.strip() for p in cand.header.paragraphs)) or \
                        (cand.footer.paragraphs and any(p.text.strip() for p in cand.footer.paragraphs)):
                    tpl_sec = cand
                    break
            except Exception:
                continue

        def copy_hf(src_hf, dst_hf):
            try:
                src_el = src_hf._element
                dst_el = dst_hf._element
                src_children = [c for c in list(src_el) if c.tag != qn("w:sectPr")]
                for c in list(dst_el):
                    if c.tag != qn("w:sectPr"):
                        dst_el.remove(c)
                has_rels = False
                for c in src_children:
                    for x in c.iter():
                        if any(k.endswith("}embed") or k.endswith("}id") or k.endswith("}link") for k in x.attrib):
                            has_rels = True
                    dst_el.append(copy.deepcopy(c))
                return has_rels
            except Exception as exc:  # noqa: BLE001
                warnings.append(f"header/footer copy failed: {type(exc).__name__}: {exc}")
                return False

        if tpl_sec is not None:
            hf_warned = False
            for i, sec in enumerate(man.sections):
                try:
                    if i > 0:
                        # subsequent sections inherit from the first in Word; keep it simple & explicit
                        pass
                    sec.header.is_linked_to_previous = False
                    sec.footer.is_linked_to_previous = False
                    if copy_hf(tpl_sec.header, sec.header):
                        hf_warned = True
                    if copy_hf(tpl_sec.footer, sec.footer):
                        hf_warned = True
                    try:
                        if tpl_sec.different_first_page_header_footer:
                            sec.different_first_page_header_footer = True
                            if copy_hf(tpl_sec.first_page_header, sec.first_page_header):
                                hf_warned = True
                            if copy_hf(tpl_sec.first_page_footer, sec.first_page_footer):
                                hf_warned = True
                    except Exception:
                        pass
                except Exception as exc:  # noqa: BLE001
                    warnings.append(f"section {i} header/footer: {type(exc).__name__}: {exc}")
            if hf_warned:
                warnings.append("header/footer content copied from the template references images/links by r:id; "
                                "those header images are not guaranteed to resolve — inspect the rendered preview")
            report["headers_copied"] = True
        # 5) TOC field from template (if any) reinserted before the first heading; updateFields set
        toc_els = []
        tpl_ps = tpl.element.body.findall(qn("w:p"))
        for idx, p in enumerate(tpl_ps):
            instr = []
            for el in p.iter():
                tag = el.tag.split("}")[-1]
                if tag == "instrText" and el.text:
                    instr.append(el.text.upper())
                elif tag == "fldSimple":
                    instr.append((el.get(qn("w:instr")) or "").upper())
            if any("TOC" in x for x in instr):
                toc_els.append(copy.deepcopy(p))
        if toc_els:
            heading_ids = {v for k, v in role_styles.items() if k.startswith("heading")}
            target = None
            for p in list(man.element.body.findall(qn("w:p"))):
                if get_pstyle(p) in heading_ids and para_text(p):
                    target = p
                    break
            if target is None:
                ps = [p for p in man.element.body.findall(qn("w:p")) if para_text(p)]
                target = ps[min(1, len(ps) - 1)] if ps else None
            for tp in toc_els:
                if target is not None:
                    target.addprevious(tp)
                else:
                    man.element.body.find(qn("w:sectPr")).addprevious(tp)
                report["toc_reinserted"] += 1
        report["update_fields"] = set_update_fields(man)
        out_doc = man
        report["route"] = "manuscript-base-template-styles"
    else:
        # no docx template: use the manuscript as base and apply the text-extracted spec
        normal = None
        for s in man.styles:
            if s.style_id == normal_style or (s.name or "").lower() == "normal":
                normal = s
                break
        spec_norm = spec.get("normalized", {}) or {}
        if normal is not None:
            try:
                if spec_norm.get("normal_font"):
                    normal.font.name = spec_norm["normal_font"]
                if spec_norm.get("normal_size_pt"):
                    from docx.shared import Pt  # type: ignore
                    normal.font.size = Pt(float(spec_norm["normal_size_pt"]))
            except Exception as exc:  # noqa: BLE001
                warnings.append(f"could not set Normal style from text spec: {exc}")
        page = spec.get("page", {})
        margins = page.get("margins_cm") or {}
        try:
            from docx.shared import Cm  # type: ignore
            if margins:
                for sec in man.sections:
                    if margins.get("top") is not None:
                        sec.top_margin = Cm(float(margins["top"]))
                    if margins.get("bottom") is not None:
                        sec.bottom_margin = Cm(float(margins["bottom"]))
                    if margins.get("left") is not None:
                        sec.left_margin = Cm(float(margins["left"]))
                    if margins.get("right") is not None:
                        sec.right_margin = Cm(float(margins["right"]))
            cols = page.get("columns")
            if cols:
                for sec in man.sections:
                    sectPr = sec._sectPr
                    c = sectPr.find(qn("w:cols"))
                    if c is None:
                        c = OxmlElement("w:cols")
                        sectPr.append(c)
                    c.set(qn("w:num"), str(int(cols)))
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"could not apply page spec: {exc}")
        out_doc = man
        report["route"] = "manuscript-base-text-spec"
    out.parent.mkdir(parents=True, exist_ok=True)
    out_doc.save(str(out))
    report.update({
        "ok": True, "output_sha256": sha256_file(out), "bytes": out.stat().st_size,
        "output_name": plan.get("output_name") or out.name,
        "warnings": warnings,
    })
    write_json(work / "apply_report.json", report)
    print(f"RESULT: PASS applied template ({report['route']}) -> {out} ({out.stat().st_size} bytes)")
    print(f"  paragraphs={report['paragraphs']} style_changes={report['style_changes']} "
          f"direct_formatting_removed={report['direct_formatting_removed']} tables={report['tables_formatted']} "
          f"captions_moved={len(report['captions_moved'])} toc_reinserted={report['toc_reinserted']}")
    for w in warnings[:10]:
        print("  WARN:", w)
    return 0


if __name__ == "__main__":
    sys.exit(main())
