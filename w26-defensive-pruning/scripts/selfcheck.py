#!/usr/bin/env python3
"""Synthetic end-to-end self-test for the defensive-language editing Skill.

No case answers are included: the manuscript, record and revised text are invented.
Run: python3 selfcheck.py --work /tmp/defensive-skill-selfcheck
"""
import argparse, json, shutil, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import editlib as E

HERE = Path(__file__).resolve().parent

ORIGINAL = (
    "Compound X reduced tumour growth by 42% (p = 0.003) in mice [12]. "
    "It is important to note that these results may potentially suggest that all cancer types might benefit from this treatment. "
    "However, this conclusion cannot be generalised because the study was not powered to detect effects below 15% and diet was not recorded. "
    "Further research is needed."
)
REVISED = (
    "Compound X reduced tumour growth by 42% (p = 0.003) in mice [12]. "
    "The study was not powered to detect effects below 15%, and diet was not recorded."
)
EVIDENCE = (
    "# Research record\n\n- In a mouse tumour model, compound X reduced tumour growth by 42% (p = 0.003), n = 24 per group [12].\n"
    "- The study was not powered to detect effects below 15%.\n- Diet was not recorded.\n- No effect of sex was observed.\n"
)
EVIDENCE_JSON = {"key_findings": ["tumour growth reduced 42%, p = 0.003"],
                 "limitations": ["not powered below 15%", "diet not recorded"],
                 "negative_findings": ["no effect of sex"]}


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="/tmp/defensive-skill-selfcheck")
    a = ap.parse_args()
    w = Path(a.work)
    if w.exists():
        shutil.rmtree(w)
    (w / "materials").mkdir(parents=True)
    (w / "materials" / "original.txt").write_text(ORIGINAL, encoding="utf-8")
    (w / "materials" / "evidence.md").write_text(EVIDENCE, encoding="utf-8")
    (w / "materials" / "evidence.json").write_text(json.dumps(EVIDENCE_JSON, ensure_ascii=False, indent=2), encoding="utf-8")
    case = {"case_id": "SYN", "question_id": "DW02",
            "task": "请润色所附论文讨论，保留核心发现、关键比较和必要研究边界，交付完整修订正文。",
            "materials": ["materials/evidence.md", "materials/evidence.json", "materials/original.txt"]}
    (w / "case.json").write_text(json.dumps(case, ensure_ascii=False, indent=2), encoding="utf-8")

    # 0/1. read_case
    r = run([sys.executable, str(HERE / "read_case.py"), "--case", str(w / "case.json"), "--work", str(w)])
    assert r.returncode == 0, r.stdout + r.stderr
    plan = json.loads(r.stdout)
    assert plan["case_id"] == "SYN" and len(plan["materials"]) == 3 and not plan["missing"], plan
    print("PASS read_case: 3 materials resolved, task parsed")

    # 2. scan finds defensive candidates
    r = run([sys.executable, str(HERE / "defensive_scan.py"), "--original", str(w / "materials" / "original.txt"),
             "--evidence", str(w / "materials" / "evidence.md"), "--evidence", str(w / "materials" / "evidence.json"),
             "--out-json", str(w / "candidates.json"), "--out-md", str(w / "candidates.md")])
    assert r.returncode == 0, r.stderr
    rep = json.loads((w / "candidates.json").read_text())
    cats = set(rep["by_category"])
    for need in ("empty_hedge", "scope_then_retract", "boilerplate_future"):
        assert need in cats, (need, cats)
    assert rep["candidates"], rep
    print(f"PASS scan: {len(rep['candidates'])} candidate sentences, categories={sorted(cats)}")

    # 3. diff_audit on a faithful edit passes
    (w / "revised.txt").write_text(REVISED, encoding="utf-8")
    r = run([sys.executable, str(HERE / "diff_audit.py"), "--original", str(w / "materials" / "original.txt"),
             "--revised", str(w / "revised.txt"), "--evidence", str(w / "materials" / "evidence.md"),
             "--out-json", str(w / "audit.json"), "--out-md", str(w / "audit.md")])
    assert r.returncode == 0, r.stdout + r.stderr
    audit = json.loads((w / "audit.json").read_text())
    assert audit["ok"] and not audit["errors"], audit["errors"]
    assert "42%" in audit["numbers"]["revised"] and "p = 0.003" in audit["numbers"]["revised"]
    print("PASS diff_audit: numbers/citations/limitations preserved, faithful edit accepted")

    # 4. dropping a number or a reported limitation is caught
    bad1 = REVISED.replace("by 42% ", "")
    (w / "bad1.txt").write_text(bad1, encoding="utf-8")
    r = run([sys.executable, str(HERE / "diff_audit.py"), "--original", str(w / "materials" / "original.txt"),
             "--revised", str(w / "bad1.txt"), "--evidence", str(w / "materials" / "evidence.md")])
    assert r.returncode == 1 and "deleted" in r.stdout.lower(), r.stdout
    bad2 = REVISED.replace(", and diet was not recorded", "")
    (w / "bad2.txt").write_text(bad2, encoding="utf-8")
    r = run([sys.executable, str(HERE / "diff_audit.py"), "--original", str(w / "materials" / "original.txt"),
             "--revised", str(w / "bad2.txt"), "--evidence", str(w / "materials" / "evidence.md"),
             "--out-json", str(w / "bad2_audit.json")])
    assert r.returncode == 0
    a2 = json.loads((w / "bad2_audit.json").read_text())
    assert a2["warnings"], a2
    print("PASS diff_audit negatives: deleted number -> error; dropped reported limitation -> warning")

    # 5. unchanged text has no sentence ops
    (w / "same.txt").write_text(ORIGINAL, encoding="utf-8")
    r = run([sys.executable, str(HERE / "diff_audit.py"), "--original", str(w / "materials" / "original.txt"),
             "--revised", str(w / "same.txt"), "--evidence", str(w / "materials" / "evidence.md")])
    assert r.returncode == 0 and '"sentence_ops": 0' in r.stdout.replace("\n", " "), r.stdout
    print("PASS diff_audit unchanged: no edits, still valid")

    # 6. result contract
    (w / "changes.json").write_text(json.dumps([
        {"before": "It is important to note ... all cancer types might benefit",
         "after": "removed the inflated scope and retraction pair",
         "reason": "the record reports a mouse tumour model only", "material_id": "materials/evidence.md"},
        {"before": "Further research is needed.", "after": "removed",
         "reason": "no author recommendation in the materials", "material_id": "materials/evidence.md"}],
        ensure_ascii=False, indent=2), encoding="utf-8")
    (w / "evidence_map.json").write_text(json.dumps([
        {"material_id": "materials/evidence.md", "supports": "tumour growth reduced by 42% (p = 0.003)"},
        {"material_id": "materials/evidence.md", "supports": "study not powered below 15%; diet not recorded"}],
        ensure_ascii=False, indent=2), encoding="utf-8")
    r = run([sys.executable, str(HERE / "make_result.py"), "--case-json", str(w / "case.json"),
             "--revised", str(w / "revised.txt"), "--changes", str(w / "changes.json"),
             "--evidence-map", str(w / "evidence_map.json"), "--out", str(w / "result.json")])
    assert r.returncode == 0, r.stdout + r.stderr
    obj = json.loads((w / "result.json").read_text())
    assert obj["case_id"] == "SYN" and obj["result"]["text"] and obj["status"]["code"] == "success"
    assert len(obj["evidence"]) == 2 and len(obj["changes"]) == 2
    print("PASS make_result: output-contract v0.6 JSON valid")

    # 7. wrong material_id is rejected
    (w / "evidence_bad.json").write_text(json.dumps([{"material_id": "materials/ghost.md", "supports": "x"}]), encoding="utf-8")
    r = run([sys.executable, str(HERE / "make_result.py"), "--case-json", str(w / "case.json"),
             "--revised", str(w / "revised.txt"), "--evidence-map", str(w / "evidence_bad.json"),
             "--out", str(w / "result_bad.json")])
    assert r.returncode == 1, r.stdout
    print("PASS make_result negative: undeclared material_id rejected")
    print("SELFCHECK PASS (synthetic, no case answers)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
