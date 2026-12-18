#!/usr/bin/env python3
"""Assemble final deliverables for evidence-grounded academic writing.

Usage: python3 assemble_outputs.py --input /input --work /app/work --output /app/output

Gates: claims_validation.ok AND draft_validation.ok (never ship an unvalidated draft).
Writes to --output:
  draft.md                 the written text (or writing_task.deliverable_name)
  claims.json              claim list (unit of argument)
  evidence_table.json/.csv/.md   claim × source rows with verbatim quotes & locators
  references.json/.md      numbered reference list built from cited sources + verification status
  evidence_map.json        claim → draft sentence → source locator → quote + coverage
  preserved_facts.json     every numeric fact in the draft → claim → source quote
  change_log.json          drafting/evidence/revision decisions
  run_report.md            human-readable audit summary
  claims_validation.json / draft_validation.json
  uncertainties.json, result.json (case_id + every output_contract field)
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from skilllib import now_iso, norm_text, read_json, read_text, sha256_file, truncate, word_count, write_json  # noqa: E402

SKILL = {"name": "evidence-grounded-academic-writing", "version": "1.0.0"}


def rel(p, base):
    try:
        return str(Path(p).resolve().relative_to(Path(base).resolve()))
    except Exception:
        return str(p)


def num_tokens(s):
    out = []
    for m in re.finditer(r"(?<![\w.])(\d+(?:\.\d+)?(?:\s*[%％])?|\d+(?:\.\d+)?\s*(?:pp|ms|min|h|°C|K|mg|kg|mL|μL|nm|mm|cm|km|Hz|kHz|MHz|GHz|eV|mV|mA|dB|fold|倍|例|人|天|周|月|年))",
                         str(s or "")):
        raw = m.group(1).strip()
        if re.fullmatch(r"\d+", raw) and len(raw) < 2:
            continue
        out.append(raw)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="/input")
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--output", default="/app/output")
    args = ap.parse_args()
    inp, work, out = Path(args.input), Path(args.work), Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    manifest = read_json(work / "input_manifest.json", {}) or {}
    meta = read_json(work / "source_meta.json", {}) or {}
    claims = read_json(work / "claims.json", {}) or {}
    cv = read_json(work / "claims_validation.json", {}) or {}
    dv = read_json(work / "draft_validation.json", {}) or {}
    refs = read_json(work / "references.json", []) or []
    rmap = (read_json(work / "reference_map.json", {}) or {}).get("source_id_to_number", {}) or {}
    sources = read_json(work / "sources.json", []) or []
    blocks = read_json(work / "blocks.json", []) or []
    lang = read_json(work / "language_report.json", {}) or {}
    draft_path = work / "draft.md"

    errors = []
    if not cv.get("ok"):
        errors.append("claims_validation.json is not PASS: run check_claims.py and fix claims.json")
    if not dv.get("ok"):
        errors.append("draft_validation.json is not PASS: run validate_draft.py and fix draft.md/claims.json")
    if not draft_path.exists():
        errors.append("work/draft.md missing")
    if errors:
        write_json(out / "result.json", {"case_id": meta.get("case_id") or claims.get("case_id", ""),
                                         "status": "failed", "summary": "assembly refused: " + "; ".join(errors),
                                         "errors": errors, "generated_at": now_iso(), "skill": SKILL})
        print("RESULT: FAIL (assemble refused)")
        for e in errors:
            print("  -", e)
        return 1

    wt = claims.get("writing_task") or {}
    deliver_name = wt.get("deliverable_name") or "draft.md"
    if not str(deliver_name).lower().endswith((".md", ".txt")):
        deliver_name = "draft.md"
    md = read_text(draft_path)
    shutil.copy2(draft_path, out / deliver_name)
    write_json(out / "claims.json", claims)
    write_json(out / "claims_validation.json", cv)
    write_json(out / "draft_validation.json", dv)
    write_json(out / "language_report.json", lang)
    write_json(out / "references.json", refs)

    src_by_id = {s["source_id"]: s for s in sources}
    blocks_by_id = {b["id"]: b for b in blocks}

    # ---------------- evidence table ----------------
    rows = []
    emap = []
    for c in claims.get("claims") or []:
        evs = []
        for e in c.get("evidence") or []:
            sid = e.get("source_id")
            blk = blocks_by_id.get(e.get("block") or "", {})
            row = {
                "claim_id": c.get("id"), "claim_text": c.get("text"), "draft_sentence": c.get("draft_sentence"),
                "claim_type": c.get("type"), "strength": c.get("strength"), "status": c.get("status"),
                "source_id": sid, "source_file": (src_by_id.get(sid) or {}).get("name"),
                "ref_number": rmap.get(sid), "block": e.get("block"),
                "page": blk.get("page"), "section": blk.get("section"),
                "locator": e.get("locator") or f"{sid} {e.get('block','')}",
                "quote": e.get("quote"), "support_scope": e.get("support_scope"), "note": e.get("note"),
                "strength_rationale": c.get("strength_rationale"),
            }
            rows.append(row)
            evs.append({k: row[k] for k in ("source_id", "source_file", "ref_number", "block", "page", "section",
                                            "locator", "quote", "support_scope", "note")})
        emap.append({
            "claim_id": c.get("id"), "claim_text": c.get("text"), "draft_sentence": c.get("draft_sentence"),
            "type": c.get("type"), "strength": c.get("strength"), "status": c.get("status"),
            "caveat": c.get("caveat") or "", "in_draft": c.get("in_draft", True),
            "evidence_gap": c.get("evidence_gap") or "",
            "strength_rationale": c.get("strength_rationale"),
            "evidence": evs,
        })
    write_json(out / "evidence_table.json", {"schema": "evidence-table/v1", "case_id": claims.get("case_id"),
                                              "writing_task": wt, "rows": rows})
    with (out / "evidence_table.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["claim_id", "strength", "status", "source_id", "ref_number", "locator", "page", "section",
                    "support_scope", "quote", "note", "claim_text", "draft_sentence"])
        for r in rows:
            w.writerow([r["claim_id"], r["strength"], r["status"], r["source_id"], r["ref_number"], r["locator"],
                        r["page"], r["section"], r["support_scope"], r["quote"], r["note"],
                        r["claim_text"], r["draft_sentence"]])
    md_lines = ["# Evidence table", "",
                "| Claim | Strength / status | Ref | Locator | Scope | Quote | Why it supports |",
                "|---|---|---|---|---|---|---|"]
    for r in rows:
        md_lines.append(f"| {r['claim_id']} | {r['strength']} / {r['status']} | [{r['ref_number']}] {r['source_id']} "
                        f"| {r['locator']} | {r['support_scope']} | \"{str(r['quote'])[:240]}\" | {str(r['note'])[:200]} |")
    (out / "evidence_table.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    # ---------------- references ----------------
    ref_lines = ["# References (numbered as cited in the draft)", ""]
    for r in refs:
        status = "" if r.get("metadata_status") == "complete" else f"  ⚠ metadata incomplete: {r.get('missing_fields')}"
        ref_lines.append(f"[{r['ref_number']}] {r.get('citation','')}{status}  ")
        ref_lines.append(f"    - source: `{r.get('file')}` sha256:{str(r.get('sha256'))[:16]} "
                         f"design_hints={r.get('design_hints')}")
    if not refs:
        ref_lines.append("(no references)")
    (out / "references.md").write_text("\n".join(ref_lines) + "\n", encoding="utf-8")

    # ---------------- evidence map ----------------
    em = {"schema": "claim-evidence-map/v1", "case_id": claims.get("case_id"),
          "claim_to_sentence": [{"claim_id": x["claim_id"], "draft_sentence": x["draft_sentence"],
                                 "strength": x["strength"], "status": x["status"],
                                 "sources": [{"source_id": e["source_id"], "ref_number": e["ref_number"],
                                              "locator": e["locator"], "block": e["block"],
                                              "quote": e["quote"], "support_scope": e["support_scope"]}
                                             for e in x["evidence"]]} for x in emap],
          "conflicts": claims.get("conflicts") or [],
          "coverage": {"claims": len(emap), "claims_in_draft": sum(1 for x in emap if x["in_draft"]),
                       "claims_with_evidence": sum(1 for x in emap if x["evidence"]),
                       "evidence_rows": len(rows), "references": len(refs),
                       "sources_cited": sorted(rmap.keys())}}
    write_json(out / "evidence_map.json", em)

    # ---------------- preserved facts (numbers) ----------------
    facts = []
    missing_facts = 0
    for c in claims.get("claims") or []:
        if c.get("in_draft", True) is False:
            continue
        ds = str(c.get("draft_sentence") or "")
        for nt in num_tokens(ds):
            num = re.sub(r"[^\d.%]", "", nt)
            found = None
            for e in c.get("evidence") or []:
                if num and num in norm_text(e.get("quote") or ""):
                    found = e
                    break
            if found is None:
                for e in c.get("evidence") or []:
                    sid = e.get("source_id")
                    st = norm_text(" ".join(b["text"] for b in blocks if b["source_id"] == sid))
                    if num and num in st:
                        found = e
                        break
            if found is None:
                missing_facts += 1
            facts.append({"fact": nt, "claim_id": c.get("id"), "draft_sentence": ds,
                          "source_id": (found or {}).get("source_id"), "block": (found or {}).get("block"),
                          "locator": (found or {}).get("locator"), "quote": truncate((found or {}).get("quote") or "", 300),
                          "in_evidence_quote": bool(found and num in norm_text(found.get("quote") or "")),
                          "grounded": found is not None})
    preserved = {
        "schema": "preserved-facts/v1", "case_id": claims.get("case_id"),
        "policy": "numbers, conditions, terminology and citations in the draft must come from the cited sources; "
                  "no new facts outside the sources",
        "numeric_facts_total": len(facts), "numeric_facts_missing": missing_facts,
        "facts": facts,
        "claims_summary": [{"claim_id": c.get("id"), "status": c.get("status"), "strength": c.get("strength"),
                            "caveat": c.get("caveat") or ""} for c in claims.get("claims") or []],
    }
    write_json(out / "preserved_facts.json", preserved)

    # ---------------- change log ----------------
    entries = []
    for c in claims.get("change_log") or claims.get("revision_log") or []:
        entries.append({"source": "plan", **({"action": c} if isinstance(c, str) else c)})
    for e in claims.get("edits") or []:
        entries.append({"source": "edit", "action": f"revised text: {truncate(e.get('from',''), 80)!r} -> "
                        f"{truncate(e.get('to',''), 80)!r}", "reason": e.get("reason", ""),
                        "claim_id": e.get("claim_id"), "source_id": e.get("source_id")})
    entries.append({"source": "claims", "action": f"extracted {len(emap)} claims and {len(rows)} evidence rows; "
                    f"strengths={dv.get('stats', {}).get('strengths')}"})
    entries.append({"source": "claims", "action": "graded strength by grade_evidence.py rubric",
                    "grades": read_json(work / "evidence_grades.json", {}).get("grades")})
    entries.append({"source": "citations", "action": f"numbered {len(refs)} references by source id",
                    "reference_map": rmap})
    for f in (lang.get("flags") or []):
        entries.append({"source": "language", "action": f"{f['rule']} ({f['severity']}) on {f['claim_id']}",
                        "matched": f["matched"], "suggestion": f["suggestion"]})
    if claims.get("conflicts"):
        entries.append({"source": "conflicts", "action": f"recorded {len(claims['conflicts'])} conflict(s) between sources"})
    if claims.get("uncertainties"):
        entries.append({"source": "uncertainties", "action": f"recorded {len(claims['uncertainties'])} uncertainty item(s)"})
    write_json(out / "change_log.json", {"schema": "change-log/v1", "generated_at": now_iso(), "entries": entries})

    # ---------------- uncertainties ----------------
    incomplete_refs = [{"ref_number": r["ref_number"], "source_id": r["source_id"], "missing": r["missing_fields"]}
                       for r in refs if r.get("needs_manual_check")]
    parse_issues = [{"source_id": s["source_id"], "file": s["name"], "status": s.get("parse_status")}
                    for s in sources if s.get("parse_status") in ("failed", "low_quality")]
    uncertainties = {
        "schema": "uncertainties/v1",
        "claims_uncertainties": claims.get("uncertainties") or [],
        "conflicts": claims.get("conflicts") or [],
        "claims_not_in_draft": [{"claim_id": c.get("id"), "status": c.get("status"), "evidence_gap": c.get("evidence_gap")}
                                for c in claims.get("claims") or [] if c.get("in_draft", True) is False],
        "reference_metadata_incomplete": incomplete_refs,
        "source_parse_issues": parse_issues,
        "language_flags": lang.get("flags") or [],
        "draft_unmapped_sentences": dv.get("unmapped_sentences") or [],
        "numeric_facts_missing": missing_facts,
        "limits": claims.get("limitations") or [],
    }
    write_json(out / "uncertainties.json", uncertainties)

    # ---------------- run report ----------------
    st = dv.get("stats", {})
    rl = [f"# Evidence-grounded writing run report — {claims.get('case_id')}", "",
          f"- Genre / audience: {wt.get('genre')} / {wt.get('audience')}",
          f"- Draft: `{deliver_name}` — {st.get('words')} words (limit {st.get('word_limit')})",
          f"- Claims: {em['coverage']['claims']} ({em['coverage']['claims_in_draft']} in draft), evidence rows: "
          f"{em['coverage']['evidence_rows']}, references: {len(refs)}",
          f"- Mapped sentences: {st.get('mapped_sentences')}/{st.get('substantive_sentences')} "
          f"({st.get('mapped_ratio')}); markers used: {st.get('markers')}",
          f"- Strength distribution: {st.get('strengths')}",
          f"- Language flags: {len(lang.get('flags') or [])}; conflicts: {len(claims.get('conflicts') or [])}; "
          f"incomplete references: {len(incomplete_refs)}; numeric facts missing: {missing_facts}",
          "", "## Claims"]
    for c in claims.get("claims") or []:
        rl.append(f"- **{c.get('id')}** [{c.get('strength')}/{c.get('status')}] {c.get('draft_sentence') or c.get('text')}")
    rl += ["", "## References"] + [f"- [{r['ref_number']}] {r.get('citation','')}" for r in refs]
    if incomplete_refs:
        rl += ["", "## Needs manual reference verification"] + \
              [f"- [{x['ref_number']}] {x['source_id']} missing {x['missing']}" for x in incomplete_refs]
    (out / "run_report.md").write_text("\n".join(rl) + "\n", encoding="utf-8")

    # ---------------- status ----------------
    partial_reasons = []
    if incomplete_refs:
        partial_reasons.append(f"{len(incomplete_refs)} reference(s) have incomplete metadata; verify manually")
    if parse_issues:
        partial_reasons.append(f"source parse issues: {[x['source_id'] for x in parse_issues]}")
    if missing_facts:
        partial_reasons.append(f"{missing_facts} numeric fact(s) not located in evidence quotes/source text")
    status = "ok" if not partial_reasons else "partial"

    # ---------------- result.json ----------------
    contract = manifest.get("output_contract") or meta.get("output_contract") or {}
    artifact_map = {
        "draft": deliver_name, "claims": "claims.json", "evidence_table": "evidence_table.json",
        "evidence_map": "evidence_map.json", "fact_map": "preserved_facts.json",
        "references": "references.json", "change_log": "change_log.json",
        "status": status, "summary": None, "uncertainties": "uncertainties.json",
    }
    summary = (f"{st.get('words')} words; {em['coverage']['claims']} claims / {em['coverage']['evidence_rows']} evidence rows / "
               f"{len(refs)} references; mapped sentences {st.get('mapped_sentences')}/{st.get('substantive_sentences')}; "
               f"strengths={st.get('strengths')}; language flags={len(lang.get('flags') or [])}; status={status}.")
    result = {
        "case_id": meta.get("case_id") or claims.get("case_id"),
        "status": status,
        "summary": summary,
        "title": wt.get("title") or meta.get("case_source", {}).get("title"),
        "genre": wt.get("genre"), "audience": wt.get("audience"), "word_limit": wt.get("word_limit"),
        "words": st.get("words"),
        "deliverable": deliver_name,
        "claims": "claims.json",
        "evidence_table": "evidence_table.json",
        "evidence_map": "evidence_map.json",
        "preserved_facts": "preserved_facts.json",
        "references": "references.json",
        "change_log": "change_log.json",
        "run_report": "run_report.md",
        "uncertainties_file": "uncertainties.json",
        "artifacts": {"draft": deliver_name, "claims": "claims.json", "evidence_table_json": "evidence_table.json",
                      "evidence_table_csv": "evidence_table.csv", "evidence_table_md": "evidence_table.md",
                      "references_json": "references.json", "references_md": "references.md",
                      "evidence_map": "evidence_map.json", "preserved_facts": "preserved_facts.json",
                      "change_log": "change_log.json", "run_report": "run_report.md",
                      "claims_validation": "claims_validation.json", "draft_validation": "draft_validation.json",
                      "language_report": "language_report.json", "uncertainties": "uncertainties.json"},
        "sources": [{"source_id": s["source_id"], "file": s["name"], "sha256": s.get("sha256"),
                     "title": s.get("title"), "year": s.get("year"), "doi": s.get("doi"),
                     "parse_status": s.get("parse_status"), "ref_number": rmap.get(s["source_id"])} for s in sources],
        "coverage": em["coverage"],
        "mapped_ratio": st.get("mapped_ratio"),
        "strengths": st.get("strengths"),
        "limitations": claims.get("limitations") or [],
        "uncertainties": claims.get("uncertainties") or [],
        "partial_reasons": partial_reasons,
        "generated_at": now_iso(),
        "skill": SKILL,
        "run": {"word_count": st.get("words"), "mapped_sentences": st.get("mapped_sentences"),
                "substantive_sentences": st.get("substantive_sentences"), "markers": st.get("markers")},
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
                                  f"  - claims.json\n  - evidence_table.json / .csv / .md\n  - references.json / .md\n"
                                  f"  - evidence_map.json\n  - preserved_facts.json\n  - change_log.json\n\n详见 result.json。\n",
                                  encoding="utf-8")
            result[field] = fn
            result["artifacts"][field] = fn
    write_json(out / "result.json", result)

    print(f"RESULT: PASS status={status}")
    print("OUTPUT_FILES:", sorted(p.name for p in out.iterdir()))
    print(f"DRAFT: {st.get('words')} words | CLAIMS: {len(emap)} | EVIDENCE: {len(rows)} | REFS: {len(refs)} | "
          f"MAPPED: {st.get('mapped_sentences')}/{st.get('substantive_sentences')} | "
          f"FACTS: {len(facts)} (missing {missing_facts})")
    if partial_reasons:
        print("PARTIAL_REASONS:", partial_reasons)
    return 0


if __name__ == "__main__":
    sys.exit(main())
