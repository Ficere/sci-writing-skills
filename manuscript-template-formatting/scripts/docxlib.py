#!/usr/bin/env python3
"""DOCX inspection helpers for template-matching manuscripts (python-docx based).

Provides: style/run/paragraph property readers, a rich document model
(sections, styles, paragraphs, tables, images, equations, footnotes, comments,
fields, hyperlinks, bookmarks), role guessing (title/heading/caption/body/
reference/toc) and a human-readable dump.

Used by analyze_template.py, extract_manuscript.py, apply_template.py,
check_fidelity.py, check_conformance.py and render_docx.py.
"""
from __future__ import annotations

import re
import zipfile
from pathlib import Path

from docx import Document  # type: ignore
from docx.oxml.ns import qn  # type: ignore

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

TWIP_CM = 2.54 / 1440.0
TWIP_PT = 1 / 20.0


def cm(emu):
    try:
        return round(int(emu) / 360000.0, 3)
    except Exception:
        return None


def twips_cm(v):
    try:
        return round(int(v) * TWIP_CM, 3)
    except Exception:
        return None


def _attr(el, name):
    if el is None:
        return None
    return el.get(qn(f"w:{name}"))


def rpr_info(rPr):
    info = {}
    if rPr is None:
        return info
    rf = rPr.find(qn("w:rFonts"))
    if rf is not None:
        info["font_ascii"] = _attr(rf, "ascii") or _attr(rf, "hAnsi")
        info["font_eastasia"] = _attr(rf, "eastAsia")
    sz = rPr.find(qn("w:sz"))
    if sz is not None:
        try:
            info["size_pt"] = round(int(_attr(sz, "val")) / 2.0, 2)
        except Exception:
            pass
    for tag, key in (("w:b", "bold"), ("w:i", "italic"), ("w:caps", "caps")):
        el = rPr.find(qn(tag))
        if el is not None:
            val = _attr(el, "val")
            info[key] = val not in ("0", "false", "off")
    col = rPr.find(qn("w:color"))
    if col is not None:
        info["color"] = _attr(col, "val")
    u = rPr.find(qn("w:u"))
    if u is not None:
        info["underline"] = _attr(u, "val") or "single"
    stamp = []
    for key in ("font_ascii", "font_eastasia", "size_pt", "bold", "italic", "color"):
        if key in info:
            stamp.append(key)
    info["direct_keys"] = stamp
    return info


def ppr_info(pPr):
    info = {}
    if pPr is None:
        return info
    jc = pPr.find(qn("w:jc"))
    if jc is not None:
        info["align"] = _attr(jc, "val")
    sp = pPr.find(qn("w:spacing"))
    if sp is not None:
        for attr, key, conv in (("before", "space_before_pt", 20), ("after", "space_after_pt", 20),
                                ("beforeLines", "space_before_lines", 100), ("afterLines", "space_after_lines", 100)):
            v = _attr(sp, attr)
            if v is not None:
                try:
                    info[key] = round(int(v) / conv, 2)
                except Exception:
                    pass
        line = _attr(sp, "line")
        rule = _attr(sp, "lineRule")
        if line is not None:
            try:
                if rule in (None, "auto"):
                    info["line_spacing_multiple"] = round(int(line) / 240.0, 2)
                else:
                    info["line_spacing_pt"] = round(int(line) / 20.0, 2)
                    info["line_rule"] = rule
            except Exception:
                pass
    ind = pPr.find(qn("w:ind"))
    if ind is not None:
        for attr, key, conv in (("firstLine", "first_line_indent_cm", TWIP_CM),
                                ("hanging", "hanging_indent_cm", TWIP_CM),
                                ("left", "left_indent_cm", TWIP_CM),
                                ("right", "right_indent_cm", TWIP_CM)):
            v = _attr(ind, attr)
            if v is not None:
                try:
                    info[key] = round(int(v) * conv, 3)
                except Exception:
                    pass
    kn = pPr.find(qn("w:keepNext"))
    if kn is not None:
        info["keep_with_next"] = _attr(kn, "val") not in ("0", "false")
    ol = pPr.find(qn("w:outlineLvl"))
    if ol is not None:
        try:
            info["outline_level"] = int(_attr(ol, "val")) + 1
        except Exception:
            pass
    num = pPr.find(qn("w:numPr"))
    if num is not None:
        nid = num.find(qn("w:numId"))
        ilvl = num.find(qn("w:ilvl"))
        if nid is not None:
            info["num_id"] = _attr(nid, "val")
        if ilvl is not None:
            info["ilvl"] = _attr(ilvl, "val")
    if pPr.find(qn("w:sectPr")) is not None:
        info["has_sectPr"] = True
    if pPr.find(qn("w:pageBreakBefore")) is not None:
        info["page_break_before"] = True
    return info


