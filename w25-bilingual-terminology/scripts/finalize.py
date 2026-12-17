#!/usr/bin/env python3
"""Step 7 gate: validate the six files, emit summary.md, print PASS/FAIL.

Usage:
  python3 finalize.py --library <dir> [--target 6] [--version 1.0.0] [--write-summary] [--case-id C02] [--mode build]
Exit code 0 = PASS, 1 = validation errors.
"""
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import termlib as T


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--library", required=True)
    ap.add_argument("--target", type=int, default=None)
    ap.add_argument("--version", default=None)
    ap.add_argument("--write-summary", action="store_true")
    ap.add_argument("--case-id", default="")
    ap.add_argument("--mode", default="build")
    ap.add_argument("--notes", default="")
    a = ap.parse_args()
    docs = T.read_library(a.library)
    res = T.validate_library(docs, target_count=a.target, require_version=a.version)
    if a.write_summary and not res["errors"]:
        Path(a.library, "summary.md").write_text(T.build_summary(docs, a.case_id, a.mode, a.notes), encoding="utf-8")
    # file-level gate: text files only, <= 50 files, <= 2MB (whole package is checked by selfcheck/probe)
    print(json.dumps({"result": "PASS" if res["ok"] else "FAIL", **res}, ensure_ascii=False, indent=2))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
