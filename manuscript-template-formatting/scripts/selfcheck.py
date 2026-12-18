#!/usr/bin/env python3
"""End-to-end selfcheck on a SYNTHETIC manuscript + template (not a hidden case).

Generates a template.docx (A4, 2.5/2.5/3.0/2.5 cm margins, Times New Roman 11pt
Normal 1.5 spacing, Heading 1-3, Title/Subtitle/Caption/Reference styles,
header, PAGE-field footer, table with three-line borders, figure caption below,
TOC field) and a manuscript.docx (plain styles, direct run formatting, table with
caption after, figure with caption before, inline equation, references) and runs:

  discover -> analyze_template -> extract_manuscript -> format_plan ->
  apply_template -> check_fidelity -> check_conformance -> render_docx ->
  assemble_outputs

Then negative tests: fidelity fails without the declared allowed edit, conformance
fails on a mutated output, assembly refuses a failed conformance, and the text/
PDF-template fallback route works.

Usage: python3 selfcheck.py --work /tmp/fmt-selfcheck
"""
from __future__ import annotations

import argparse
import copy
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from skilllib import read_json, write_json  # noqa: E402

PY = sys.executable
CHECKS = {"pass": 0, "fail": []}


def check(cond, msg):
    if cond:
        CHECKS["pass"] += 1
        print(f"  PASS {msg}")
    else:
        CHECKS["fail"].append(msg)
        print(f"  FAIL {msg}")


def run(script, *args, expect=None, cwd=None):
    cmd = [PY, str(HERE / script), *[str(a) for a in args]]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    out = (r.stdout or "") + (r.stderr or "")
    if expect is not None and r.returncode != expect:
        print(f"UNEXPECTED EXIT {r.returncode} (expected {expect}) for {script} {' '.join(map(str, args))}")
        print(out[-5000:])
    return r, out


def set_eastasia(style, font):
    from docx.oxml.ns import qn  # type: ignore
    rPr = style.element.get_or_add_rPr()
    rf = rPr.find(qn("w:rFonts"))
    if rf is None:
        from docx.oxml import OxmlElement  # type: ignore
        rf = OxmlElement("w:rFonts")
        rPr.insert(0, rf)
    rf.set(qn("w:eastAsia"), font)
    rf.set(qn("w:ascii"), font)
    rf.set(qn("w:hAnsi"), font)


def add_page_field(paragraph):
    from docx.oxml import OxmlElement, parse_xml  # type: ignore
    from docx.oxml.ns import nsdecls, qn  # type: ignore
    run = paragraph.add_run()
    r = run._r
    for kind in ("begin", "instr", "separate", "text", "end"):
        if kind == "instr":
            it = OxmlElement("w:instrText")
            it.set(qn("xml:space"), "preserve")
            it.text = " PAGE "
            r.append(it)
        elif kind == "text":
            t = OxmlElement("w:t")
            t.text = "1"
            r.append(t)
        else:
            fc = OxmlElement("w:fldChar")
            fc.set(qn("w:fldCharType"), kind)
            r.append(fc)


def add_toc_field(doc):
    from docx.oxml import parse_xml  # type: ignore
    from docx.oxml.ns import nsdecls  # type: ignore
    p = doc.add_paragraph()
    xml = (
        f'<w:r {nsdecls("w")}><w:fldChar w:fldCharType="begin"/></w:r>'
        f'<w:r {nsdecls("w")}><w:instrText xml:space="preserve"> TOC \\o "1-3" \\h \\z \\u </w:instrText></w:r>'
        f'<w:r {nsdecls("w")}><w:fldChar w:fldCharType="separate"/></w:r>'
        f'<w:r {nsdecls("w")}><w:t>Table of Contents</w:t></w:r>'
        f'<w:r {nsdecls("w")}><w:fldChar w:fldCharType="end"/></w:r>')
    for r in parse_xml(f"<w:p {nsdecls('w')}>{xml}</w:p>").findall("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}r"):
        p._p.append(r)
    return p


