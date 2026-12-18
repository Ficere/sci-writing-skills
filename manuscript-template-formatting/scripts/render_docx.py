#!/usr/bin/env python3
"""Render the formatted manuscript to inspection previews.

Route priority: LibreOffice -> PDF -> PNG (pdftoppm/PyMuPDF); else Pillow page
preview laid out from the template's page size/margins and the output styles
(approximate, not pixel-exact Word layout); always also writes an HTML preview.
Reports page count, per-page images, fonts and any warnings in
<work>/render_report.json.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from docxlib import extract_model, normalise_text  # noqa: E402
from skilllib import read_json, write_json  # noqa: E402


FONT_PREFS_SERIF = ["times new roman.ttf", "dejavuserif.ttf", "liberationserif-regular.ttf", "georgia.ttf",
                    "dejavusans.ttf", "liberationsans-regular.ttf", "arial.ttf", "arial unicode.ttf"]
FONT_PREFS_CJK = ["arial unicode.ttf", "notosanscjk-regular.ttc", "notosanscjk", "sourcehansans", "songti.ttc",
                  "stheiti medium.ttc", "simsun.ttc", "simhei.ttf", "msyh.ttc"]


def _font_rank(path, prefs):
    low = Path(path).name.lower()
    for i, pref in enumerate(prefs):
        if low == pref or (pref in low and not any(x in low for x in ("bold", "italic", "rounded", "fp", "light"))):
            return i
    return 99


def find_font(env, cjk=False, serif=False):
    fonts = env.get("fonts", {}) if env else {}
    cands = list(fonts.get("cjk", [])) if cjk else []
    if serif:
        cands += fonts.get("serif", [])
    cands += fonts.get("sans", []) + fonts.get("serif", []) + fonts.get("cjk", [])
    cands = [c for c in dict.fromkeys(cands) if c and Path(c).exists()]
    prefs = FONT_PREFS_CJK if cjk else FONT_PREFS_SERIF
    cands.sort(key=lambda c: _font_rank(c, prefs))
    return cands[0] if cands and _font_rank(cands[0], prefs) < 99 else None


def role_typography(model, spec):
    """Return {role: {size_pt, bold, italic, align, font_ascii, font_eastasia}} from output styles."""
    styles = model.get("styles", {})
    dd = (model.get("doc_defaults") or {}).get("rPr") or {}
    role_styles = spec.get("role_styles", {}) or {}

    def eff(sid):
        chain = []
        seen = set()
        cur = sid
        while cur and cur in styles and cur not in seen:
            seen.add(cur)
            chain.append(styles[cur])
            cur = styles[cur].get("based_on")
        out = dict(dd)
        for st in reversed(chain):
            out.update({k: v for k, v in st.items() if k not in ("based_on", "name", "id", "type", "builtin", "hidden",
                                                                   "resolved_style", "direct_keys", "next")})
        return out

    out = {}
    for role, sid in role_styles.items():
        out[role] = eff(sid) if sid else {}
    # fallback normal
    if "normal" not in out and styles:
        out["normal"] = eff(role_styles.get("normal", "Normal"))
    return out


def pillow_preview(out_path, model, spec, env, preview_dir, scale=1.35):
    from PIL import Image, ImageDraw, ImageFont  # type: ignore

    page = spec.get("page", {})
    w_cm = (page.get("size_cm") or {}).get("width") or 21.0
    h_cm = (page.get("size_cm") or {}).get("height") or 29.7
    margins = page.get("margins_cm") or {}
    mt = margins.get("top") or 2.5
    mb = margins.get("bottom") or 2.5
    ml = margins.get("left") or 2.5
    mr = margins.get("right") or 2.5
    dpi = 96 * scale
    px_cm = dpi / 2.54
    W, H = int(w_cm * px_cm), int(h_cm * px_cm)
    left, top = int(ml * px_cm), int(mt * px_cm)
    right, bottom = W - int(mr * px_cm), H - int(mb * px_cm)
    content_w = right - left
    fonts = {}
    cjk_font = find_font(env, cjk=True)
    latin_font = find_font(env, serif=True) or find_font(env)
    typo = role_typography(model, spec)

    def get_font(px, bold=False, cjk=False):
        key = (int(px), bold, cjk)
        if key in fonts:
            return fonts[key]
        path = (cjk_font if cjk else None) or latin_font
        if path:
            try:
                f = ImageFont.truetype(path, max(6, int(px)))
                fonts[key] = f
                return f
            except Exception:
                pass
        f = ImageFont.load_default()
        fonts[key] = f
        return f

    images = []
    page_no = 1
    img = Image.new("RGB", (W, H), (255, 255, 255))
    dr = ImageDraw.Draw(img)

    def new_page():
        nonlocal img, dr, page_no
        out = preview_dir / f"page-{page_no:02d}.png"
        img.save(out)
        images.append({"page": page_no, "file": str(out)})
        page_no += 1
        img = Image.new("RGB", (W, H), (255, 255, 255))
        dr = ImageDraw.Draw(img)

    y = top

    def draw_para(p):
        nonlocal y
        text = p.get("text") or ""
        if not text.strip():
            y += int(10 * scale)
            return
        role = p.get("role_guess") or "body"
        st = {}
        if role.startswith("heading"):
            st = typo.get("heading" + role.split(":")[1], {}) or typo.get("heading1", {})
        elif role == "caption":
            st = typo.get("caption", {}) or typo.get("table_caption", {}) or typo.get("figure_caption", {})
        elif role in ("title", "subtitle", "reference"):
            st = typo.get(role, {}) or typo.get("normal", {})
        else:
            st = typo.get("normal", {})
        size_pt = st.get("size_pt") or (14 if role == "title" else 12 if role.startswith("heading") else 11)
        bold = st.get("bold") if st.get("bold") is not None else (role.startswith("heading") or role == "title")
        italic = bool(st.get("italic"))
        px = size_pt * dpi / 72.0
        has_cjk = any(ord(c) > 0x2E80 for c in text)
        f = get_font(px, bold=bool(bold), cjk=has_cjk)
        align = st.get("align") or ("center" if role == "title" else "justify" if role == "body" else "left")
        line_h = int(px * 1.32)
        # account for line spacing multiple if smaller/larger
        ls = st.get("line_spacing_multiple")
        if ls:
            line_h = int(px * 1.2 * float(ls) + 2)
        # wrap
        tokens = re.findall(r"[\u4e00-\u9fff]|[^\s\u4e00-\u9fff]+|\s+", text)
        lines, cur = [], ""
        for tk in tokens:
            trial = cur + tk
            try:
                tw = dr.textlength(trial, font=f)
            except Exception:
                tw = len(trial) * px * 0.55
            if tw > content_w - 6 and cur:
                lines.append(cur)
                cur = tk
            else:
                cur = trial
        if cur:
            lines.append(cur)
        max_lines = 400
        for ln in lines[:max_lines]:
            if y + line_h > bottom:
                new_page()
                y = top
            try:
                tw = dr.textlength(ln, font=f)
            except Exception:
                tw = len(ln) * px * 0.55
            if align == "center":
                x = left + max(0, int((content_w - tw) / 2))
            elif align == "right":
                x = right - tw
            else:
                x = left + 4
            dr.text((x, y), ln, fill=(20, 20, 20), font=f)
            y += line_h
        y += int(4 * scale)

    def draw_table(t):
        nonlocal y
        rows = t.get("rows") or []
        if not rows:
            return
        ncol = max(len(r) for r in rows)
        row_h = int(20 * scale)
        tot_h = row_h * len(rows)
        if y + tot_h > bottom:
            new_page()
            y = top
        cw = content_w // max(1, ncol)
        f = get_font(10 * scale * 96 / 72, cjk=False)
        borders = t.get("borders") or {}
        inside_v = (borders.get("insideV") or [None])[0] if isinstance(borders, dict) else None
        three_line = inside_v in ("nil", "none")
        for ri, row in enumerate(rows):
            for ci in range(ncol):
                txt = row[ci] if ci < len(row) else ""
                x0, y0 = left + ci * cw, y + ri * row_h
                if not three_line:
                    dr.rectangle([x0, y0, x0 + cw, y0 + row_h], outline=(170, 170, 170), width=1)
                try:
                    dr.text((x0 + 3, y0 + 3), txt[:30], fill=(20, 20, 20), font=f)
                except Exception:
                    pass
            if ri == 0:
                dr.line([left, y + row_h, left + cw * ncol, y + row_h], fill=(20, 20, 20), width=1)
        dr.line([left, y, left + cw * ncol, y], fill=(20, 20, 20), width=2)
        dr.line([left, y + tot_h, left + cw * ncol, y + tot_h], fill=(20, 20, 20), width=2)
        y += tot_h + int(8 * scale)

    # walk body order
    from docx import Document  # type: ignore
    doc = Document(str(out_path))
    seq = []
    pi = ti = -1
    for child in list(doc.element.body):
        tag = child.tag.split("}")[-1]
        if tag == "p":
            pi += 1
            if pi < len(model["paragraphs"]):
                seq.append(("p", model["paragraphs"][pi]))
        elif tag == "tbl":
            ti += 1
            if ti < len(model["tables"]):
                seq.append(("tbl", model["tables"][ti]))
    for kind, obj in seq:
        if kind == "p":
            if obj.get("drawing_count"):
                if y + int(100 * scale) > bottom:
                    new_page()
                    y = top
                dr.rectangle([left + 10, y, right - 10, y + int(90 * scale)], outline=(120, 120, 120), width=1)
                dr.text((left + 16, y + 8), "[image]", fill=(120, 120, 120), font=get_font(11 * scale))
                y += int(100 * scale)
            draw_para(obj)
        else:
            draw_table(obj)
    # save last page
    out = preview_dir / f"page-{page_no:02d}.png"
    img.save(out)
    images.append({"page": page_no, "file": str(out)})
    return images


def lo_render(docx, preview_dir, env):
    soffice = env.get("tools", {}).get("soffice") or env.get("tools", {}).get("libreoffice")
    if not soffice:
        return None
    pdf = None
    try:
        r = subprocess.run([soffice, "--headless", "--convert-to", "pdf", "--outdir", str(preview_dir), str(docx)],
                           capture_output=True, timeout=300)
        cand = Path(preview_dir) / (Path(docx).stem + ".pdf")
        if r.returncode == 0 and cand.exists() and cand.stat().st_size > 0:
            pdf = cand
    except Exception as exc:  # noqa: BLE001
        return {"route": "libreoffice-failed", "errors": [f"{type(exc).__name__}: {exc}"], "images": [], "pdf": None}
    if not pdf:
        return {"route": "libreoffice-failed", "errors": ["no PDF produced"], "images": [], "pdf": None}
    images = []
    err = ""
    if shutil.which("pdftoppm"):
        try:
            subprocess.run(["pdftoppm", "-png", "-r", "100", str(pdf), str(Path(preview_dir) / "page")],
                           capture_output=True, timeout=300)
            for f in sorted(Path(preview_dir).glob("page-*.png")):
                images.append({"file": str(f)})
            return {"route": "libreoffice+pdftoppm", "images": images, "pdf": str(pdf), "errors": []}
        except Exception as exc:  # noqa: BLE001
            err = f"pdftoppm: {exc}"
    else:
        err = "pdftoppm not found"
    try:
        import fitz  # type: ignore
        doc = fitz.open(str(pdf))
        for i, page in enumerate(doc):
            p = Path(preview_dir) / f"page-{i+1:02d}.png"
            page.get_pixmap(dpi=100).save(str(p))
            images.append({"file": str(p)})
        return {"route": "libreoffice+pymupdf", "images": images, "pdf": str(pdf), "errors": []}
    except Exception as exc:  # noqa: BLE001
        err = (err + "; " if err else "") + f"pdf->png: {type(exc).__name__}: {exc}"
    return {"route": "libreoffice-pdf-only", "images": [], "pdf": str(pdf), "errors": [err]}


def html_preview(out_path, model, spec, preview_dir):
    typo = role_typography(model, spec)
    css = ["body{background:#eee;margin:0;padding:24px;font-family:serif}",
           ".page{background:#fff;max-width:820px;margin:0 auto 24px;padding:64px 72px;box-shadow:0 1px 4px #bbb}",
           "p{margin:0 0 .55em;line-height:1.45}",
           ".title{font-size:22pt;font-weight:bold;text-align:center;margin-bottom:.6em}",
           ".subtitle{text-align:center;font-size:12pt;margin-bottom:1.2em}",
           ".heading{font-weight:bold;font-size:14pt;margin-top:1.1em}",
           ".caption{font-size:10pt;text-align:center}",
           ".reference{font-size:10pt}",
           "table{border-collapse:collapse;width:100%;margin:.6em 0}",
           "td{border:1px solid #999;padding:4px 6px;font-size:10pt}",
           "tr:first-child td{border-top:2px solid #000}",
           "tr:last-child td{border-bottom:2px solid #000}",
           ".tight td{border-left:none;border-right:none}"]
    body = []
    for p in model["paragraphs"]:
        if not (p.get("text") or "").strip():
            continue
        role = p.get("role_guess") or "body"
        cls = "body"
        if role == "title":
            cls = "title"
        elif role == "subtitle":
            cls = "subtitle"
        elif role.startswith("heading"):
            cls = "heading"
        elif role == "caption":
            cls = "caption"
        elif role == "reference":
            cls = "reference"
        body.append(f'<p class="{cls}">{html.escape(p["text"])}</p>')
    for t in model["tables"]:
        rows = "".join("<tr>" + "".join(f"<td>{html.escape(c)}</td>" for c in r) + "</tr>" for r in t["rows"])
        body.append(f'<table class="tight">{rows}</table>')
    out = Path(preview_dir) / "preview.html"
    out.write_text("<!doctype html><meta charset='utf-8'><title>manuscript preview (HTML)</title>"
                   "<style>" + "".join(css) + "</style><h1 style='font:12px sans-serif;text-align:center;color:#888'>"
                   "HTML text preview — approximate, inspect the rendered PNG/PDF for layout</h1>"
                   "<div class='page'>" + "".join(body) + "</div>", encoding="utf-8")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--output", default="")
    ap.add_argument("--preview-dir", default="")
    args = ap.parse_args()
    work = Path(args.work)
    apply_rep = read_json(work / "apply_report.json", {}) or {}
    docx = Path(args.output) if args.output else Path(apply_rep.get("output", work / "formatted.docx"))
    preview_dir = Path(args.preview_dir) if args.preview_dir else work / "preview"
    preview_dir.mkdir(parents=True, exist_ok=True)
    spec = read_json(work / "template_spec.json", {}) or {}
    env = read_json(work / "env_report.json", {}) or {}
    report = {"ok": False, "output": str(docx), "route": None, "pdf": None, "images": [], "warnings": [],
              "errors": [], "html": None, "rendered_at": __import__("datetime").datetime.utcnow().isoformat() + "Z"}
    if not docx.exists():
        report["errors"].append(f"formatted docx not found: {docx}")
        write_json(work / "render_report.json", report)
        print("RENDER: FAIL no output docx")
        return 1
    model = extract_model(docx)
    try:
        hp = html_preview(docx, model, spec, preview_dir)
        report["html"] = str(hp)
    except Exception as exc:  # noqa: BLE001
        report["warnings"].append(f"html preview failed: {exc}")
    try:
        import PIL  # noqa: F401
        have_pil = True
    except Exception:
        have_pil = False
    low_images = []
    if have_pil:
        try:
            low_images = pillow_preview(docx, model, spec, env, preview_dir)
        except Exception as exc:  # noqa: BLE001
            report["warnings"].append(f"pillow preview failed: {type(exc).__name__}: {exc}")
    lo = lo_render(docx, preview_dir, env)
    if lo and lo.get("images"):
        report.update({"ok": True, "route": lo["route"], "pdf": lo.get("pdf"),
                       "images": [{"page": i + 1, "file": x["file"]} for i, x in enumerate(lo["images"])]})
        if lo.get("errors"):
            report["warnings"].extend(lo["errors"])
    elif lo and lo.get("pdf"):
        report.update({"ok": True, "route": lo["route"], "pdf": lo.get("pdf"),
                       "images": [{"page": x["page"], "file": x["file"]} for x in low_images]})
        report["note"] = ("LibreOffice produced a real PDF; PNGs are Pillow page previews (no PDF->PNG converter found).")
    elif low_images:
        report.update({"ok": True, "route": "pillow-page-preview",
                       "images": [{"page": x["page"], "file": x["file"]} for x in low_images]})
        report["note"] = ("LibreOffice not available: previews are laid out from the template's page size/margins and "
                          "output styles with Pillow. Approximate; inspect the DOCX in Word for exact line breaks.")
    else:
        report.update({"ok": False, "route": "html-only", "images": []})
        report["warnings"].append("no renderer available (LibreOffice/Pillow): only HTML preview written; "
                                  "export/render check is limited")
    report["page_count"] = max(1, len(report["images"]))
    write_json(work / "render_report.json", report)
    print(f"RENDER: {'PASS' if report['ok'] else 'PARTIAL'} route={report['route']} pages={report['page_count']}")
    if report.get("warnings"):
        print("WARNINGS:", report["warnings"][:5])
    return 0


if __name__ == "__main__":
    sys.exit(main())