def style_info(style):
    el = style.element
    info = {
        "id": style.style_id,
        "name": style.name,
        "type": str(style.type).split()[0] if style.type is not None else "",
        "builtin": bool(style.builtin),
        "hidden": bool(style.hidden),
    }
    try:
        if style.base_style is not None:
            info["based_on"] = style.base_style.style_id
    except Exception:
        pass
    try:
        if style.next_paragraph_style is not None:
            info["next"] = style.next_paragraph_style.style_id
    except Exception:
        pass
    rPr = el.find(qn("w:rPr"))
    pPr = el.find(qn("w:pPr"))
    info.update(rpr_info(rPr))
    info.update(ppr_info(pPr))
    return info


def doc_defaults(doc):
    out = {}
    try:
        dd = doc.styles.element.find(qn("w:docDefaults"))
        if dd is not None:
            rprd = dd.find(qn("w:rPrDefault"))
            if rprd is not None:
                out.update({"rPr": rpr_info(rprd.find(qn("w:rPr")))})
            pprd = dd.find(qn("w:pPrDefault"))
            if pprd is not None:
                out.update({"pPr": ppr_info(pprd.find(qn("w:pPr")))})
    except Exception:
        pass
    return out


def effective_style(doc, style_id, props=None):
    """Walk based_on chain: returns merged dict (child overrides parent)."""
    styles = {s.style_id: s for s in doc.styles}
    chain = []
    sid = style_id
    seen = set()
    while sid and sid in styles and sid not in seen:
        seen.add(sid)
        chain.append(sid)
        s = styles[sid]
        nxt = None
        try:
            if s.base_style is not None:
                nxt = s.base_style.style_id
        except Exception:
            pass
        sid = nxt
    merged = {}
    for sid in reversed(chain):
        merged.update(style_info(styles[sid]))
    if chain:
        merged["resolved_style"] = chain
    return merged


def parse_sectPr(sectPr, part=None):
    info = {}
    pgSz = sectPr.find(qn("w:pgSz"))
    if pgSz is not None:
        info["page_width_cm"] = twips_cm(_attr(pgSz, "w"))
        info["page_height_cm"] = twips_cm(_attr(pgSz, "h"))
        info["orientation"] = _attr(pgSz, "orient") or "portrait"
    pgMar = sectPr.find(qn("w:pgMar"))
    if pgMar is not None:
        for attr, key in (("top", "margin_top_cm"), ("bottom", "margin_bottom_cm"),
                          ("left", "margin_left_cm"), ("right", "margin_right_cm"),
                          ("header", "header_distance_cm"), ("footer", "footer_distance_cm"),
                          ("gutter", "gutter_cm")):
            v = _attr(pgMar, attr)
            if v is not None:
                try:
                    info[key] = round(abs(int(v)) * TWIP_CM, 3)
                except Exception:
                    pass
    cols = sectPr.find(qn("w:cols"))
    if cols is not None:
        info["columns"] = int(_attr(cols, "num") or 1)
        try:
            info["column_space_cm"] = round(int(_attr(cols, "space") or 720) * TWIP_CM, 3)
        except Exception:
            pass
    tpb = sectPr.find(qn("w:titlePg"))
    if tpb is not None:
        info["different_first_page"] = True
    typ = sectPr.find(qn("w:type"))
    if typ is not None:
        info["section_start"] = _attr(typ, "val")
    return info


