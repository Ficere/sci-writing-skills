#!/usr/bin/env python3
"""Audit claim wording against the graded evidence strength and design.

Rules:
  R1 OVERCLAIM       strength weak/insufficient + a strong cue (proves/demonstrates/establishes/
                     causal/always/证明/必然…) -> error (rewrite with suggests/is consistent with)
  R2 UNDERCLAIM      strength strong + only hedge cues (may/might/suggests/可能/提示…) and no
                     strong cue -> warning (state the finding directly)
  R3 CAUSAL          causal wording (causes/leads to/results in/导致) with a claim whose strength
                     is not strong, or whose evidence design is not experimental -> warning/error
  R4 SCOPE           strength weak/insufficient without a caveat/qualifier -> warning
  R5 CONTRADICTION   evidence with support_scope=contradicts but wording asserts a positive
                     finding without acknowledging conflict -> warning

Run: python3 language_audit.py --work /app/work   (writes language_report.json)
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from skilllib import read_json, write_json  # noqa: E402

STRONG_CUES = [
    "proves", "prove", "proven", "demonstrates", "demonstrate", "demonstrated", "establishes",
    "established", "conclusively", "definitively", "definitive", "causal", "causes", "caused",
    "always", "never fails", "unambiguously", "undeniably", "without doubt",
    "证明", "证实", "必然", "确凿", "毫无疑问", "明确表明", "完全说明",
]
HEDGE_CUES = [
    "may", "might", "could", "suggests", "suggest", "suggested", "suggesting", "indicates", "indicated",
    "appears", "seems", "likely", "possibly", "probably", "tends to", "tend to", "is consistent with",
    "are consistent with", "preliminary", "potential", "potentially", "associated with", "correlat",
    "可能", "提示", "或许", "相关", "倾向于", "初步", "尚不清楚", "有待",
]
CAUSAL_CUES = [
    "causes", "caused by", "leads to", "led to", "results in", "resulted in", "drives", "driven by",
    "induces", "induced by", "导致", "引起", "促使", "造成",
]
NEGATION = ["not ", "no ", "cannot", "n't", "未", "不", "没有", "无法"]


def _hits(text, cues):
    low = f" {text.lower()} "
    found = []
    for c in cues:
        if c.lower().strip() in ("可能", "提示", "或许", "相关", "倾向于", "初步", "证明", "证实", "必然", "确凿",
                                 "毫无疑问", "明确表明", "完全说明", "导致", "引起", "促使", "造成", "尚不清楚", "有待", "未", "不", "没有", "无法"):
            if c in text:
                found.append(c)
        elif re.search(r"(?<![a-z])" + re.escape(c.lower()) + r"(?![a-z])", low):
            found.append(c)
    return found


def _negated(text, cue):
    low = text.lower()
    idx = low.find(cue.lower())
    if idx < 0:
        return False
    window = low[max(0, idx - 12):idx]
    return any(n in window for n in NEGATION)


def audit_claim(claim):
    text = f"{claim.get('draft_sentence') or ''} {claim.get('text') or ''}"
    strength = str(claim.get("strength") or "").lower()
    ctype = str(claim.get("type") or "").lower()
    ev = claim.get("evidence") or []
    scopes = [str(e.get("support_scope") or "").lower() for e in ev]
    flags = []

    def flag(rule, severity, matched, suggestion):
        flags.append({"claim_id": claim.get("id"), "rule": rule, "severity": severity,
                      "matched": matched, "sentence": (claim.get("draft_sentence") or claim.get("text") or "")[:240],
                      "suggestion": suggestion})

    strong = [c for c in _hits(text, STRONG_CUES) if not _negated(text, c)]
    hedges = _hits(text, HEDGE_CUES)
    causal = [c for c in _hits(text, CAUSAL_CUES) if not _negated(text, c)]
    if strength in ("weak", "insufficient") and strong:
        flag("R1_OVERCLAIM", "error", strong,
             "Replace strong wording with calibrated wording: proves→is consistent with, demonstrates→suggests, "
             "causes→is associated with; or raise the evidence strength if justified.")
    if strength == "strong" and hedges and not strong:
        flag("R2_UNDERCLAIM", "warning", hedges,
             "Evidence is graded strong: state the finding directly (shows/demonstrates) instead of may/suggests.")
    design = str(((claim.get("strength_rationale") or {}).get("design_grade")) or "").lower()
    if causal and not (strength == "strong" and design == "high"):
        flag("R3_CAUSAL", "warning" if strength == "moderate" and design in ("high", "moderate") else "error", causal,
             "Causal wording is not justified by this design/strength: use 'associated with'/'consistent with' or "
             "explicitly frame it as a hypothesis.")
    if strength in ("weak", "insufficient") and not str(claim.get("caveat") or "").strip():
        flag("R4_SCOPE", "warning", strength,
             "Add a caveat/scope qualifier (sample, design, population, replication) to claims graded weak/insufficient.")
    if "contradicts" in scopes and "conflict" not in (str(claim.get("caveat") or "") + " " + str(claim.get("text") or "")).lower() \
            and "矛盾" not in (claim.get("caveat") or "") and "conflict" not in (str(claim.get("text") or "")).lower():
        flag("R5_CONTRADICTION", "warning", "contradicts",
             "Evidence includes a contradicting source: acknowledge the conflict in the sentence or caveat "
             "and add a conflicts[] entry in claims.json.")
    return flags


def audit_claims(claims):
    flags = []
    for c in claims.get("claims") or []:
        flags.extend(audit_claim(c))
    return {"ok": not any(f["severity"] == "error" for f in flags), "flags": flags}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--claims", default="")
    args = ap.parse_args()
    work = Path(args.work)
    claims = read_json(Path(args.claims) if args.claims else work / "claims.json", {}) or {}
    rep = audit_claims(claims)
    rep["generated_for"] = str(Path(args.claims) if args.claims else work / "claims.json")
    write_json(work / "language_report.json", rep)
    print(f"LANGUAGE AUDIT: {'PASS' if rep['ok'] else 'FAIL'} ({len(rep['flags'])} flags; "
          f"{sum(1 for f in rep['flags'] if f['severity'] == 'error')} errors)")
    for f in rep["flags"][:30]:
        print(f"  [{f['severity']}] {f['claim_id']} {f['rule']}: {f['matched']} -> {f['suggestion']}")
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
