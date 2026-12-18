#!/usr/bin/env python3
"""End-to-end selfcheck on a SYNTHETIC writing case (not a hidden case).

Generates two fake sources (a randomized trial and a prospective cohort with a
nested case series), a writing task (discussion paragraph, word limit), a claim
list with 5 claims (strong/moderate/weak/insufficient + unsupported), a draft with
[n] citation markers, and runs:

  discover -> extract_sources -> check_claims -> validate_draft ->
  language_audit / grade_evidence -> assemble_outputs

Negative tests: non-verbatim quote, strength/rationale mismatch, overclaim,
status/scope mismatch, unknown source, ungrounded number, sentence missing from
draft, missing citation marker, citation mismatch, unsupported claim in draft,
unmapped numeric sentence, word-count violation, unused reference, assembly
refusal.

Usage: python3 selfcheck.py --work /tmp/write-selfcheck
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
from skilllib import norm_text, read_json, split_sentences, word_count, write_json  # noqa: E402

PY = sys.executable
CHECKS = {"pass": 0, "fail": []}


def check(cond, msg):
    if cond:
        CHECKS["pass"] += 1
        print(f"  PASS {msg}")
    else:
        CHECKS["fail"].append(msg)
        print(f"  FAIL {msg}")


def run(script, *args, expect=None):
    r = subprocess.run([PY, str(HERE / script), *[str(a) for a in args]], capture_output=True, text=True)
    out = (r.stdout or "") + (r.stderr or "")
    if expect is not None and r.returncode != expect:
        print(f"UNEXPECTED EXIT {r.returncode} (expected {expect}) for {script} {' '.join(map(str, args))}")
        print(out[-5000:])
    return r, out


S1 = """Synthetic Fed-Batch Trial of Protein Supplementation

Jane Doe, John Smith
Journal of Synthetic Evidence, 2024
doi:10.1234/synth.2024.001

Abstract
Protein supplementation is widely used in older adults. We conducted a randomized controlled trial (SYNTH-1) in 120 participants across three sites. At 12 weeks, 42% of participants in the fed-batch arm achieved the primary endpoint compared with 28% in the control arm (n = 120). In the membrane-target subgroup, a 3% non-significant difference was reported. The trial was single-blind and followed participants for 12 weeks.

Introduction
Protein supplementation may support muscle function in older adults. However, evidence from randomized trials is limited.

Methods
Participants aged 65 years or older were randomly assigned to fed-batch supplementation or control. The primary endpoint was change in gait speed at 12 weeks. Randomization was stratified by site.

Results
At 12 weeks, 42% of participants in the fed-batch arm achieved the primary endpoint compared with 28% in the control arm (n = 120). Improvement in the membrane-target subgroup was a 3% non-significant difference.

Discussion
The trial supports a benefit of fed-batch supplementation for the primary endpoint. The mechanism remains unclear, and the membrane-target subgroup analysis was underpowered.

Limitations
The trial was single-blind, enrolled 120 participants at three sites, and did not measure adherence directly.

References
1. Roe A. et al. (2021) Protein supplementation in older adults. J Synth Nutr 4: 10-18.
"""

S2 = """Prospective Cohort of Protein Supplementation and Secondary Outcomes

Maria Lee, Wei Chen
Journal of Synthetic Epidemiology, 2023
doi:10.1234/synth.2023.002

Abstract
We followed a prospective cohort of 2,400 adults for five years to examine secondary outcomes of protein supplementation. The fed-batch intervention was associated with a 15% lower risk of the secondary outcome (n = 2,400). A nested case series of 18 patients showed no benefit; its small size and single centre limit inference.

Methods
Adults aged 60 years or older were enrolled from 12 primary care centres. Supplementation status was self-reported at baseline and year one.

Results
The fed-batch intervention was associated with a 15% lower risk of the secondary outcome (n = 2,400). A nested case series of 18 patients showed no benefit; its small size and single centre limit inference.

Limitations
Supplementation status was self-reported, and residual confounding cannot be excluded. The nested case series was small and from a single centre.

