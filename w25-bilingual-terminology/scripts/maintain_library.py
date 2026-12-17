#!/usr/bin/env python3
"""Step 6: apply a request/fix plan to a library and write a new version.

Request file format:
  {"requests": [{"request_id": "C03-1", "title": "...", "ops": [
      {"op": "set_field", "term_id": "T-001", "field": "en", "value": "...", "reason": "..."},
      {"op": "merge_term", "from": "T-001B", "into": "T-001", "reason": "..."},
      {"op": "add_alias", "term_id": "T-002", "alias": "总孔容", "reason": "..."},
      {"op": "merge_source", "from": "S-08", "into": "S-01", "reason": "..."},
      {"op": "add_evidence", "evidence": {...}, "reason": "..."},
      {"op": "to_pending", "term_id": "T-009", "status_reason": "...", "reason": "..."}
  ]}]}
Every op is recorded in changes.json with before/after and a reason. Raw input
files are never modified: the new version goes to --outdir.
"""
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import termlib as T


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--library", required=True)
    ap.add_argument("--requests", required=True)
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--version", required=True)
    ap.add_argument("--case-id", default="")
    ap.add_argument("--mode", default="maintain")
    ap.add_argument("--date", default="")
    ap.add_argument("--actor", default="agent")
    ap.add_argument("--run-json", default="", help="optional JSON file with run metadata to append to run-log")
    ap.add_argument("--notes", default="")
    a = ap.parse_args()
    docs = T.read_library(a.library)
    missing = [k for k, v in docs.items() if v is None]
    if missing:
        print(json.dumps({"ok": False, "missing": missing}, ensure_ascii=False))
        return 2
    req_doc = json.loads(Path(a.requests).read_text(encoding="utf-8"))
    eng = T.ChangeEngine(docs, a.version, date=a.date or None, actor=a.actor)
    applied, skipped, failed = [], [], []
    for req in req_doc.get("requests") or []:
        rid = req.get("request_id") or ""
        for op in req.get("ops") or []:
            op = dict(op)
            op["reason"] = (f"[{rid}] " if rid else "") + (op.get("reason") or req.get("title") or "")
            try:
                note = eng.apply(True, op)
                applied.append({"request_id": rid, "op": op.get("op"), "note": note})
            except ValueError as exc:
                failed.append({"request_id": rid, "op": op.get("op"), "error": str(exc)})
    docs = eng.finish()
    if a.run_json:
        meta = json.loads(Path(a.run_json).read_text(encoding="utf-8"))
        docs["runlog"]["runs"].append(meta)
    if not docs["changes"].get("updated_at"):
        docs["changes"]["updated_at"] = T.utcnow()
    out = Path(a.outdir)
    T.write_library(out, docs)
    summary = T.build_summary(docs, case_id=a.case_id, mode=a.mode, notes=a.notes)
    (out / "summary.md").write_text(summary, encoding="utf-8")
    check = T.validate_library(docs)
    result = {"ok": check["ok"] and not failed, "version": a.version,
              "applied": applied, "failed": failed,
              "validation_errors": check["errors"], "warnings": check["warnings"],
              "stats": check["stats"], "outdir": str(out)}
    (out / "run-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
