#!/usr/bin/env python3
"""Step 1: read /input/input.json (or case.json) + materials for the drafting task."""
import argparse, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import draftlib as D


def find_material(base: Path, rel: str):
    name = Path(rel).name
    for cand in (base / rel, base / "materials" / rel, base / "materials" / name,
                 base.parent / "materials" / name, Path("/input/materials") / name, Path("/input") / name):
        if cand.exists():
            return cand
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    ap.add_argument("--work", default="")
    a = ap.parse_args()
    case_path = Path(a.case).resolve()
    case = json.loads(case_path.read_text(encoding="utf-8"))
    base = case_path.parent
    task = case.get("task") or ""
    plan = {"case_path": str(case_path), "case_id": case.get("case_id"), "question_id": case.get("question_id"),
            "task": task, "output_mode": case.get("output_mode"), "network": case.get("network") or case.get("network_policy"),
            "materials": [], "missing": [], "warnings": []}
    ranges = re.findall(r"(\d+)\s*[—\-–~至]\s*(\d+)\s*字", task)
    plan["word_range"] = [int(ranges[0][0]), int(ranges[0][1])] if ranges else None
    plan["language"] = "zh" if ("中文" in task or "讨论" in task) else "unknown"
    for rel in case.get("materials") or []:
        p = find_material(base, rel)
        if p is None:
            plan["missing"].append(rel)
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        info = {"declared": rel, "path": str(p), "bytes": len(text.encode("utf-8")),
                "cjk_chars": len(re.findall(r"[\u4e00-\u9fff]", text)),
                "lines": len(text.splitlines())}
        if p.suffix == ".json":
            try:
                obj = json.loads(text)
                info["json_top_keys"] = list(obj.keys()) if isinstance(obj, dict) else f"list[{len(obj)}]"
            except Exception as exc:  # noqa: BLE001
                plan["warnings"].append(f"{rel}: JSON not parseable: {exc}")
        plan["materials"].append(info)
    if not plan["materials"]:
        plan["warnings"].append("no material files found; only the task text is available")
    if plan["missing"]:
        plan["warnings"].append("declared materials missing: " + ", ".join(plan["missing"]))
    if not plan["word_range"]:
        plan["warnings"].append("word range not found in task; treat length as open target")
    if a.work:
        w = Path(a.work); w.mkdir(parents=True, exist_ok=True)
        (w / "case_plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(plan, ensure_ascii=False, indent=2))
    return 0 if not plan["missing"] else 2


if __name__ == "__main__":
    sys.exit(main())
