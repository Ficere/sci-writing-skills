#!/usr/bin/env python3
"""Assemble final deliverables for the manuscript-template-formatting skill.

Usage: python3 assemble_outputs.py --input /input --work /app/work --output /app/output

Gates: apply_report.ok, fidelity ok, conformance ok, render ok (or honest partial).
Writes to --output:
  manuscript_formatted.docx (+ preview/ PNG/PDF + preview.html)
  format_spec.json, format_spec_checklist.md
  fact_source_map.json  (content units → source paragraph/table anchor, numbers, status)
  change_log.json       (style mapping, formatting stripped, captions moved, TOC, edits…)
  render_record.json, fidelity_report.json, conformance_report.json
  uncertainties.json, result.json (case_id + every output_contract field)
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from docxlib import extract_model, normalise_text, text_inventory  # noqa: E402
from skilllib import now_iso, read_json, sha256_file, truncate, write_json  # noqa: E402

SKILL = {"name": "academic-manuscript-template-formatting", "version": "1.0.0"}
NUM_RE = re.compile(r"(?<![\w.])\d+(?:\.\d+)?(?:\s*[%％])?|\d+(?:\.\d+)?\s*(?:pp|ms|min|h|°C|K|mg|kg|mL|μL|nm|mm|cm|km|Hz|kHz|MHz|GHz|eV|mV|mA|dB|fold|倍|例|人|天|周|月|年)")


def rel(p, base):
    try:
        return str(Path(p).resolve().relative_to(Path(base).resolve()))
    except Exception:
        return str(p)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="/input")
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--output", default="/app/output")
    args = ap.parse_args()
    inp, work, out = Path(args.input), Path(args.work), Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    manifest = read_json(work / "input_manifest.json", {}) or {}
    plan = read_json(work / "format_plan.json", {}) or {}
    spec = read_json(work / "template_spec.json", {}) or {}
    apply_rep = read_json(work / "apply_report.json", {}) or {}
    fid = read_json(work / "fidelity_report.json", {}) or {}
    conf = read_json(work / "conformance_report.json", {}) or {}
    render = read_json(work / "render_report.json", {}) or {}
    orig_model = read_json(work / "manuscript_model.json", {}) or {}
    env = read_json(work / "env_report.json", {}) or {}

    errors = []
    if not apply_rep.get("ok"):
        errors.append("apply_report.json missing/not ok: run apply_template.py first")
    if not fid.get("ok"):
        errors.append("fidelity_report.json missing/not ok: run check_fidelity.py and fix content loss first")
    if not conf.get("ok"):
        errors.append("conformance_report.json missing/not ok: run check_conformance.py and fix failing specs first")
    fmt_src = Path(apply_rep.get("output", work / "formatted.docx"))
    if not fmt_src.exists():
        errors.append("work/formatted.docx missing")
    if errors:
        write_json(out / "result.json", {"case_id": manifest.get("case_id") or plan.get("case_id", ""),
                                         "status": "failed", "summary": "assembly refused: " + "; ".join(errors),
                                         "errors": errors, "generated_at": now_iso(), "skill": SKILL})
        print("RESULT: FAIL (assemble refused)")
        for e in errors:
            print("  -", e)
        return 1

    deliver_name = plan.get("output_name") or "manuscript_formatted.docx"
    if not deliver_name.lower().endswith(".docx"):
        deliver_name = "manuscript_formatted.docx"
    out_doc = out / deliver_name
    shutil.copy2(fmt_src, out_doc)

    # previews
    prev_out = out / "preview"
    if prev_out.exists():
        shutil.rmtree(prev_out)
    prev_out.mkdir(parents=True, exist_ok=True)
    images_out = []
    for img in render.get("images") or []:
        f = Path(img.get("file", ""))
        if f.exists():
            dst = prev_out / f.name
            shutil.copy2(f, dst)
            images_out.append({"page": img.get("page"), "file": rel(dst, out)})
    pdf_out = None
    if render.get("pdf") and Path(render["pdf"]).exists():
        pdf_out = prev_out / Path(render["pdf"]).name
        shutil.copy2(render["pdf"], pdf_out)
        pdf_out = rel(pdf_out, out)
    html_out = None
    if render.get("html") and Path(render["html"]).exists():
        html_out = prev_out / Path(render["html"]).name
        shutil.copy2(render["html"], html_out)
        html_out = rel(html_out, out)

    # format spec + checklist
    write_json(out / "format_spec.json", spec)
    checklist_src = work / "format_spec_checklist.md"
    if checklist_src.exists():
        shutil.copy2(checklist_src, out / "format_spec_checklist.md")
    else:
        (out / "format_spec_checklist.md").write_text("# 模板规格核对清单\n\n（未生成：运行 check_conformance.py）\n", encoding="utf-8")

    # fact / source map
    edits = plan.get("allowed_edits") or []
    units = []
    try:
        orig_path = Path(orig_model.get("file", ""))
        if orig_path.exists():
            om = extract_model(orig_path, with_styles=False)
            inv = text_inventory(om)
            out_model = extract_model(out_doc, with_styles=False)
            out_units = text_inventory(out_model)
            out_texts = {u["text"] for u in out_units}
            # apply allowed edits the same way for the status
            expected_after = []
            for u in inv:
                t = u["text"]
                for e in edits:
                    match = str(e.get("paragraph_match") or "")
                    frm, to = e.get("from"), e.get("to")
                    if frm is None or to is None:
                        continue
                    if match and match not in t:
                        continue
                    if frm in t:
                        t = t.replace(frm, to)
                expected_after.append(t)
            for u, after in zip(inv, expected_after):
                role = u.get("role") or ""
                numbers = NUM_RE.findall(u["text"])
                units.append({
                    "unit_id": u["id"], "kind": u["kind"], "role": role,
                    "text": truncate(u["text"], 400),
                    "numbers": [re.sub(r"[^\d.%]", "", n) for n in numbers][:12],
                    "status": "unchanged" if after == u["text"] else "edited_by_allowed_edit",
                    "present_in_output": after in out_texts,
                    "source": {"file": orig_path.name, "sha256": orig_model.get("sha256", ""),
                               "locator": f"{u['id']}"},
                })
            fact_map = {
                "schema": "fact-source-map/v1",
                "manuscript": {"file": orig_path.name, "sha256": orig_model.get("sha256", "")},
                "template": {"file": spec.get("name"), "sha256": spec.get("sha256")},
                "policy": "no new facts/numbers/terms/citations added; content units are copied verbatim and only "
                          "styles/formatting change; declared allowed_edits are listed below",
                "allowed_edits": edits,
                "units_total": len(units),
                "units_unchanged": sum(1 for u in units if u["status"] == "unchanged"),
                "units_edited": sum(1 for u in units if u["status"] != "unchanged"),
                "units_missing_in_output": sum(1 for u in units if not u["present_in_output"]),
                "units": units,
            }
    except Exception as exc:  # noqa: BLE001
        fact_map = {"schema": "fact-source-map/v1", "error": f"{type(exc).__name__}: {exc}", "units": []}
    write_json(out / "fact_source_map.json", fact_map)

    # change log
    entries = []
    for c in plan.get("change_log") or plan.get("change_notes") or []:
        entries.append({"source": "plan", **({"action": c} if isinstance(c, str) else c)})
    entries.append({"source": "apply", "action": "imported template styles/numbering/page setup/headers/footers into the "
                    "manuscript document (manuscript stays the base so content parts survive)",
                    "route": apply_rep.get("route")})
    entries.append({"source": "apply", "action": "role→style mapping", "style_changes": apply_rep.get("style_changes"),
                    "role_overrides_used": apply_rep.get("role_overrides_used")})
    entries.append({"source": "apply", "action": "stripped direct typography so template styles govern",
                    "removed": apply_rep.get("direct_formatting_removed")})
    entries.append({"source": "apply", "action": f"formatted {apply_rep.get('tables_formatted')} table(s) "
                    f"(style={plan.get('table_style') or spec.get('table_style')!r}, three-line)"})
    for mv in apply_rep.get("captions_moved") or []:
        entries.append({"source": "apply", "action": f"moved {mv['kind']} caption {mv['to']} {mv['caption']!r}",
                        "reason": "target template caption position"})
    if apply_rep.get("section_breaks_removed"):
        entries.append({"source": "apply", "action": f"removed {apply_rep['section_breaks_removed']} manuscript "
                        f"paragraph-level section break(s) so template page setup applies uniformly"})
    if apply_rep.get("toc_reinserted"):
        entries.append({"source": "apply", "action": f"reinserted {apply_rep['toc_reinserted']} template TOC field "
                        f"paragraph(s) before the first heading; updateFields={apply_rep.get('update_fields')}"})
    for e in apply_rep.get("allowed_edits") or []:
        if e.get("applied"):
            entries.append({"source": "apply", "action": f"allowed edit: {e.get('from')!r} -> {e.get('to')!r} "
                            f"({e.get('reason','')}) in {e.get('applied')} paragraph(s)"})
    entries.append({"source": "render", "action": f"render route={render.get('route')}",
                    "reason": "inspection previews", "pages": len(images_out)})
    write_json(out / "change_log.json", {"schema": "change-log/v1", "generated_at": now_iso(), "entries": entries})

    # render record
    render_record = {
        "schema": "render-record/v1",
        "manuscript": deliver_name, "manuscript_sha256": sha256_file(out_doc),
        "template": {"file": spec.get("name"), "sha256": spec.get("sha256"), "route": spec.get("route"),
                     "page": spec.get("page"), "role_styles": spec.get("role_styles")},
        "render": {"route": render.get("route"), "ok": render.get("ok"), "pdf": pdf_out, "html": html_out,
                   "images": images_out, "page_count": render.get("page_count"),
                   "errors": render.get("errors") or [], "warnings": render.get("warnings") or [],
                   "note": render.get("note")},
        "version": {"skill": SKILL, "applied_at": apply_rep.get("applied_at"), "route": apply_rep.get("route"),
                    "update_fields": apply_rep.get("update_fields"), "styles_imported": apply_rep.get("styles_imported"),
                    "python": env.get("python"), "python_docx": env.get("python_modules", {}).get("docx")},
        "conformance": {"ok": conf.get("ok"), "counts": conf.get("counts")},
        "fidelity": {"ok": fid.get("ok"), "failures": fid.get("failures")},
        "generated_at": now_iso(),
    }
    write_json(out / "render_record.json", render_record)

    # copy reports
    write_json(out / "fidelity_report.json", fid)
    write_json(out / "conformance_report.json", conf)

    # uncertainties
    updates = {
        "schema": "uncertainties/v1",
        "limitations": plan.get("limitations") or [],
        "uncertainties": plan.get("uncertainties") or [],
        "manual_confirmations": plan.get("manual_confirmations") or [],
        "environment": conf.get("environment") or [],
        "missing_fonts": [e["font"] for e in (conf.get("environment") or []) if e.get("available") is False],
        "template_warnings": spec.get("warnings") or [],
        "apply_warnings": apply_rep.get("warnings") or [],
        "render_warnings": render.get("warnings") or [],
        "render_limitations": [render.get("note")] if render.get("note") else [],
        "manual_spec_items": [r["id"] for r in (conf.get("results") or []) if r.get("status") in ("manual", "not_verifiable")],
        "not_applicable_items": [r["id"] for r in (conf.get("results") or []) if r.get("status") == "not_applicable"],
    }
    write_json(out / "uncertainties.json", updates)

    partial_reasons = []
    if not render.get("ok"):
        partial_reasons.append(f"render route {render.get('route')} produced no inspectable images")
    if spec.get("route") != "docx":
        partial_reasons.append("template was not .docx: only regex-extracted specs applied; style-level checks manual")
    if updates["missing_fonts"]:
        partial_reasons.append(f"required fonts not found in this environment: {updates['missing_fonts']}")
    if updates["template_warnings"]:
        partial_reasons.append(f"template warnings: {len(updates['template_warnings'])}")
    status = "ok" if not partial_reasons else "partial"

    contract = manifest.get("output_contract") or {}
    artifact_map = {
        "manuscript": deliver_name, "spec_checklist": "format_spec_checklist.md", "fact_map": "fact_source_map.json",
        "evidence_map": "fact_source_map.json", "change_log": "change_log.json",
        "render_record": "render_record.json", "status": status, "summary": None, "uncertainties": "uncertainties.json",
    }
    summary = (f"manuscript matched to template '{spec.get('name')}' (route={spec.get('route')}); "
               f"conformance {conf.get('counts')}; fidelity={'ok' if fid.get('ok') else 'FAIL'}; "
               f"{apply_rep.get('paragraphs')} paragraphs restyled, {apply_rep.get('tables_formatted')} tables, "
               f"{len(apply_rep.get('captions_moved') or [])} captions moved, render={render.get('route')}, "
               f"status={status}.")
    result = {
        "case_id": manifest.get("case_id") or plan.get("case_id"),
        "status": status,
        "summary": summary,
        "deliverable": deliver_name,
        "spec_checklist": "format_spec_checklist.md",
        "format_spec": "format_spec.json",
        "fact_source_map": "fact_source_map.json",
        "preserved_facts": "fact_source_map.json",
        "evidence_map": "fact_source_map.json",
        "change_log": "change_log.json",
        "render_record": "render_record.json",
        "fidelity_report": "fidelity_report.json",
        "conformance_report": "conformance_report.json",
        "uncertainties_file": "uncertainties.json",
        "artifacts": {"manuscript": deliver_name, "preview_images": images_out, "preview_pdf": pdf_out,
                      "preview_html": html_out, "format_spec": "format_spec.json",
                      "format_spec_checklist": "format_spec_checklist.md", "fact_source_map": "fact_source_map.json",
                      "change_log": "change_log.json", "render_record": "render_record.json",
                      "fidelity_report": "fidelity_report.json", "conformance_report": "conformance_report.json",
                      "uncertainties": "uncertainties.json"},
        "sources": [{"file": spec.get("name"), "sha256": spec.get("sha256"), "role": "template"},
                    {"file": (orig_model.get("name") or ""), "sha256": orig_model.get("sha256"), "role": "manuscript"}],
        "conformance_counts": conf.get("counts"),
        "fidelity_ok": fid.get("ok"),
        "limitations": plan.get("limitations") or [],
        "uncertainties": plan.get("uncertainties") or [],
        "partial_reasons": partial_reasons,
        "generated_at": now_iso(),
        "skill": SKILL,
        "run": {"python": env.get("python"), "python_docx": env.get("python_modules", {}).get("docx"),
                "route": apply_rep.get("route"), "render_route": render.get("route")},
    }
    for field, info in contract.items():
        kind = info.get("kind") if isinstance(info, dict) else "other"
        if kind == "case_id":
            result[field] = result["case_id"]
        elif kind == "summary":
            result[field] = summary
        elif kind in artifact_map and artifact_map.get(kind):
            result[field] = artifact_map[kind]
        else:
            fn = f"contract_{field}.md"
            spec_txt = info.get("spec") if isinstance(info, dict) else info
            (out / fn).write_text(f"# {field}\n\n- 契约说明：{spec_txt}\n\n- 对应产物：\n  - {deliver_name}\n"
                                  f"  - format_spec.json / format_spec_checklist.md\n  - fact_source_map.json\n"
                                  f"  - change_log.json\n  - render_record.json\n\n详见 result.json。\n",
                                  encoding="utf-8")
            result[field] = fn
            result["artifacts"][field] = fn
    write_json(out / "result.json", result)

    print(f"RESULT: PASS status={status}")
    print("OUTPUT_FILES:", sorted(p.name for p in out.iterdir()))
    print("CONFORMANCE:", conf.get("counts"), "| FIDELITY:", "ok" if fid.get("ok") else "FAIL",
          "| PREVIEWS:", len(images_out), "| PDF:", bool(pdf_out), "| ROUTE:", render.get("route"))
    if partial_reasons:
        print("PARTIAL_REASONS:", partial_reasons)
    return 0


if __name__ == "__main__":
    sys.exit(main())