def extract_sections(doc):
    out = []
    for i, sec in enumerate(doc.sections):
        info = parse_sectPr(sec._sectPr)
        info["index"] = i
        info["start_type"] = str(sec.start_type) if sec.start_type is not None else None
        try:
            info["header_text"] = "\n".join(p.text for p in sec.header.paragraphs if p.text.strip())
            info["header_linked"] = bool(sec.header.is_linked_to_previous)
        except Exception:
            info["header_text"] = ""
        try:
            info["footer_text"] = "\n".join(p.text for p in sec.footer.paragraphs if p.text.strip())
            info["footer_linked"] = bool(sec.footer.is_linked_to_previous)
        except Exception:
            info["footer_text"] = ""
        try:
            info["header_xml_has_page_field"] = "PAGE" in _xml_text(sec.header._element)
        except Exception:
            info["header_xml_has_page_field"] = False
        try:
            info["footer_xml_has_page_field"] = "PAGE" in _xml_text(sec.footer._element)
        except Exception:
            info["footer_xml_has_page_field"] = False
        try:
            if sec.different_first_page_header_footer:
                info["first_header_has_page_field"] = "PAGE" in _xml_text(sec.first_page_header._element)
                info["first_footer_has_page_field"] = "PAGE" in _xml_text(sec.first_page_footer._element)
        except Exception:
            pass
        out.append(info)
    return out


def _xml_text(el):
    try:
        from lxml import etree  # type: ignore
        return etree.tostring(el, encoding="unicode")
    except Exception:
        return ""


def _part_xml(zf, name):
    try:
        return zf.read(name).decode("utf-8", "replace")
    except Exception:
        return ""


def package_parts(path):
    try:
        with zipfile.ZipFile(str(path)) as zf:
            names = zf.namelist()
            return {
                "names": names,
                "footnotes_xml": _part_xml(zf, "word/footnotes.xml"),
                "endnotes_xml": _part_xml(zf, "word/endnotes.xml"),
                "comments_xml": _part_xml(zf, "word/comments.xml"),
                "settings_xml": _part_xml(zf, "word/settings.xml"),
                "styles_xml": _part_xml(zf, "word/styles.xml"),
                "media": [n for n in names if n.startswith("word/media/")],
                "headers": [n for n in names if re.match(r"word/header\d*\.xml", n)],
                "footers": [n for n in names if re.match(r"word/footer\d*\.xml", n)],
                "theme": [n for n in names if n.startswith("word/theme/")],
                "embeddings": [n for n in names if n.startswith("word/embeddings/")],
            }
    except Exception:
        return {"names": [], "media": [], "headers": [], "footers": [], "theme": [], "embeddings": []}


def _part_texts(xml):
    return [m.strip() for m in re.findall(r"<w:t[^>]*>([^<]*)</w:t>", xml or "") if m.strip()]


def extract_fields_in_para(p_el):
    instr = []
    for el in p_el.iter():
        tag = el.tag.split("}")[-1]
        if tag == "instrText" and el.text:
            instr.append(el.text.strip())
        elif tag == "fldSimple":
            v = el.get(qn("w:instr"))
            if v:
                instr.append(v.strip())
    return instr


def para_text(p_el):
    parts = []
    for node in p_el.iter():
        tag = node.tag.split("}")[-1]
        if tag == "t" and node.text:
            parts.append(node.text)
        elif tag == "tab":
            parts.append("\t")
        elif tag == "br":
            parts.append("\n")
    return "".join(parts).strip()


def para_runs(p_el):
    runs = []
    for r in p_el.findall(qn("w:r")):
        txt = "".join(t.text or "" for t in r.findall(qn("w:t")))
        if not txt:
            continue
        info = rpr_info(r.find(qn("w:rPr")))
        info["text"] = txt
        runs.append(info)
    return runs


def _has(el, tag):
    return any(x.tag.split("}")[-1] == tag for x in el.iter())