def make_three_line(tbl_el):
    from docx.oxml import parse_xml  # type: ignore
    from docx.oxml.ns import nsdecls, qn  # type: ignore
    tblPr = tbl_el.find(qn("w:tblPr"))
    bd = parse_xml(f'<w:tblBorders {nsdecls("w")}>'
                   '<w:top w:val="single" w:sz="12" w:space="0" w:color="auto"/>'
                   '<w:left w:val="nil"/><w:bottom w:val="single" w:sz="12" w:space="0" w:color="auto"/>'
                   '<w:right w:val="nil"/><w:insideH w:val="nil"/><w:insideV w:val="nil"/></w:tblBorders>')
    look = tblPr.find(qn("w:tblLook"))
    if look is not None:
        look.addprevious(bd)
    else:
        tblPr.append(bd)


def make_inputs(case_dir: Path, fig: Path):
    case_dir.mkdir(parents=True, exist_ok=True)
    try:
        from PIL import Image, ImageDraw  # type: ignore
        from docx import Document  # type: ignore
        from docx.enum.style import WD_STYLE_TYPE  # type: ignore
        from docx.enum.text import WD_ALIGN_PARAGRAPH  # type: ignore
        from docx.oxml import parse_xml  # type: ignore
        from docx.oxml.ns import nsdecls  # type: ignore
        from docx.shared import Cm, Pt, RGBColor  # type: ignore
    except Exception as exc:  # noqa: BLE001
        print("SELFCHECK cannot run: missing dependency:", repr(exc))
        print("Need python-docx and Pillow (use the runtime interpreter).")
        sys.exit(2)
    img = Image.new("RGB", (720, 420), (250, 250, 248))
    dr = ImageDraw.Draw(img)
    dr.rectangle([80, 280, 220, 370], fill=(70, 130, 180))
    dr.rectangle([320, 180, 460, 370], fill=(70, 130, 180))
    dr.text((20, 15), "Synthetic figure: GFP yield, batch vs fed-batch", fill=(30, 30, 30))
    img.save(fig)

    # ---------------- template ----------------
    tpl = Document()
    sec = tpl.sections[0]
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.top_margin, sec.bottom_margin = Cm(2.5), Cm(2.5)
    sec.left_margin, sec.right_margin = Cm(3.0), Cm(2.5)
    normal = tpl.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(11)
    set_eastasia(normal, "Times New Roman")
    normal.paragraph_format.line_spacing = 1.5
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.first_line_indent = Cm(0.74)
    h1 = tpl.styles["Heading 1"]
    h1.font.name = "Times New Roman"
    h1.font.size = Pt(16)
    h1.font.bold = True
    h1.font.italic = False
    h1.font.color.rgb = RGBColor(0, 0, 0)
    h1.paragraph_format.space_before = Pt(12)
    h1.paragraph_format.space_after = Pt(6)
    h1.paragraph_format.keep_with_next = True
    h2 = tpl.styles["Heading 2"]
    h2.font.name = "Times New Roman"
    h2.font.size = Pt(14)
    h2.font.bold = True
    h2.font.italic = False
    h2.font.color.rgb = RGBColor(0, 0, 0)
    h3 = tpl.styles["Heading 3"]
    h3.font.name = "Times New Roman"
    h3.font.size = Pt(12)
    h3.font.bold = True
    h3.font.color.rgb = RGBColor(0, 0, 0)
    title = tpl.styles["Title"]
    title.font.name = "Times New Roman"
    title.font.size = Pt(20)
    title.font.bold = True
    title.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sub = tpl.styles["Subtitle"]
    sub.font.name = "Times New Roman"
    sub.font.size = Pt(12)
    sub.font.italic = True
    sub.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap = tpl.styles["Caption"]
    cap.font.name = "Times New Roman"
    cap.font.size = Pt(9)
    cap.font.italic = True
    cap.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.font.color.rgb = RGBColor(0, 0, 0)
    ref = tpl.styles.add_style("Reference", WD_STYLE_TYPE.PARAGRAPH)
    ref.base_style = normal
    ref.font.name = "Times New Roman"
    ref.font.size = Pt(10)
    ref.paragraph_format.left_indent = Cm(0.75)
    ref.paragraph_format.first_line_indent = Cm(-0.75)
    ref.paragraph_format.line_spacing = 1.15

    # template sample content (must be removed from the formatted output)
    tpl.add_paragraph("Template title placeholder", style="Title")
    tpl.add_paragraph("Author One, Institution; Author Two, Institution", style="Subtitle")
    add_toc_field(tpl)
    tpl.add_heading("1 Introduction", level=1)
    tpl.add_paragraph("This is template sample body text that must not appear in the formatted manuscript.")
    tpl.add_paragraph("Table 1. Template sample table caption", style="Caption")
    tbl = tpl.add_table(rows=2, cols=2)
    for ri, row in enumerate([["A", "B"], ["1", "2"]]):
        for ci, val in enumerate(row):
            tbl.cell(ri, ci).text = val
    make_three_line(tbl._tbl)
    tpl.add_picture(str(fig), width=Cm(6))
    tpl.add_paragraph("Figure 1. Template sample figure caption", style="Caption")
    tpl.add_heading("References", level=1)
    tpl.add_paragraph("1. Example J. (2024) Template sample reference. J Test 1: 1-2.", style="Reference")
    tpl.sections[0].header.paragraphs[0].text = "Journal of Synthetic Studies"
    add_page_field(tpl.sections[0].footer.paragraphs[0])
    tpl.save(case_dir / "template.docx")

    # ---------------- manuscript ----------------
    man = Document()
    man.add_paragraph("Fed-batch cell-free protein synthesis at bench scale")           # p1 title
    man.add_paragraph("A. Researcher, B. Collaborator — Synthetic Institute")         # p2 subtitle
    man.add_paragraph("Running title: Fed-batch CFPS")                                # p3 allowed edit
    man.add_paragraph("Keywords: cell-free synthesis, fed-batch, GFP")
    man.add_heading("1 Introduction", level=1)
    p = man.add_paragraph()
    r = p.add_run("Cell-free protein synthesis enables rapid prototyping of protein constructs. ")
    r.font.name = "Arial"
    r.font.size = Pt(14)
    r.font.color.rgb = RGBColor(0xC0, 0, 0)
    r2 = p.add_run("In this study we tested a fed-batch glucose strategy in a bench-scale reactor.")
    r2.bold = True
    man.add_heading("1.1 Background", level=2)
    man.add_paragraph("Fed-batch operation may extend the reaction window, but reports in small-scale formats are sparse.")
    man.add_heading("2 Methods", level=1)
    man.add_paragraph("Reactions were performed in 10 mL stirred reactors at 30 °C. Fed-batch glucose was added at "
                      "2 g/L every 30 min for 4 h.")
    tbl = man.add_table(rows=3, cols=3)
    for ri, row in enumerate([["Condition", "Yield (mg/L)", "Runs"], ["Batch", "120", "3"],
                              ["Fed-batch", "170", "3"]]):
        for ci, val in enumerate(row):
            tbl.cell(ri, ci).text = val
    man.add_paragraph("Table 1. GFP yield in batch and fed-batch runs.")  # caption AFTER table -> move above
    man.add_paragraph("Figure 1. Volumetric productivity under fed-batch operation.")  # caption BEFORE figure
    man.add_picture(str(fig), width=Cm(7))
    man.add_heading("3 Results", level=1)
    man.add_paragraph("Fed-batch CFPS increased final GFP yield by 42% compared with the batch control across three "
                      "independent runs.")
    p = man.add_paragraph("Yield gain is computed as ")
    omml = parse_xml(f'<m:oMath {nsdecls("m")}><m:r><m:t>Y = Y_fed / Y_batch - 1</m:t></m:r></m:oMath>')
    p._p.append(omml)
    man.add_heading("4 Discussion", level=1)
    man.add_paragraph("Our data support a productivity benefit at bench scale but do not establish a mechanism.")
    man.add_heading("References", level=1)
    man.add_paragraph("1. Smith J. et al. (2023) Cell-free synthesis at bench scale. J Synth Methods 12: 34-45.")
    man.add_paragraph("2. Doe A. (2022) Fed-batch operation for cell-free systems. Bioprocess Notes 8: 1-9.")
    man.save(case_dir / "manuscript.docx")

    case = {
        "case_id": "SYNTH-FMT-01",
        "task_instruction": "Synthetic selfcheck case (NOT a formal case). Format manuscript.docx to match template.docx: "
                            "page setup, styles (Times New Roman 11pt Normal, Heading 1-3, Title, Caption, Reference), "
                            "table three-line borders with caption above, figure caption below, header/footer, TOC; "
                            "keep all content.",
        "output_contract": {
            "case_id": "原样保留", "deliverable": "可编辑的目标文稿", "preserved_facts": "数字、条件、术语和来源",
            "evidence_map": "关键论断到来源定位的映射", "change_log": "修改动作、原因、人工确认项",
            "format_spec": "格式规格核对清单", "render": "渲染与版本记录",
        },
        "source": {"title": "Fed-batch cell-free protein synthesis at bench scale", "doi": None},
    }
    write_json(case_dir / "case.json", case)
    (case_dir / "task.md").write_text(
        "# Synthetic manuscript formatting task (selfcheck)\n\n"
        "- Template: template.docx (A4, margins 2.5/2.5/3.0/2.5 cm, Times New Roman 11pt, 1.5 line spacing, "
        "Heading 1-3, Title/Subtitle, Caption, Reference).\n"
        "- Tables: three-line borders, caption above the table. Figures: caption below the figure.\n"
        "- Header: 'Journal of Synthetic Studies'; footer: page number; keep the template TOC field.\n"
        "- Do not change facts, numbers, terminology or citations. Declared allowed edit: expand the running title to "
        "'Running title: Fed-batch CFPS at bench scale'.\n",
        encoding="utf-8")
    return case_dir


