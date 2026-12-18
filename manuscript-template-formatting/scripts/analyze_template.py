#!/usr/bin/env python3
"""Extract checkable format specs from the target template.

Usage: python3 analyze_template.py --work /app/work --file /input/template.docx

docx template (primary): page size/margins/columns, headers/footers, style
definitions (Normal, Heading 1..4, Title, Subtitle, Caption, Table/Figure
Caption, Reference/Bibliography, Footnote, TOC), caption placement inferred from
the template's own examples, table borders (three-line detection), TOC field and
required fonts.

PDF/TXT/MD template (fallback): regex extraction of format rules into
`normalized` with confidence, items marked check=manual where uncertain.

Writes <work>/template_spec.json and <work>/template_model.json (docx).
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from docxlib import (  # noqa: E402
    CAPTION_FIGURE_RE, CAPTION_RE, CAPTION_TABLE_RE, extract_model, model_dump, normalise_text,
)
from skilllib import extract_pdf_pages, read_text, sha256_file, truncate, write_json  # noqa: E402


def find_font_files():
    files = []
    for d in ("/usr/share/fonts", "/usr/local/share/fonts", "/Library/Fonts", "/System/Library/Fonts",
              str(Path.home() / ".fonts"), str(Path.home() / "Library/Fonts"),
              "/usr/share/libreoffice/share/fonts"):
        p = Path(d)
        if p.is_dir():
            for ext in ("*.ttf", "*.otf", "*.ttc"):
                for f in p.rglob(ext):
                    files.append(str(f))
    try:
        r = subprocess.run(["fc-list", ":", "file", "family"], capture_output=True, text=True, timeout=20)
        if r.returncode == 0:
            for line in r.stdout.splitlines():
                if ":" in line:
                    files.append(line.split(":")[0].strip())
    except Exception:
        pass
    return files


def font_available(name, font_files):
    if not name:
        return None
    norm = re.sub(r"[^a-z0-9]+", "", name.lower())
    if not norm:
        return None
    for f in font_files:
        base = re.sub(r"[^a-z0-9]+", "", Path(f).stem.lower())
        if norm in base or base in norm and len(base) > 4:
            return True
    return False


def role_style(styl, role):
    """Find the best style_id for a role from a {sid: info} dict."""
    cands = []
    for sid, s in styl.items():
        if s.get("type") != "PARAGRAPH":
            continue
        nm = (s.get("name") or "").lower()
        sidl = sid.lower()
        key = f"{nm} {sidl}"
        score = 0
        if role == "normal":
            if nm in ("normal", "正文", "body text", "first paragraph"):
                score = 5 if nm == "normal" else 3
        elif role.startswith("heading"):
            lvl = role.split(":")[1] if ":" in role else role.replace("heading", "")
            m = re.search(r"heading\s*(\d)|标题\s*(\d)|heading(\d)", key)
            if m and next(g for g in m.groups() if g) == lvl:
                score = 8
            elif sidl in (f"heading{lvl}", f"heading {lvl}"):
                score = 7
        elif role == "title":
            if nm in ("title", "标题") or sidl == "title":
                score = 8
        elif role == "subtitle":
            if "subtitle" in nm or "副标题" in nm:
                score = 8
        elif role == "caption":
            if nm in ("caption", "题注") or sidl == "caption":
                score = 8
        elif role == "table_caption":
            if "caption" in nm and "table" in nm or ("表" in nm and "题注" in nm) or "tablecaption" in sidl:
                score = 9
        elif role == "figure_caption":
            if "caption" in nm and ("figure" in nm or "fig" in nm) or ("图" in nm and "题注" in nm) or "figurecaption" in sidl:
                score = 9
        elif role == "reference":
            if any(k in nm for k in ("bibliograph", "reference", "参考文献")) or \
                    any(k in sidl for k in ("bibliograph", "reference", "bib")):
                score = 8
        elif role == "footnote":
            if "footnote" in nm or "脚注" in nm:
                score = 8
        elif role == "toc":
            if "toc" in sidl or nm.startswith("toc") or "目录" in nm:
                score = 7
        elif role == "heading_style_for_toc":
            pass
        if score:
            cands.append((score, sid))
    cands.sort(key=lambda x: (-x[0], x[1]))
    return cands[0][1] if cands else ""


def analyze_docx_template(path: Path):
    model = extract_model(path)
    styles = model.get("styles", {})
    spec = {
        "file": str(path), "name": path.name, "sha256": sha256_file(path)[:16], "route": "docx",
        "sections": model["sections"],
        "page": {
            "size_cm": None, "margins_cm": None, "columns": 1, "column_space_cm": None,
            "orientation": "portrait", "different_first_page": False,
        },
        "styles": {},
        "role_styles": {},
        "doc_defaults": model.get("doc_defaults", {}),
        "sample_paragraphs": [],
        "captions": {"table": {"position": "unknown", "style": "", "samples": []},
                     "figure": {"position": "unknown", "style": "", "samples": []}},
        "tables": [{"style": t.get("style"), "borders": t.get("borders"), "rows": len(t["rows"]),
                    "cols": t["cols"]} for t in model["tables"]],
        "headers": [], "footers": [],
        "toc": {"has_toc_field": False, "sample": "", "heading_style": ""},
        "fonts_required": [], "fonts_available": {},
        "items": [], "warnings": [],
        "section_count": len(model["sections"]),
    }
    if model["sections"]:
        s0 = model["sections"][0]
        spec["page"] = {
            "size_cm": {"width": s0.get("page_width_cm"), "height": s0.get("page_height_cm")},
            "margins_cm": {"top": s0.get("margin_top_cm"), "bottom": s0.get("margin_bottom_cm"),
                           "left": s0.get("margin_left_cm"), "right": s0.get("margin_right_cm")},
            "columns": s0.get("columns", 1), "column_space_cm": s0.get("column_space_cm"),
            "orientation": s0.get("orientation"),
            "different_first_page": s0.get("different_first_page", False),
        }
        for s in model["sections"]:
            if s.get("header_text"):
                spec["headers"].append({"text": s["header_text"], "section": s["index"],
                                        "has_page_field": s.get("header_xml_has_page_field", False)})
            if s.get("footer_text"):
                spec["footers"].append({"text": s["footer_text"], "section": s["index"],
                                        "has_page_field": s.get("footer_xml_has_page_field", False)})
    # role styles
    roles = {}
    for role in ("normal", "title", "subtitle", "heading1", "heading2", "heading3", "heading4",
                 "caption", "table_caption", "figure_caption", "reference", "footnote", "toc"):
        sid = role_style(styles, role)
        if sid:
            roles[role] = sid
    # fall back: style of the most common body paragraph in the template
    if "normal" not in roles:
        counts = {}
        for p in model["paragraphs"]:
            if p.get("style_id"):
                counts[p["style_id"]] = counts.get(p["style_id"], 0) + 1
        if counts:
            roles["normal"] = max(counts.items(), key=lambda x: x[1])[0]
    # caption styles fallback to caption
    if "caption" in roles:
        roles.setdefault("table_caption", roles["caption"])
        roles.setdefault("figure_caption", roles["caption"])
    spec["role_styles"] = roles
    for role, sid in roles.items():
        if sid in styles:
            spec["styles"][sid] = styles[sid]
    # also include all heading styles & any style whose name hints caption/reference
    for sid, s in styles.items():
        nm = (s.get("name") or "").lower()
        if s.get("type") == "PARAGRAPH" and any(k in nm for k in ("heading", "标题", "caption", "题注", "title",
                                                                   "bibliograph", "reference", "normal", "body")):
            spec["styles"].setdefault(sid, s)
    # sample paragraphs
    for p in model["paragraphs"][:60]:
        if p["text"]:
            spec["sample_paragraphs"].append({"id": p["id"], "role": p.get("role_guess"),
                                              "style_name": p.get("style_name"), "style_id": p.get("style_id"),
                                              "text": truncate(p["text"], 180)})
    # caption placement + style samples, TOC, table borders
    body = model["paragraphs"]
    seq = []
    for p in body:
        seq.append(("p", p))
    # rebuild body order for adjacency (paragraphs and tables interleaved) by re-walking the docx
    from docx import Document  # type: ignore
    from docx.oxml.ns import qn  # type: ignore
    doc = Document(str(path))
    order = []
    for child in list(doc.element.body):
        tag = child.tag.split("}")[-1]
        if tag == "p":
            txt = "".join(t.text or "" for t in child.iter() if t.tag.split("}")[-1] == "t").strip()
            drawing = any(x.tag.split("}")[-1] in ("drawing", "pict") for x in child.iter())
            style = ""
            pPr = child.find(qn("w:pPr"))
            if pPr is not None:
                ps = pPr.find(qn("w:pStyle"))
                if ps is not None:
                    style = ps.get(qn("w:val")) or ""
            order.append({"kind": "p", "text": txt, "style_id": style, "drawing": drawing,
                          "fields": _fields(child)})
        elif tag == "tbl":
            order.append({"kind": "tbl"})
    for i, el in enumerate(order):
        if el["kind"] == "p":
            if el["fields"] and any("TOC" in f.upper() for f in el["fields"]):
                spec["toc"]["has_toc_field"] = True
                spec["toc"]["sample"] = truncate(el["text"], 120)
            if CAPTION_RE.match(el["text"]) and len(el["text"]) < 400:
                kind = "table" if CAPTION_TABLE_RE.match(el["text"]) else (
                    "figure" if CAPTION_FIGURE_RE.match(el["text"]) else "other")
                prev_kind = order[i - 1]["kind"] if i > 0 else None
                next_kind = order[i + 1]["kind"] if i + 1 < len(order) else None
                if kind in ("table", "figure"):
                    pos = "above" if next_kind in ("tbl", "p") and (
                        next_kind == "tbl" or (i + 1 < len(order) and order[i + 1].get("drawing"))) else (
                        "below" if prev_kind in ("tbl", "p") and (
                            prev_kind == "tbl" or (i > 0 and order[i - 1].get("drawing"))) else "unknown")
                    if kind == "table" and next_kind == "tbl":
                        pos = "above"
                    if kind == "table" and prev_kind == "tbl":
                        pos = "below"
                    if kind == "figure" and next_kind == "p" and order[i + 1].get("drawing"):
                        pos = "above"
                    if kind == "figure" and prev_kind == "p" and order[i - 1].get("drawing"):
                        pos = "below"
                    spec["captions"][kind]["samples"].append({"text": truncate(el["text"], 120),
                                                              "style_id": el["style_id"], "position": pos})
                    if pos != "unknown" and spec["captions"][kind]["position"] == "unknown":
                        spec["captions"][kind]["position"] = pos
                    if el["style_id"] and not spec["captions"][kind]["style"]:
                        spec["captions"][kind]["style"] = el["style_id"]
    # fallback caption position conventions when template has no examples
    for kind, default in (("table", "above"), ("figure", "below")):
        if spec["captions"][kind]["position"] == "unknown":
            spec["captions"][kind]["position"] = default
            spec["captions"][kind]["inferred"] = True
        if not spec["captions"][kind]["style"]:
            spec["captions"][kind]["style"] = roles.get(f"{kind}_caption") or roles.get("caption", "")
    # three-line table detection from template tables
    border_samples = [t.get("borders") for t in model["tables"] if t.get("borders")]
    spec["table_borders"] = border_samples[0] if border_samples else None
    spec["table_style"] = next((t.get("style") for t in model["tables"] if t.get("style")), "") or \
        next((sid for sid, s in styles.items() if s.get("type") == "TABLE" and s.get("name") == "Table Grid"), "")
    # fonts
    fonts = set()
    for s in styles.values():
        for k in ("font_ascii", "font_eastasia"):
            if s.get(k):
                fonts.add(s[k])
    for k in ("font_ascii", "font_eastasia"):
        v = (model.get("doc_defaults", {}).get("rPr") or {}).get(k)
        if v:
            fonts.add(v)
    spec["fonts_required"] = sorted(fonts)
    font_files = find_font_files()
    for f in sorted(fonts):
        spec["fonts_available"][f] = font_available(f, font_files)
    # ---- spec items ----
    items = []

    def add(iid, aspect, expected, check, locator, notes=""):
        items.append({"id": iid, "aspect": aspect, "expected": expected, "check": check,
                      "locator": locator, "notes": notes})

    s0 = model["sections"][0] if model["sections"] else {}
    add("page.size", "page", {"width_cm": s0.get("page_width_cm"), "height_cm": s0.get("page_height_cm"),
                              "orientation": s0.get("orientation")}, "page_size", "sectPr/pgSz")
    add("page.margins", "page", {"top_cm": s0.get("margin_top_cm"), "bottom_cm": s0.get("margin_bottom_cm"),
                                 "left_cm": s0.get("margin_left_cm"), "right_cm": s0.get("margin_right_cm")},
        "page_margins", "sectPr/pgMar")
    add("page.columns", "page", {"columns": s0.get("columns", 1), "space_cm": s0.get("column_space_cm")},
        "page_columns", "sectPr/cols")
    if roles.get("normal"):
        sid = roles["normal"]
        st = styles.get(sid, {})
        for attr, aspect in (("font_ascii", "font"), ("font_eastasia", "font_eastasia"), ("size_pt", "size"),
                             ("bold", "bold"), ("italic", "italic"), ("color", "color"),
                             ("line_spacing_multiple", "line_spacing"), ("line_spacing_pt", "line_spacing_pt"),
                             ("space_before_pt", "space_before"), ("space_after_pt", "space_after"),
                             ("first_line_indent_cm", "first_line_indent"), ("align", "alignment")):
            if st.get(attr) is not None:
                add(f"style.{sid}.{aspect}", f"style:{attr}", st[attr], "style_attr", f"styles.xml:{sid}/{attr}")
    for lvl in (1, 2, 3, 4):
        sid = roles.get(f"heading{lvl}")
        if not sid:
            continue
        st = styles.get(sid, {})
        for attr, aspect in (("font_ascii", "font"), ("font_eastasia", "font_eastasia"), ("size_pt", "size"),
                             ("bold", "bold"), ("italic", "italic"), ("color", "color"),
                             ("space_before_pt", "space_before"), ("space_after_pt", "space_after"),
                             ("line_spacing_multiple", "line_spacing"), ("keep_with_next", "keep_with_next"),
                             ("outline_level", "outline_level")):
            if st.get(attr) is not None:
                add(f"style.{sid}.{aspect}", f"style:{attr}", st[attr], "style_attr", f"styles.xml:{sid}/{attr}")
        add(f"heading.level{lvl}.style", "heading_mapping", sid, "heading_style_exists", f"styles.xml:{sid}")
    for role in ("title", "subtitle", "reference", "caption"):
        sid = roles.get(role)
        if not sid:
            continue
        st = styles.get(sid, {})
        for attr, aspect in (("font_ascii", "font"), ("font_eastasia", "font_eastasia"), ("size_pt", "size"),
                             ("bold", "bold"), ("italic", "italic"), ("align", "alignment"),
                             ("line_spacing_multiple", "line_spacing"), ("first_line_indent_cm", "first_line_indent"),
                             ("hanging_indent_cm", "hanging_indent"), ("left_indent_cm", "left_indent")):
            if st.get(attr) is not None:
                add(f"style.{sid}.{aspect}", f"style:{attr}", st[attr], "style_attr", f"styles.xml:{sid}/{attr}")
        add(f"role.{role}.style", "role_mapping", sid, "role_style_exists", f"styles.xml:{sid}")
    for kind in ("table", "figure"):
        c = spec["captions"][kind]
        add(f"caption.{kind}.position", "caption_position", c["position"], "caption_position",
            "template sample paragraphs", "inferred" if c.get("inferred") else "from template examples")
        if c.get("style"):
            add(f"caption.{kind}.style", "caption_style", c["style"], "caption_style", f"styles.xml:{c['style']}")
    if spec.get("table_style"):
        add("table.style", "table", spec["table_style"], "table_style", "tables in template")
    if border_samples:
        add("table.borders", "table", border_samples[0], "table_borders", "tblPr/tblBorders")
    if spec["headers"]:
        add("header.text", "header", spec["headers"][0]["text"], "header_text", "header*.xml")
    if spec["footers"]:
        add("footer.text", "footer", spec["footers"][0]["text"], "footer_text", "footer*.xml")
    if any(s.get("footer_xml_has_page_field") for s in model["sections"]):
        add("footer.page_field", "footer", True, "footer_page_field", "footer*.xml")
    if spec["toc"]["has_toc_field"]:
        add("toc.field", "toc", True, "toc_field", "template TOC field")
    if spec["section_count"] > 1:
        spec["warnings"].append(f"template has {spec['section_count']} sections; the output uses the body "
                                f"(last) section properties; cover-page section is not replicated")
    spec["items"] = items
    return spec, model


# --------------------------------------------------------------------------- #
# text/PDF template fallback
# --------------------------------------------------------------------------- #
def analyze_text_template(path: Path):
    text = ""
    if path.suffix.lower() == ".pdf":
        pages, route, errs = extract_pdf_pages(path)
        text = "\n".join(pages)
    else:
        text = read_text(path)
    norm = {}
    items = []

    def find(patterns, key, conv=None, locator="text"):
        for pat in patterns:
            m = re.search(pat, text, re.I)
            if m:
                val = m.group(1)
                try:
                    val = conv(val) if conv else val
                except Exception:
                    pass
                norm[key] = val
                items.append({"id": key, "aspect": key, "expected": val, "check": "manual", "locator": locator,
                              "notes": f"pattern: {pat}"})
                return val
        return None

    find([r"(?:font|字体)[^.\n]{0,40}?([A-Z][A-Za-z ]{2,40}(?:Serif|Sans|Roman|Mono))"], "normal_font")
    find([r"(?:font size|正文字号|字号)[^.\n]{0,30}?(\d+(?:\.\d+)?)\s*(?:pt|磅)"], "normal_size_pt", float)
    find([r"(\d+(?:\.\d+)?)\s*(?:倍行距|line[- ]spacing[^.\n]{0,20}?(\d+(?:\.\d+)?))"], "line_spacing", float)
    find([r"(?:margin|边距)[^.\n]{0,40}?(\d+(?:\.\d+)?)\s*cm"], "margin_cm", float)
    find([r"(two[- ]column|双栏|两栏)", ], "columns", lambda v: 2 if "two" in v.lower() or "双" in v or "两" in v else 1)
    find([r"(A4|Letter|B5)"], "page_size", lambda v: v.upper())
    spec = {
        "file": str(path), "name": path.name, "sha256": sha256_file(path)[:16], "route": "text",
        "sections": [], "page": {"size_cm": None, "margins_cm": None, "columns": norm.get("columns", 1)},
        "styles": {}, "role_styles": {}, "doc_defaults": {}, "sample_paragraphs": [],
        "captions": {"table": {"position": "above", "style": "", "samples": [], "inferred": True},
                     "figure": {"position": "below", "style": "", "samples": [], "inferred": True}},
        "tables": [], "headers": [], "footers": [], "toc": {"has_toc_field": False, "sample": ""},
        "fonts_required": [norm["normal_font"]] if norm.get("normal_font") else [], "fonts_available": {},
        "items": items, "warnings": ["template is not a .docx: only regex-extracted rules are available; "
                                     "style-level checks are manual"], "normalized": norm,
        "text_excerpt": truncate(text, 3000),
    }
    font_files = find_font_files()
    for f in spec["fonts_required"]:
        spec["fonts_available"][f] = font_available(f, font_files)
    return spec, None


def _fields(p_el):
    out = []
    for el in p_el.iter():
        tag = el.tag.split("}")[-1]
        if tag == "instrText" and el.text:
            out.append(el.text.strip())
        elif tag == "fldSimple":
            v = el.get(qn("w:instr"))
            if v:
                out.append(v.strip())
    return out


from docx.oxml.ns import qn  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--file", required=True)
    args = ap.parse_args()
    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    path = Path(args.file)
    if not path.exists():
        print("MISSING template:", path)
        return 1
    if path.suffix.lower() in (".docx", ".dotx"):
        spec, model = analyze_docx_template(path)
        write_json(work / "template_model.json", model)
        (work / "template_model.txt").write_text(model_dump(model), encoding="utf-8")
    else:
        spec, model = analyze_text_template(path)
    write_json(work / "template_spec.json", spec)
    print(f"TEMPLATE: {path.name} | route={spec['route']} | sections={spec.get('section_count', 0)} | "
          f"items={len(spec['items'])}")
    p = spec.get("page", {})
    print("PAGE:", p.get("size_cm"), "margins", p.get("margins_cm"), "cols", p.get("columns"))
    print("ROLE_STYLES:", spec.get("role_styles"))
    print("CAPTIONS:", {k: {"pos": v.get("position"), "style": v.get("style"), "inferred": v.get("inferred", False)}
                        for k, v in spec.get("captions", {}).items()})
    print("TABLE_STYLE:", spec.get("table_style"), "| BORDERS:", bool(spec.get("table_borders")))
    print("HEADERS:", [h["text"] for h in spec.get("headers", [])][:2], "| FOOTERS:", [f["text"] for f in spec.get("footers", [])][:2])
    print("TOC_FIELD:", spec.get("toc", {}).get("has_toc_field"))
    print("FONTS:", spec.get("fonts_required"), "available:", spec.get("fonts_available"))
    if spec.get("warnings"):
        print("WARNINGS:", spec["warnings"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