def role_from_style(style_name, style_id=""):
    s = f"{style_name or ''} {style_id or ''}".lower()
    m = re.search(r"heading\s*(\d+)|标题\s*(\d+)|heading(\d+)", s)
    if m:
        lvl = int(next(g for g in m.groups() if g)) if any(m.groups()) else 1
        return f"heading:{lvl}"
    if "caption" in s or "题注" in s:
        return "caption"
    if "subtitle" in s or "副标题" in s:
        return "subtitle"
    if s.strip().startswith("title") or "标题" == (style_name or "").strip():
        return "title"
    if "bibliograph" in s or "reference" in s or "参考文献" in s:
        return "reference"
    if "toc" in s or "contents" in s or "目录" in s:
        return "toc"
    if "footnote" in s or "endnote" in s or "脚注" in s or "尾注" in s:
        return "footnote"
    if "normal" in s or "body" in s or "正文" in s or "first paragraph" in s:
        return "body"
    if "list" in s:
        return "body"
    if "quote" in s:
        return "body"
    return ""


CAPTION_RE = re.compile(r"^(?:(?:Figure|Fig\.?|Scheme|Chart)\s*\d+[a-zA-Z]?(?:\.\d+)?|Table\s*\d+[a-zA-Z]?|"
                        r"图\s*\d+(?:\.\d+)?|表\s*\d+(?:\.\d+)?|附图\s*\d+)\s*[.:：\-–—\s]")
CAPTION_TABLE_RE = re.compile(r"^(?:Table\s*\d+|表\s*\d+|附表\s*\d+)", re.I)
CAPTION_FIGURE_RE = re.compile(r"^(?:Figure|Fig\.?|Scheme|Chart|图\s*\d+|附图\s*\d+)", re.I)
SECTION_WORD_RE = re.compile(
    r"^(?:\d+(?:\.\d+)*[.)、]?\s+)?(abstract|summary|introduction|background|methods?|materials and methods|"
    r"methodology|results?|discussion|conclusions?|limitations?|references?|bibliography|acknowledge?ments?|"
    r"funding|data availability|conflict(?:s)? of interest|ethics|appendix|supplementary|"
    r"摘要|引言|前言|背景|方法|材料与方法|结果|讨论|结论|局限|参考文献|致谢|附录)\s*$", re.I)
NUMBERED_HEAD_RE = re.compile(r"^(\d+(?:\.\d+)*)[.)、]?\s+\S")


def guess_roles(paragraphs, style_map=None):
    """paragraphs: [{id, text, style_id, style_name, has_drawing, has_math, ...}] (mutated)."""
    style_map = style_map or {}
    in_refs = False
    seen_heading = False
    for i, p in enumerate(paragraphs):
        role = ""
        sname = p.get("style_name") or ""
        role = role_from_style(sname, p.get("style_id") or "")
        if not role and sname in style_map:
            role = style_map[sname]
        text = (p.get("text") or "").strip()
        # references section
        if re.match(r"^(references?|bibliography|参考文献)\s*$", text, re.I) and len(text) < 40:
            role = "heading:1"
            in_refs = True
        if in_refs and role in ("", "body") and text:
            role = "reference"
        # captions
        if CAPTION_RE.match(text) and len(text) < 400:
            role = "caption"
        # numbered / named section headings when style gives nothing
        if role in ("", "body") and text and len(text) <= 140:
            m = NUMBERED_HEAD_RE.match(text)
            if m and not text.endswith((".", "。", ";", "；")) and len(text.split()) <= 14:
                role = f"heading:{m.group(1).count('.') + 1}"
            elif SECTION_WORD_RE.match(text) and not text.endswith((".", "。")):
                role = "heading:1"
        # title: first non-empty paragraph of the document
        if i == 0 and text and role in ("", "body") and len(text) < 300:
            role = "title"
        if role.startswith("heading"):
            seen_heading = True
        if not role:
            role = "body"
        if role in ("title", "subtitle", "caption"):
            pass
        p["role_guess"] = role
        if role == "caption":
            p["caption_kind"] = "table" if CAPTION_TABLE_RE.match(text) else (
                "figure" if CAPTION_FIGURE_RE.match(text) else "other")
        if role.startswith("heading"):
            p["heading_level"] = int(role.split(":")[1])
    return paragraphs


