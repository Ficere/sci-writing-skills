#!/usr/bin/env python3
"""Step 1: read /input/case.json and its materials; report what is actually available.

Works for the fixed cases (case.json + materials/evidence.md + materials/original.txt)
and for any equivalent layout: pass --case /input/case.json.
"""
import argparse, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import editlib as E


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    ap.add_argument("--work", default="")
    a = ap.parse_args()
    case_path = Path(a.case).resolve()
    case = json.loads(case_path.read_text(encoding="utf-8"))
    base = case_path.parent
    plan = {"case_path": str(case_path), "case_id": case.get("case_id"),
            "question_id": case.get("question_id"), "task": case.get("task"),
            "network": case.get("network"), "output_mode": case.get("output_mode"),
            "materials": [], "missing": [], "warnings": []}
    # case.json may declare materials relative to the case dir (materials/...) or /input/materials
    declared = case.get("materials") or []
    search_dirs = [base / "materials", base, base.parent / "materials", Path("/input/materials"), Path("/input")]
    for rel in declared:
        name = Path(rel).name
        found = None
        for d in search_dirs:
            cand = d / rel
            if cand.exists():
                found = cand
                break
            cand2 = d / name
            if cand2.exists():
                found = cand2
                break
        if found is None:
            plan["missing"].append(rel)
            continue
        text = found.read_text(encoding="utf-8", errors="replace")
        info = {"declared": rel, "path": str(found), "bytes": len(text.encode("utf-8")),
                "chars": len(text), "sentences": len(E.split_sentences(text)),
                "cjk_chars": len(re.findall(r"[\u4e00-\u9fff]", text)),
                "latin_words": E.word_count_en(text),
                "headings": re.findall(r"(?m)^#{1,4}\s+.+$", text)[:20]}
        plan["materials"].append(info)
    ev_text = ""
    for m in plan["materials"]:
        n = Path(m["path"]).name.lower()
        if "evidence" in n:
            ev_text += Path(m["path"]).read_text(encoding="utf-8", errors="replace")
    plan["evidence_chars"] = len(ev_text)
    if not plan["materials"]:
        plan["warnings"].append("no material files found; only the task text is available")
    if plan["missing"]:
        plan["warnings"].append("declared materials missing: " + ", ".join(plan["missing"]))
    task = case.get("task") or ""
    plan["word_target"] = re.findall(r"(\d+)\s*[—\-–~至]\s*(\d+)\s*(?:字|words?)", task)
    if not plan["word_target"]:
        plan["word_target"] = re.findall(r"（(\d+)[—\-–~](\d+)）", task)
    for m in plan["materials"]:
        t = Path(m["path"]).read_text(encoding="utf-8", errors="replace")
        hits = [k for k in ("保留", "不要修改", "不得修改", "锁定", "原样", "keep", "do not edit", "verbatim", "只改", "授权") if k in t]
        if hits:
            plan["warnings"].append(f"{m['declared']}: possible scope/authorization wording found: {hits}")
    if any(k in task for k in ("润色", "修改", "编辑", "revise", "edit", "polish")):
        plan["implied_mode"] = "revise"
    elif any(k in task for k in ("起草", "撰写", "draft", "write")):
        plan["implied_mode"] = "draft"
    else:
        plan["implied_mode"] = "unknown"
    if a.work:
        w = Path(a.work); w.mkdir(parents=True, exist_ok=True)
        (w / "case_plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(plan, ensure_ascii=False, indent=2))
    return 0 if not plan["missing"] else 2


if __name__ == "__main__":
    sys.exit(main())
