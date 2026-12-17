#!/usr/bin/env python3
"""Step 5: assemble and validate the run output JSON (output-contract v0.6).

Usage:
  python3 make_result.py --case-json /input/case.json --revised revised.txt \
    --changes changes.json --evidence-map evidence_map.json --out /app/output/result.json

changes.json: list of {before, after, reason, category, material_id}
evidence_map.json: list of {material_id, supports}
The contract is:
  {"case_id","result":{"text":...},"evidence":[{"material_id","supports"}],
   "changes":[],"status":{"code","reason"},"uncertainties":[]}
"""
import argparse, json, re, sys
from pathlib import Path

STATUS_OK = {"success", "partial", "unable_to_determine", "refused", "failed"}


def validate(obj, case, material_ids):
    errors = []
    if obj.get("case_id") != case.get("case_id"):
        errors.append(f"case_id {obj.get('case_id')!r} != {case.get('case_id')!r}")
    res = obj.get("result")
    if not isinstance(res, dict) or not (res.get("text") or "").strip():
        errors.append("result.text is empty")
    st = obj.get("status")
    if not isinstance(st, dict) or st.get("code") not in STATUS_OK:
        errors.append(f"bad status: {st!r}")
    elif st.get("code") != "success" and not (st.get("reason") or "").strip():
        errors.append("non-success status needs a concrete reason")
    ev = obj.get("evidence")
    if not isinstance(ev, list):
        errors.append("evidence must be a list")
    else:
        for i, e in enumerate(ev):
            if not e.get("material_id") or not e.get("supports"):
                errors.append(f"evidence[{i}] needs material_id and supports")
            elif material_ids and e["material_id"] not in material_ids:
                errors.append(f"evidence[{i}] material_id {e['material_id']!r} not declared in case.json")
    if not isinstance(obj.get("changes"), list):
        errors.append("changes must be a list")
    if not isinstance(obj.get("uncertainties"), list):
        errors.append("uncertainties must be a list")
    return errors


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case-json", required=True)
    ap.add_argument("--revised", required=True)
    ap.add_argument("--changes", default="")
    ap.add_argument("--evidence-map", default="")
    ap.add_argument("--status-code", default="success")
    ap.add_argument("--status-reason", default="")
    ap.add_argument("--uncertainties", default="")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    case = json.loads(Path(a.case_json).read_text(encoding="utf-8"))
    text = Path(a.revised).read_text(encoding="utf-8").strip()
    changes = json.loads(Path(a.changes).read_text(encoding="utf-8")) if a.changes and Path(a.changes).exists() else []
    ev = json.loads(Path(a.evidence_map).read_text(encoding="utf-8")) if a.evidence_map and Path(a.evidence_map).exists() else []
    unc = json.loads(Path(a.uncertainties).read_text(encoding="utf-8")) if a.uncertainties and Path(a.uncertainties).exists() else []
    obj = {"case_id": case.get("case_id"), "result": {"text": text}, "evidence": ev,
           "changes": changes, "status": {"code": a.status_code, "reason": a.status_reason},
           "uncertainties": unc}
    material_ids = set(case.get("materials") or [])
    errors = validate(obj, case, material_ids)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"ok": not errors, "errors": errors, "out": str(a.out),
                      "chars": len(text)}, ensure_ascii=False))
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