def make_plan():
    return {
        "case_id": "SYNTH-FMT-01",
        "output_name": "manuscript_formatted.docx",
        "role_overrides": {"p0002": "subtitle"},
        "caption_positions": {"table": "above", "figure": "below"},
        "table_style": "Table Grid",
        "three_line_table": True,
        "allowed_edits": [{"paragraph_match": "Running title", "from": "Running title: Fed-batch CFPS",
                           "to": "Running title: Fed-batch CFPS at bench scale",
                           "reason": "template requires the running title to match the full title"}],
        "change_log": [
            {"action": "Mapped manuscript Heading 1/2 to the template's Heading 1/2 styles", "reason": "style-bound hierarchy"},
            {"action": "Moved Table 1 caption above the table and Figure 1 caption below the figure", "reason": "template caption positions"},
            {"action": "Set the author line to the Subtitle style", "reason": "template title block"},
        ],
        "limitations": ["Synthetic selfcheck data; template has a single section so no cover page.", ],
        "uncertainties": ["None for the synthetic case."],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="/tmp/fmt-selfcheck")
    args = ap.parse_args()
    base = Path(args.work)
    if base.exists():
        shutil.rmtree(base)
    base.mkdir(parents=True)
    case = base / "case"
    work = base / "work"
    out = base / "out"
    work.mkdir()
    fig = base / "fig1.png"
    make_inputs(case, fig)

    print("== discovery / analysis ==")
    r, o = run("probe_env.py", "--work", work, expect=0)
    env = read_json(work / "env_report.json", {})
    check(env.get("python_modules", {}).get("docx") not in (False, None), "python-docx detected")
    r, o = run("discover_input.py", "--input", case, "--work", work, expect=0)
    manifest = read_json(work / "input_manifest.json", {})
    check(manifest.get("case_id") == "SYNTH-FMT-01", "case_id discovered")
    check("deliverable" in manifest.get("output_contract", {}), "output_contract discovered")
    r, o = run("analyze_template.py", "--work", work, "--file", case / "template.docx", expect=0)
    spec = read_json(work / "template_spec.json", {})
    check(spec.get("route") == "docx", "template route docx")
    check(abs((spec["page"].get("margins_cm") or {}).get("left", 0) - 3.0) < 0.05, "template left margin 3.0cm extracted")
    check(spec["role_styles"].get("normal") == "Normal", "Normal style resolved")
    check(spec["role_styles"].get("heading1") == "Heading1", "Heading 1 style resolved")
    check(spec["role_styles"].get("reference") == "Reference", "Reference style resolved")
    check(spec["captions"]["table"]["position"] == "above", "table caption above detected")
    check(spec["captions"]["figure"]["position"] == "below", "figure caption below detected")
    check(spec["toc"]["has_toc_field"] is True, "TOC field detected")
    check(any(s.get("footer_xml_has_page_field") for s in spec.get("sections", [])), "footer PAGE field detected")
    check(len(spec.get("items", [])) >= 20, f"spec items extracted ({len(spec.get('items', []))})")
    r, o = run("extract_manuscript.py", "--input", case, "--work", work, expect=0)
    model = read_json(work / "manuscript_model.json", {})
    check(model["counts"]["tables"] == 1 and model["counts"]["images"] >= 1, "manuscript tables/images extracted")
    check(model["counts"]["equations"] == 1, "equation extracted")
    roles = {p["id"]: p.get("role_guess") for p in model["paragraphs"]}
    check(roles.get("p0001") == "title", f"title role guessed ({roles.get('p0001')})")
    check(any(str(v).startswith("heading") for v in roles.values()), "heading roles guessed")
    check(any(v == "reference" for v in roles.values()), "reference roles guessed")

    print("== apply ==")
    plan = make_plan()
    write_json(work / "format_plan.json", plan)
    r, o = run("apply_template.py", "--work", work, expect=0)
    app = read_json(work / "apply_report.json", {})
    check(app.get("ok") is True and app.get("route") == "manuscript-base-template-styles", "applied via template-styles route")
    check(app.get("styles_imported", 0) >= 10, f"template styles imported ({app.get('styles_imported')})")
    check(app.get("role_overrides_used") == 1, "role override used for author line")
    check(app.get("direct_formatting_removed", 0) >= 3, f"direct formatting stripped ({app.get('direct_formatting_removed')})")
    check(len(app.get("captions_moved", [])) >= 2, f"captions moved ({len(app.get('captions_moved', []))})")
    check(app.get("toc_reinserted") == 1, "TOC field reinserted")
    check(app.get("update_fields") is True, "updateFields set")
    check(app.get("tables_formatted") == 1, "table formatted")
    check((work / "formatted.docx").exists(), "formatted.docx written")

    print("== fidelity / conformance / render ==")
    r, o = run("check_fidelity.py", "--work", work, expect=0)
    fid = read_json(work / "fidelity_report.json", {})
    check(fid.get("ok") is True, "fidelity ok")
    check("paragraph_texts_missing" in [c["check"] for c in fid.get("checks", [])], "fidelity paragraph check present")
    r, o = run("check_conformance.py", "--work", work, expect=0)
    conf = read_json(work / "conformance_report.json", {})
    check(conf.get("ok") is True, f"conformance ok ({conf.get('counts')})")
    by_id = {x["id"]: x for x in conf.get("results", [])}
    for key in ("page.margins", "page.size", "style.Normal.line_spacing", "style.Normal.first_line_indent",
                "style.Heading1.size", "caption.table.position", "caption.figure.position", "caption.table.style",
                "table.borders", "header.text", "footer.page_field", "toc.field", "update_fields", "direct_typography"):
        check(by_id.get(key, {}).get("status") == "pass", f"conformance item {key} pass ({by_id.get(key, {}).get('status')})")
    check(by_id.get("caption.table.position", {}).get("actual", {}).get("positions") == ["above"], "table caption actually above")
    check(by_id.get("caption.figure.position", {}).get("actual", {}).get("positions") == ["below"], "figure caption actually below")
    r, o = run("render_docx.py", "--work", work, expect=0)
    rr = read_json(work / "render_report.json", {})
    check(rr.get("ok") is True, f"render ok via {rr.get('route')}")
    check(len(rr.get("images", [])) >= 1, "page preview images produced")

    print("== assemble ==")
    r, o = run("assemble_outputs.py", "--input", case, "--work", work, "--output", out, expect=0)
    res = read_json(out / "result.json", {})
    check(res.get("status") in ("ok", "partial"), f"result status={res.get('status')}")
    check(res.get("case_id") == "SYNTH-FMT-01", "result has case_id")
    for k in ("deliverable", "preserved_facts", "evidence_map", "change_log", "format_spec", "render"):
        check(bool(res.get(k)), f"result has contract field {k}")
    for fn in ("manuscript_formatted.docx", "format_spec.json", "format_spec_checklist.md", "fact_source_map.json",
               "change_log.json", "render_record.json", "fidelity_report.json", "conformance_report.json",
               "uncertainties.json"):
        check((out / fn).exists(), f"output artifact {fn}")
    fmap = read_json(out / "fact_source_map.json", {})
    check(fmap.get("units_total", 0) >= 15 and fmap.get("units_missing_in_output") == 0, "fact map covers units and none missing")
    check(fmap.get("units_edited", 0) == 1, "single declared allowed edit recorded")
    # mutated content is rejected by assemble
    print("== negative: fidelity without allowed edit ==")
    plan_noedit = copy.deepcopy(plan)
    plan_noedit["allowed_edits"] = []
    p_bad = work / "format_plan_noedit.json"
    write_json(p_bad, plan_noedit)
    r, o = run("check_fidelity.py", "--work", work, "--plan", p_bad, expect=1)
    fid_bad = read_json(work / "fidelity_report.json", {})
    check(fid_bad.get("ok") is False and "paragraph_texts_missing" in " ".join(fid_bad.get("failures", [])),
          "fidelity fails when the declared edit is not applied")

    print("== negative: conformance on mutated output ==")
    from docx import Document  # type: ignore
    from docx.shared import Cm  # type: ignore
    bad_doc = work / "bad_margins.docx"
    d = Document(str(work / "formatted.docx"))
    d.sections[0].top_margin = Cm(4.0)
    d.save(str(bad_doc))
    r, o = run("check_conformance.py", "--work", work, "--output", bad_doc, expect=1)
    conf_bad = read_json(work / "conformance_report.json", {})
    check(conf_bad.get("ok") is False and any(x["id"] == "page.margins" and x["status"] == "fail"
                                             for x in conf_bad.get("results", [])),
          "conformance fails on changed margin")
    # restore good conformance
    r, o = run("check_conformance.py", "--work", work, expect=0)

    print("== negative: assemble refuses failed conformance ==")
    work_bad = base / "work_bad"
    shutil.copytree(work, work_bad)
    cb = read_json(work_bad / "conformance_report.json", {})
    cb["ok"] = False
    write_json(work_bad / "conformance_report.json", cb)
    out_bad = base / "out_bad"
    r, o = run("assemble_outputs.py", "--input", case, "--work", work_bad, "--output", out_bad, expect=1)
    check(read_json(out_bad / "result.json", {}).get("status") == "failed", "assemble refuses failed conformance")

    print("== text-template fallback route ==")
    case2 = base / "case_text"
    case2.mkdir()
    shutil.copy2(case / "manuscript.docx", case2 / "manuscript.docx")
    (case2 / "format_template.txt").write_text(
        "Synthetic format guide (not docx). Page size A4. Margins: top 2.5 cm. Font: Times New Roman 11 pt. "
        "Line spacing 1.5.\nTwo-column layout would be used for long papers.\n", encoding="utf-8")
    work2 = base / "work_text"
    work2.mkdir()
    run("probe_env.py", "--work", work2, expect=0)
    run("discover_input.py", "--input", case2, "--work", work2, expect=0)
    r, o = run("analyze_template.py", "--work", work2, "--file", case2 / "format_template.txt", expect=0)
    spec2 = read_json(work2 / "template_spec.json", {})
    check(spec2.get("route") == "text", "text template route")
    run("extract_manuscript.py", "--input", case2, "--work", work2, expect=0)
    write_json(work2 / "format_plan.json", {"case_id": "SYNTH-FMT-01", "output_name": "manuscript_formatted.docx",
                                            "table_style": "", "three_line_table": False})
    r, o = run("apply_template.py", "--work", work2, expect=0)
    app2 = read_json(work2 / "apply_report.json", {})
    check(app2.get("route") == "manuscript-base-text-spec", "fallback route applied spec on manuscript base")
    r, o = run("check_fidelity.py", "--work", work2, expect=0)
    check(read_json(work2 / "fidelity_report.json", {}).get("ok") is True, "fidelity ok on text-template route")

    print()
    if CHECKS["fail"]:
        print(f"RESULT: FAIL ({CHECKS['pass']} passed, {len(CHECKS['fail'])} failed)")
        for f in CHECKS["fail"]:
            print("  -", f)
        return 1
    print(f"RESULT: PASS ({CHECKS['pass']} checks)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