References
1. Kim S. et al. (2020) Observational nutrition studies. J Synth Epidemiol 2: 5-12.
"""

Q1 = "At 12 weeks, 42% of participants in the fed-batch arm achieved the primary endpoint compared with 28% in the control arm (n = 120)."
Q2 = "The fed-batch intervention was associated with a 15% lower risk of the secondary outcome (n = 2,400)."
Q3 = "Improvement in the membrane-target subgroup was a 3% non-significant difference."
Q4 = "A nested case series of 18 patients showed no benefit; its small size and single centre limit inference."

C1 = "In the SYNTH-1 randomized trial, 42% of participants in the fed-batch arm achieved the primary endpoint compared with 28% in the control arm (n = 120) [1]."
C2 = "In a prospective cohort of 2,400 adults, the fed-batch intervention was associated with a 15% lower risk of the secondary outcome [2]."
C3 = "Improvement in the membrane-target subgroup was a 3% non-significant difference in the trial [1]."
C4 = "An 18-patient nested case series showed no benefit, but its small size and single centre limit inference [2]."
C5 = "The intervention reduces mortality in children under five."   # unsupported, not in draft

T1 = "Protein supplementation is increasingly used to support muscle function in older adults."
T2 = "These findings should be interpreted with caution because the evidence base mixes one single-blind trial, one observational cohort, and a very small case series."
T3 = "The available evidence is limited by self-reported exposure, single-centre case series, and underpowered subgroup analyses."


def make_claims(case_id, word_limit):
    return {
        "schema": "claims/v1",
        "case_id": case_id,
        "writing_task": {
            "genre": "discussion", "audience": "clinicians and nutrition researchers",
            "word_limit": word_limit, "language": "en", "deliverable_name": "draft.md",
            "required_sections": ["Discussion", "Limitations"],
        },
        "claims": [
            {"id": "C01", "text": "In the SYNTH-1 trial the primary endpoint was met by more participants on fed-batch supplementation.",
             "draft_sentence": C1, "section": "Discussion", "type": "empirical", "strength": "strong", "status": "supported",
             "strength_rationale": {"design_grade": "high", "replication": "single", "consistency": "consistent",
                                    "sample": "adequate", "design_note": "randomized controlled trial (SYNTH-1), 120 participants, three sites",
                                    "limitations": ["Single trial, single-blind, 12-week follow-up."]},
             "evidence": [{"source_id": "S01", "block": "", "quote": Q1, "support_scope": "supports",
                           "note": "Primary endpoint result of the randomized trial, with the control arm and n."}],
             "caveat": "Based on one single-blind trial."},
            {"id": "C02", "text": "A prospective cohort found lower risk of the secondary outcome with fed-batch supplementation.",
             "draft_sentence": C2, "section": "Discussion", "type": "comparative", "strength": "moderate", "status": "supported",
             "strength_rationale": {"design_grade": "moderate", "replication": "single", "consistency": "consistent",
                                    "sample": "adequate", "design_note": "prospective cohort of 2,400 adults",
                                    "limitations": ["Exposure was self-reported and residual confounding is possible."]},
             "evidence": [{"source_id": "S02", "block": "", "quote": Q2, "support_scope": "supports",
                           "note": "Cohort association for the secondary outcome; observational, not causal."}],
             "caveat": "Observational association; residual confounding cannot be excluded."},
            {"id": "C03", "text": "The membrane-target subgroup result was uncertain.",
             "draft_sentence": C3, "section": "Discussion", "type": "empirical", "strength": "weak", "status": "partially_supported",
             "strength_rationale": {"design_grade": "moderate", "replication": "single", "consistency": "mixed",
                                    "sample": "small", "design_note": "subgroup analysis of the same trial",
                                    "limitations": ["The membrane-target subgroup analysis was underpowered.",
                                                    "The subgroup difference was only 3% and non-significant."]},
             "evidence": [{"source_id": "S01", "block": "", "quote": Q3, "support_scope": "partially_supports",
                           "note": "The subgroup difference is small and non-significant; no subgroup claim can be made."}],
             "caveat": "Subgroup analysis was small and underpowered; do not generalize."},
            {"id": "C04", "text": "A nested case series found no benefit, with limited inference due to size and single centre.",
             "draft_sentence": C4, "section": "Discussion", "type": "empirical", "strength": "weak", "status": "supported",
             "strength_rationale": {"design_grade": "low", "replication": "single", "consistency": "mixed",
                                    "sample": "small", "design_note": "nested case series of 18 patients",
                                    "limitations": ["Nested case series included only 18 patients from a single centre."]},
             "evidence": [{"source_id": "S02", "block": "", "quote": Q4, "support_scope": "supports",
                           "note": "The case series reports no benefit and its own size/single-centre limits."}],
             "caveat": "Small single-centre case series; weak evidence that may reflect case selection."},
            {"id": "C05", "text": "The intervention reduces mortality in children under five.",
             "draft_sentence": C5,
             "section": "not in draft", "type": "clinical", "strength": "insufficient", "status": "unsupported",
             "in_draft": False, "evidence_gap": "No source enrolled children and no mortality data were reported.",
             "strength_rationale": {"design_grade": "unclear", "replication": "unknown", "consistency": "unknown",
                                    "sample": "unknown", "design_note": "no evidence in the supplied sources",
                                    "limitations": ["No pediatric participants were enrolled in either source."]},
             "evidence": []},
        ],
        "conflicts": [
            {"topic": "consistency of benefit between trial/cohort and the nested case series",
             "claim_ids": ["C01", "C02", "C04"],
             "description": "The trial and cohort report benefit for their endpoints, while the 18-patient nested case series reported no benefit.",
             "resolution": "Treat the case series as weak inconsistent evidence; its small size and single centre limit inference.",
             "sources": [{"source_id": "S01", "block": "", "quote": Q1},
                         {"source_id": "S02", "block": "", "quote": Q4}]}
        ],
        "substantive_exemptions": [T1, T2],
        "change_log": [
            {"action": "Framed the trial result as efficacy and the cohort result as observational association", "reason": "different designs; avoid causal wording for the cohort"},
            {"action": "Downgraded the subgroup claim to weak and kept a caveat", "reason": "underpowered subgroup, 3% non-significant difference"},
        ],
        "limitations": ["Synthetic selfcheck sources; not real evidence."],
        "uncertainties": ["No pediatric or mortality evidence was provided; therefore no such claim is made."],
    }


def make_draft():
    return f"""## Discussion

