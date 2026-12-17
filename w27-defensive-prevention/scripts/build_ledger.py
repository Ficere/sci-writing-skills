#!/usr/bin/env python3
"""Step 2: turn evidence.json / evidence.md / outline.md into a claim ledger.

The ledger separates established facts (with numbers), design boundaries, real
limitations, negative results, mechanisms, author suggestions, and outline items
whose source status is unverified. It never invents an item that is not in the
given materials.

Usage: python3 build_ledger.py --case /input/input.json --out /app/work/ledger.json
"""
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import draftlib as D
from read_case import find_material


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    case_path = Path(a.case).resolve()
    case = json.loads(case_path.read_text(encoding="utf-8"))
    base = case_path.parent
    ev_json, ev_md, outline = None, "", ""
    for rel in case.get("materials") or []:
        p = find_material(base, rel)
        if p is None:
            continue
        name = p.name.lower()
        if name.endswith(".json") and "evidence" in name:
            try:
                ev_json = json.loads(p.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                pass
        elif name.endswith(".md") and "evidence" in name:
            ev_md = p.read_text(encoding="utf-8", errors="replace")
        elif "outline" in name:
            outline = p.read_text(encoding="utf-8", errors="replace")
    ledger = D.build_ledger(ev_json, ev_md, outline)
    summary = {"counts": {k: len(v) for k, v in ledger.items() if isinstance(v, list)},
               "outline_status": D.outline_status_counts(ledger), "numbers": ledger["numbers"]}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