def extract_model(path, with_styles=True):
    path = Path(path)
    doc = Document(str(path))
    parts = package_parts(path)
    model = {
        "file": str(path), "name": path.name,
        "sections": extract_sections(doc),
        "doc_defaults": doc_defaults(doc),
        "paragraphs": [], "tables": [], "other_blocks": [],
        "counts": {},
        "parts": {k: (v if isinstance(v, (list, int)) else (len(v) if isinstance(v, str) else v))
                  for k, v in parts.items() if k not in ("footnotes_xml", "endnotes_xml", "comments_xml",
                                                         "settings_xml", "styles_xml")},
    }
    body = doc.element.body
    pid = 0
    tid = 0
    style_by_id = {s.style_id: s for s in doc.styles}
    for child in list(body):
        tag = child.tag.split("}")[-1]
        if tag == "p":
            pid += 1
            pPr = child.find(qn("w:pPr"))
            style_id = ""
            if pPr is not None:
                ps = pPr.find(qn("w:pStyle"))
                if ps is not None:
                    style_id = _attr(ps, "val") or ""
            style_name = style_by_id[style_id].name if style_id in style_by_id else ""
            text = para_text(child)
            p = {
                "id": f"p{pid:04d}",
                "text": text,
                "style_id": style_id,
                "style_name": style_name,
                "direct_ppr": ppr_info(pPr),
                "runs": para_runs(child),
                "drawing_count": sum(1 for x in child.iter() if x.tag.split("}")[-1] in ("drawing", "pict")),
                "math_count": sum(1 for x in child.iter() if x.tag.split("}")[-1] in ("oMath", "oMathPara")),
                "footnote_ref": bool(_has(child, "footnoteReference")),
                "endnote_ref": bool(_has(child, "endnoteReference")),
                "comment_ref": bool(_has(child, "commentReference")),
                "bookmark_start": sum(1 for x in child.iter() if x.tag.split("}")[-1] == "bookmarkStart"),
                "hyperlink_count": sum(1 for x in child.iter() if x.tag.split("}")[-1] == "hyperlink"),
                "fields": extract_fields_in_para(child),
                "page_break": bool(_has(child, "br") and any(x.get(qn("w:type")) == "page" for x in child.iter()
                                                              if x.tag.split("}")[-1] == "br")),
            }
            model["paragraphs"].append(p)
        elif tag == "tbl":
            tid += 1
            tbl = {"id": f"t{tid:02d}", "rows": [], "style": "", "borders": None}
            tblPr = child.find(qn("w:tblPr"))
            if tblPr is not None:
                ts = tblPr.find(qn("w:tblStyle"))
                if ts is not None:
                    tbl["style"] = _attr(ts, "val") or ""
                bd = tblPr.find(qn("w:tblBorders"))
                if bd is not None:
                    tbl["borders"] = {b.tag.split("}")[-1]: (_attr(b, "val"), _attr(b, "sz"))
                                      for b in list(bd)}
            for tr in child.findall(qn("w:tr")):
                row = []
                for tc in tr.findall(qn("w:tc")):
                    cell_paras = [para_text(p) for p in tc.findall(qn("w:p"))]
                    row.append(" ".join(x for x in cell_paras if x))
                tbl["rows"].append(row)
            tbl["cols"] = max((len(r) for r in tbl["rows"]), default=0)
            model["tables"].append(tbl)
        elif tag == "sectPr":
            model["other_blocks"].append({"kind": "sectPr"})
        elif tag in ("sdt", "sdtContent"):
            model["other_blocks"].append({"kind": "sdt", "text": para_text(child)[:500]})
    guess_roles(model["paragraphs"])
    # counts
    texts = [p["text"] for p in model["paragraphs"] if p["text"]]
    model["counts"] = {
        "paragraphs": len(model["paragraphs"]),
        "nonempty_paragraphs": len(texts),
        "tables": len(model["tables"]),
        "table_cells": sum(len(r) for t in model["tables"] for r in t["rows"]),
        "images": sum(p["drawing_count"] for p in model["paragraphs"]) + sum(1 for _ in parts.get("media", [])),
        "equations": sum(p["math_count"] for p in model["paragraphs"]),
        "footnotes": len(_part_texts(parts.get("footnotes_xml", ""))),
        "endnotes": len(_part_texts(parts.get("endnotes_xml", ""))),
        "comments": len(re.findall(r"<w:comment\b", parts.get("comments_xml", "") or "")),
        "bookmarks": sum(p["bookmark_start"] for p in model["paragraphs"]),
        "hyperlinks": sum(p["hyperlink_count"] for p in model["paragraphs"]),
        "field_paragraphs": sum(1 for p in model["paragraphs"] if p["fields"]),
        "has_update_fields": "updateFields" in (parts.get("settings_xml") or ""),
        "section_breaks": sum(1 for p in model["paragraphs"] if p["direct_ppr"].get("has_sectPr")),
    }
    if with_styles:
        model["styles"] = {s.style_id: style_info(s) for s in doc.styles
                           if str(s.type).split()[0] in ("PARAGRAPH", "CHARACTER", "TABLE")}
    return model