{T1} {C1} {C2} {C3} {C4} {T2}

## Limitations

{T3}
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="/tmp/write-selfcheck")
    args = ap.parse_args()
    base = Path(args.work)
    if base.exists():
        shutil.rmtree(base)
    base.mkdir(parents=True)
    case = base / "case"
    work = base / "work"
    out = base / "out"
    case.mkdir()
    work.mkdir()
    (case / "paper1.md").write_text(S1, encoding="utf-8")
    (case / "paper2.md").write_text(S2, encoding="utf-8")
    draft = make_draft()
    import re as _re
    wc = word_count(_re.sub(r"^\s*#.*$", "", draft, flags=_re.M))
    word_limit = wc
    write_json(case / "case.json", {
        "case_id": "SYNTH-WRITE-01",
        "task_instruction": "Synthetic selfcheck case (NOT a formal case). Write a discussion paragraph (~word limit) "
                            "with claims, evidence table and numbered citations from the two supplied sources.",
        "output_contract": {"case_id": "原样保留", "deliverable": "可编辑的目标文稿/结构化产物",
                            "preserved_facts": "数字、条件、术语和来源不可凭空改变",
                            "evidence_map": "关键论断到来源定位的映射",
                            "change_log": "修改动作、原因、人工确认项和未解决问题"},
        "source": {"title": "Synthetic writing case", "doi": None},
    })
    (case / "task.md").write_text(
        "# Synthetic evidence-based writing task (selfcheck)\n\n"
        f"- Genre: discussion paragraph for clinicians; about {word_limit} words (80%-115% accepted).\n"
        "- Write claims with: claim sentence, type, graded strength (grade_evidence.py rubric), status, and evidence\n"
        "  items whose quote is verbatim from the source and whose block id is the source paragraph.\n"
        "- Draft sentences must carry [n] citation markers matching references.json; every numeric fact must be cited.\n"
        "- Weak/insufficient evidence needs a caveat; unsupported claims stay out of the draft.\n"
        "- Record conflicting evidence and uncertainties.\n", encoding="utf-8")

    print("== extraction ==")
    r, o = run("probe_env.py", "--work", work, expect=0)
    r, o = run("discover_input.py", "--input", case, "--work", work, expect=0)
    manifest = read_json(work / "input_manifest.json", {})
    check(manifest.get("case_id") == "SYNTH-WRITE-01", "case_id discovered")
    check("deliverable" in manifest.get("output_contract", {}), "output_contract discovered")
    r, o = run("extract_sources.py", "--input", case, "--work", work, expect=0)
    sources = read_json(work / "sources.json", [])
    blocks = read_json(work / "blocks.json", [])
    check(len(sources) == 2, f"two sources extracted ({[s['name'] for s in sources]})")
    check(all(s.get("parse_status") == "ok" for s in sources), "both sources parsed ok")
    check(all(s.get("doi") and s.get("year") and s.get("title") for s in sources),
          f"source metadata extracted (dois={[s.get('doi') for s in sources]}, years={[s.get('year') for s in sources]})")
    check(all(s.get("reference_count", 0) >= 1 for s in sources),
          f"reference lists parsed ({[s.get('reference_count') for s in sources]})")
    s1 = next(s for s in sources if s["name"] == "paper1.md")
    s2 = next(s for s in sources if s["name"] == "paper2.md")
    check("randomized controlled trial" in (s1.get("study_design_hints") or []), "trial design hint detected")
    check("cohort" in (s2.get("study_design_hints") or []), "cohort design hint detected")
    check(any(x.get("formula") == "" for x in []) or any(b["source_id"] == s1["source_id"] and "42%" in b["text"] for b in blocks),
          "trial text block-anchored")

    print("== claims validation ==")
    claims = make_claims("SYNTH-WRITE-01", word_limit)
    # resolve block ids for quotes from the extracted blocks
    from skilllib import find_quote
    for c in claims["claims"]:
        for e in c.get("evidence") or []:
            sbs = [b for b in blocks if b["source_id"] == e["source_id"]]
            res = find_quote(sbs, e["quote"])
            assert res.get("ok"), f"selfcheck quote not found: {e['quote'][:60]}"
            e["block"] = res["block_id"]
    for cf in claims["conflicts"]:
        for e in cf["sources"]:
            res = find_quote([b for b in blocks if b["source_id"] == e["source_id"]], e["quote"])
            e["block"] = res["block_id"]
    write_json(work / "claims.json", claims)
    (work / "draft.md").write_text(draft, encoding="utf-8")
    r, o = run("check_claims.py", "--work", work, expect=0)
    cv = read_json(work / "claims_validation.json", {})
    check(cv.get("ok") is True, f"positive claims pass ({cv.get('stats')})")
    refs = read_json(work / "references.json", [])
    rmap = (read_json(work / "reference_map.json", {}) or {}).get("source_id_to_number", {})
    check(len(refs) == 2 and rmap.get(s1["source_id"]) == 1 and rmap.get(s2["source_id"]) == 2,
          f"references numbered ({rmap})")
    check(all(r.get("metadata_status") == "complete" for r in refs),
          f"reference metadata complete ({[(r['ref_number'], r['metadata_status'], r['missing_fields']) for r in refs]})")

    def expect_claims_fail(mutate, code, label):
        bad = copy.deepcopy(claims)
        mutate(bad)
        p = work / "claims_bad.json"
        write_json(p, bad)
        r2, o2 = run("check_claims.py", "--work", work, "--claims", p, expect=1)
        cv2 = read_json(work / "claims_validation.json", {})
        codes = [e["code"] for e in cv2.get("errors", [])]
        check(r2.returncode == 1 and code in codes, f"negative: {label} -> {code}")

    expect_claims_fail(lambda p: p["claims"][0]["evidence"][0].update({"quote": "A sentence that is not in the trial paper."}),
                       "evidence_quote_not_found", "non-verbatim quote")
    expect_claims_fail(lambda p: p["claims"][0].update({"strength": "weak"}), "strength_mismatch", "strength/rationale mismatch")
    expect_claims_fail(lambda p: p["claims"][2].update({"draft_sentence": C3.replace("was a 3%", "proves a 3%")}),
                       "R1_OVERCLAIM", "overclaim on weak evidence")
    expect_claims_fail(lambda p: p["claims"][0]["evidence"][0].update({"support_scope": "partially_supports"}),
                       "status_scope", "supported status with only partial support")
    expect_claims_fail(lambda p: p["claims"][1]["evidence"][0].update({"source_id": "S99"}),
                       "evidence_source_unknown", "unknown source")
    expect_claims_fail(lambda p: p["claims"][1].update({"draft_sentence": C2.replace("15%", "55%")}),
                       "number_ungrounded", "ungrounded number in claim")
    expect_claims_fail(lambda p: p["claims"][4].update({"in_draft": True}), "unsupported_in_draft",
                       "unsupported claim asserted in draft")
    # restore
    write_json(work / "claims.json", claims)
    r, o = run("check_claims.py", "--work", work, expect=0)

    print("== draft validation ==")
    r, o = run("validate_draft.py", "--work", work, expect=0)
    dv = read_json(work / "draft_validation.json", {})
    check(dv.get("ok") is True, f"positive draft passes (mapped {dv.get('stats', {}).get('mapped_sentences')}/"
                               f"{dv.get('stats', {}).get('substantive_sentences')}, words={dv.get('stats', {}).get('words')})")
    check(dv.get("stats", {}).get("mapped_ratio", 0) >= 0.8, "mapped ratio >= 0.8")
    check(dv.get("stats", {}).get("markers") == [1, 2], "both references cited")

    def expect_draft_fail(new_draft, code, label, claims_mutator=None):
        bad_claims = copy.deepcopy(claims)
        if claims_mutator:
            claims_mutator(bad_claims)
        write_json(work / "claims.json", bad_claims)
        run("check_claims.py", "--work", work, expect=0)
        p = work / "draft_bad.md"
        p.write_text(new_draft, encoding="utf-8")
        r2, o2 = run("validate_draft.py", "--work", work, "--draft", p, expect=1)
        dv2 = read_json(work / "draft_validation.json", {})
        codes = [e["code"] for e in dv2.get("errors", [])]
        check(r2.returncode == 1 and code in codes, f"negative: {label} -> {code}")
        write_json(work / "claims.json", claims)
        run("check_claims.py", "--work", work, expect=0)

    expect_draft_fail(draft.replace(C2, "The cohort found a lower risk of the secondary outcome [2]."),
                      "claim_sentence_missing", "claim sentence missing from draft")
    expect_draft_fail(draft.replace(C2, C2.replace(" [2]", "")), "missing_citation", "missing citation marker",
                      lambda p: p["claims"][1].update({"draft_sentence": C2.replace(" [2]", "")}))
    expect_draft_fail(draft.replace(C2, C2.replace("[2]", "[1]")), "citation_mismatch",
                      "citation marker cites the wrong source",
                      lambda p: p["claims"][1].update({"draft_sentence": C2.replace("[2]", "[1]")}))

    def no_markers(t):
        return t.replace(" [1]", "").replace(" [2]", "")

    stripped_draft = draft
    for old in (C1, C2, C3, C4):
        stripped_draft = stripped_draft.replace(old, no_markers(old))

    def strip_markers(p):
        for i, old in enumerate((C1, C2, C3, C4)):
            p["claims"][i].update({"draft_sentence": no_markers(old)})
    expect_draft_fail(stripped_draft, "missing_citation", "citations removed", strip_markers)
    expect_draft_fail(draft.replace(T2, T2 + " About 79% of patients experienced fatigue."),
                      "unmapped_numeric_sentence", "unmapped numeric sentence")
    expect_draft_fail(draft.replace(T2, T2 + " " + " ".join(["This sentence adds extra words."] * 40)),
                      "word_count", "draft exceeds word limit")
    expect_draft_fail(draft.replace(T2, T2 + " " + C5), "unsupported_in_draft",
                      "unsupported claim sentence inserted")
    # unused reference: a reference listed but never cited
    refs_orig = (work / "references.json").read_text(encoding="utf-8")
    rmap_orig = (work / "reference_map.json").read_text(encoding="utf-8")
    extra = read_json(work / "references.json", [])
    extra.append({"ref_number": 3, "ref_id": "R03", "source_id": "S03", "file": "ghost.pdf",
                  "metadata_status": "complete", "missing_fields": []})
    write_json(work / "references.json", extra)
    write_json(work / "reference_map.json", {"source_id_to_number": {**rmap, "S03": 3}})
    (work / "draft_bad.md").write_text(draft, encoding="utf-8")
    r2, o2 = run("validate_draft.py", "--work", work, "--draft", work / "draft_bad.md", expect=1)
    dv2 = read_json(work / "draft_validation.json", {})
    check(r2.returncode == 1 and "unused_reference" in [e["code"] for e in dv2.get("errors", [])],
          "negative: unused reference -> unused_reference")
    (work / "references.json").write_text(refs_orig, encoding="utf-8")
    (work / "reference_map.json").write_text(rmap_orig, encoding="utf-8")
    (work / "draft.md").write_text(draft, encoding="utf-8")
    run("check_claims.py", "--work", work, expect=0)
    r, o = run("validate_draft.py", "--work", work, expect=0)

    print("== language audit + grading CLI ==")
    r, o = run("language_audit.py", "--work", work, expect=0)
    lr = read_json(work / "language_report.json", {})
    check(lr.get("ok") is True and not [f for f in lr.get("flags", []) if f["severity"] == "error"],
          f"language audit passes ({len(lr.get('flags', []))} flags)")
    r, o = run("grade_evidence.py", "--work", work, expect=0)
    eg = read_json(work / "evidence_grades.json", {})
    grades = {g["claim_id"]: g["grade"] for g in eg.get("grades", [])}
    check(grades.get("C01") == "strong" and grades.get("C02") == "moderate" and grades.get("C03") == "weak"
          and grades.get("C05") == "insufficient", f"deterministic grades {grades}")

    print("== assemble ==")
    r, o = run("assemble_outputs.py", "--input", case, "--work", work, "--output", out, expect=0)
    res = read_json(out / "result.json", {})
    check(res.get("status") in ("ok", "partial"), f"result status={res.get('status')}")
    check(res.get("case_id") == "SYNTH-WRITE-01", "result has case_id")
    for k in ("deliverable", "preserved_facts", "evidence_map", "change_log"):
        check(bool(res.get(k)) and (out / str(res[k])).exists(), f"contract field {k} -> {res.get(k)}")
    for fn in ("draft.md", "claims.json", "evidence_table.json", "evidence_table.csv", "evidence_table.md",
               "references.json", "references.md", "evidence_map.json", "preserved_facts.json", "change_log.json",
               "run_report.md", "uncertainties.json"):
        check((out / fn).exists(), f"output artifact {fn}")
    em = read_json(out / "evidence_map.json", {})
    check(em.get("coverage", {}).get("claims") == 5 and em.get("coverage", {}).get("evidence_rows") == 4,
          f"evidence map coverage {em.get('coverage')}")
    pf = read_json(out / "preserved_facts.json", {})
    check(pf.get("numeric_facts_total", 0) >= 5 and pf.get("numeric_facts_missing") == 0,
          f"numeric facts grounded ({pf.get('numeric_facts_total')} facts, missing {pf.get('numeric_facts_missing')})")
    et = read_json(out / "evidence_table.json", {})
    check(len(et.get("rows", [])) == 4 and all(r.get("quote") and r.get("locator") for r in et.get("rows", [])),
          "evidence table rows have verbatim quotes and locators")
    unc = read_json(out / "uncertainties.json", {})
    check(any(x.get("claim_id") == "C05" for x in unc.get("claims_not_in_draft", [])),
          "unsupported claim recorded as not in draft")

    print("== assemble refuses invalid draft ==")
    work_bad = base / "work_bad"
    shutil.copytree(work, work_bad)
    dvb = read_json(work_bad / "draft_validation.json", {})
    dvb["ok"] = False
    write_json(work_bad / "draft_validation.json", dvb)
    out_bad = base / "out_bad"
    r, o = run("assemble_outputs.py", "--input", case, "--work", work_bad, "--output", out_bad, expect=1)
    check(read_json(out_bad / "result.json", {}).get("status") == "failed", "assemble refuses invalid draft")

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
