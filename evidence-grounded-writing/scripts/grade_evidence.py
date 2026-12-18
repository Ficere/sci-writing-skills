#!/usr/bin/env python3
"""Deterministic evidence-strength grading from structured rationale facts.

Rationale fields (all required in claims.json strength_rationale):
  design_grade : high | moderate | low | unclear
      high     = randomized controlled trial, meta-analysis / systematic review
      moderate = prospective cohort / controlled lab study / well-designed observational
      low      = case report/series, cross-sectional survey, small uncontrolled study, preprint only
      unclear  = design not stated or cannot be judged
  replication  : replicated | partial | single | unknown
  consistency  : consistent | mostly_consistent | mixed | unknown
  sample       : adequate | small | unknown
  limitations  : [at least one concrete limitation; >=2 subtracts 1 point]

Score = design(3/2/1/0) + replication(2/1/0/0) + consistency(2/1/0/0) + sample(1/0/0)
        - (1 if len(limitations) >= 2 else 0)
Grade: score >= 6 -> strong; 3..5 -> moderate; 1..2 -> weak; <= 0 -> insufficient.

Run: python3 grade_evidence.py --work /app/work   (writes evidence_grades.json)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from skilllib import read_json, write_json  # noqa: E402

DESIGN = {"high": 3, "moderate": 2, "low": 1, "unclear": 0}
REPLICATION = {"replicated": 2, "partial": 1, "single": 0, "unknown": 0}
CONSISTENCY = {"consistent": 2, "mostly_consistent": 1, "mixed": 0, "unknown": 0}
SAMPLE = {"adequate": 1, "small": 0, "unknown": 0}
ALLOWED = {"design_grade": list(DESIGN), "replication": list(REPLICATION),
           "consistency": list(CONSISTENCY), "sample": list(SAMPLE)}


def validate_rationale(r):
    """Return list of problems with a strength_rationale dict."""
    problems = []
    if not isinstance(r, dict):
        return ["strength_rationale must be an object with design_grade/replication/consistency/sample/limitations"]
    for key, allowed in ALLOWED.items():
        v = str(r.get(key) or "").strip().lower()
        if v not in allowed:
            problems.append(f"strength_rationale.{key} must be one of {allowed} (got {r.get(key)!r})")
    lim = r.get("limitations")
    if isinstance(lim, str):
        lim = [lim] if lim.strip() else []
    if not isinstance(lim, list) or not [x for x in lim if str(x).strip()]:
        problems.append("strength_rationale.limitations must list at least one concrete limitation")
    else:
        for x in lim:
            if len(str(x).strip()) < 8:
                problems.append(f"strength_rationale.limitations entry too short/generic: {x!r}")
    if r.get("design_note") is not None and not str(r.get("design_note")).strip():
        problems.append("strength_rationale.design_note is empty")
    return problems


def score(r):
    design = str((r or {}).get("design_grade") or "unclear").lower()
    replication = str((r or {}).get("replication") or "unknown").lower()
    consistency = str((r or {}).get("consistency") or "unknown").lower()
    sample = str((r or {}).get("sample") or "unknown").lower()
    lim = (r or {}).get("limitations") or []
    if isinstance(lim, str):
        lim = [lim]
    lim_n = len([x for x in lim if str(x).strip()])
    s = DESIGN.get(design, 0) + REPLICATION.get(replication, 0) + CONSISTENCY.get(consistency, 0) + \
        SAMPLE.get(sample, 0) - (1 if lim_n >= 2 else 0)
    return max(0, s)


def grade_from_score(s):
    if s >= 6:
        return "strong"
    if s >= 3:
        return "moderate"
    if s >= 1:
        return "weak"
    return "insufficient"


def grade_from_rationale(r):
    s = score(r)
    return grade_from_score(s), s


def explain(r):
    s = score(r)
    g = grade_from_score(s)
    return {
        "score": s, "grade": g,
        "design_grade": (r or {}).get("design_grade"), "replication": (r or {}).get("replication"),
        "consistency": (r or {}).get("consistency"), "sample": (r or {}).get("sample"),
        "limitations_count": len((r or {}).get("limitations") or []) if isinstance((r or {}).get("limitations"), list)
        else (1 if (r or {}).get("limitations") else 0),
        "rule": "strong>=6, moderate 3-5, weak 1-2, insufficient<=0",
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--claims", default="")
    args = ap.parse_args()
    work = Path(args.work)
    claims = read_json(Path(args.claims) if args.claims else work / "claims.json", {}) or {}
    out = []
    print("CLAIM   GIVEN       SUGGESTED   SCORE  DESIGN      REPL        CONSIST     SAMPLE   LIM")
    for c in claims.get("claims") or []:
        r = c.get("strength_rationale") or {}
        g, s = grade_from_rationale(r)
        exp = explain(r)
        out.append({"claim_id": c.get("id"), "given": c.get("strength"), "suggested": g, **exp,
                    "problems": validate_rationale(r)})
        print(f"{str(c.get('id')):7s} {str(c.get('strength')):11s} {g:11s} {s:5d}  "
              f"{str(r.get('design_grade')):11s} {str(r.get('replication')):11s} {str(r.get('consistency')):11s} "
              f"{str(r.get('sample')):8s} {exp['limitations_count']}")
    write_json(work / "evidence_grades.json", {"grades": out})
    mism = [x["claim_id"] for x in out if x["given"] != x["suggested"]]
    if mism:
        print("MISMATCH (update strength or rationale):", mism)
    return 0


if __name__ == "__main__":
    sys.exit(main())