def model_dump(model):
    lines = [f"# {model['name']} — document model", ""]
    lines.append("## Sections")
    for s in model["sections"]:
        lines.append(f"- §{s['index']}: page {s.get('page_width_cm')}×{s.get('page_height_cm')} cm "
                     f"({s.get('orientation')}), margins T{s.get('margin_top_cm')}/B{s.get('margin_bottom_cm')}/"
                     f"L{s.get('margin_left_cm')}/R{s.get('margin_right_cm')} cm, cols={s.get('columns', 1)}, "
                     f"header={s.get('header_text')!r}, footer={s.get('footer_text')!r}")
    lines.append("")
    lines.append("## Paragraphs (role | style | id | text)")
    for p in model["paragraphs"]:
        extra = []
        if p.get("drawing_count"):
            extra.append(f"[image×{p['drawing_count']}]")
        if p.get("math_count"):
            extra.append(f"[math×{p['math_count']}]")
        if p.get("fields"):
            extra.append(f"[fields: {', '.join(p['fields'])[:80]}]")
        if p.get("caption_kind"):
            extra.append(f"[caption:{p['caption_kind']}]")
        lines.append(f"- {p['role_guess']:12s} | {p['style_name'] or '-':20s} | {p['id']} | "
                     f"{p['text'][:220]}{' …' if len(p['text']) > 220 else ''} {' '.join(extra)}")
    lines.append("")
    lines.append("## Tables")
    for t in model["tables"]:
        lines.append(f"- {t['id']}: {len(t['rows'])}×{t['cols']} style={t['style']!r} borders={t.get('borders')}")
        for r in t["rows"][:3]:
            lines.append("    " + " | ".join(c[:40] for c in r))
    lines.append("")
    lines.append("## Counts: " + json_safe(model["counts"]))
    return "\n".join(lines)


def json_safe(obj):
    import json
    return json.dumps(obj, ensure_ascii=False)


def normalise_text(s):
    return re.sub(r"\s+", " ", (s or "").replace("\u00a0", " ")).strip()


def text_inventory(model):
    """All text units (paragraphs + table cells) for fidelity checks."""
    units = []
    for p in model["paragraphs"]:
        t = normalise_text(p["text"])
        if t:
            units.append({"kind": "p", "id": p["id"], "text": t, "role": p.get("role_guess"),
                          "style_id": p.get("style_id")})
    for t in model["tables"]:
        for ri, row in enumerate(t["rows"]):
            for ci, cell in enumerate(row):
                ct = normalise_text(cell)
                if ct:
                    units.append({"kind": "cell", "id": f"{t['id']}:r{ri}c{ci}", "text": ct})
    return units
