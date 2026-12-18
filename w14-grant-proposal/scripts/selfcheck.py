#!/usr/bin/env python3
"""End-to-end self-check on a synthetic grant-proposal case (NOT a hidden case).

Usage:
    python3 scripts/selfcheck.py --work /app/work [--examples examples]

Runs the real pipeline: read_case -> evidence -> validate -> assemble, on
examples/synthetic_case/input (invented paper), then runs negative tests that
each break one rule and asserts validate.py reports the expected violation code.
Also verifies determinism and that assemble refuses a stale validation.
Exit 0 only when every check passes. Synthetic outputs are marked as examples.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, cond: bool, detail: str = "") -> bool:
    RESULTS.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + ((" — " + detail) if detail else ""))
    return bool(cond)


def run(script: str, *args: str) -> subprocess.CompletedProcess:
    cmd = [sys.executable, str(HERE / script), *args]
    return subprocess.run(cmd, capture_output=True, text=True)


def jload(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def jdump(p: Path, obj):
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--examples", default=str(ROOT / "examples"))
    a = ap.parse_args()
    work = Path(a.work)
    ex = Path(a.examples)
    syn = ex / "synthetic_case"
    if not (syn / "input" / "case.json").is_file():
        print("ERROR: synthetic case missing at", syn); return 2
    base = work / "_selfcheck"
    if base.exists():
        shutil.rmtree(base)
    run_dir = base / "run"
    inp = run_dir / "input"
    wdir = run_dir / "work"
    out = run_dir / "output"
    shutil.copytree(syn / "input", inp)
    wdir.mkdir(parents=True)

    # ---- step 0/1/2 ----
    r = run("probe_env.py", "--work", str(wdir))
    check("probe_env runs", r.returncode == 0, (r.stdout or r.stderr).strip().splitlines()[-1] if (r.stdout or r.stderr) else "")
    r = run("read_case.py", "--input", str(inp), "--work", str(wdir))
    check("read_case runs", r.returncode == 0, r.stdout.strip().splitlines()[0] if r.stdout.strip() else r.stderr[-300:])
    brief = jload(wdir / "case_brief.json")
    check("brief sections=7", len(brief["sections"]) == 7, str([s["id"] for s in brief["sections"]]))
    check("brief draft range parsed", brief["draft_char_range"] == [1600, 2600], str(brief["draft_char_range"]))
    check("brief planning months/cap", brief["planning_months"] == 12 and brief["planning_unit_cap"] == 100,
          f"{brief['planning_months']}/{brief['planning_unit_cap']}")
    check("brief goals/risks/confirmations minimums",
          (brief["goals_count"], brief["risks_min"], brief["confirmations_min"]) == (3, 3, 2),
          str((brief["goals_count"], brief["risks_min"], brief["confirmations_min"])))
    check("brief flags applicant/funder not supplied",
          brief["applicant_owned_preliminary_results_supplied"] is False
          and brief["actual_funder_notice_supplied"] is False)
    r = run("evidence.py", "--work", str(wdir))
    cards = jload(wdir / "evidence_cards.json")
    check("evidence cards built", r.returncode == 0 and len(cards) >= 5, f"{len(cards)} cards")
    check("digest written", (wdir / "evidence_digest.md").is_file())

    # ---- resolve draft placeholders {{EV:<substring>}} -> [@EV-xxx] ----
    tpl = (syn / "draft_template.md").read_text(encoding="utf-8")

    def repl(m):
        sub = m.group(1)
        for c in cards:
            if sub in c.get("quote", ""):
                return f"[@{c['id']}]"
        raise SystemExit(f"placeholder not found in any evidence card: {sub!r}")

    draft = re.sub(r"\{\{EV:([^}]+)\}\}", repl, tpl)
    (wdir / "grant_draft.md").write_text(draft, encoding="utf-8")
    shutil.copyfile(syn / "plan.json", wdir / "plan.json")
    check("no unresolved {{EV:}} placeholders", "{{EV:" not in draft)

    # ---- positive validate ----
    r = run("validate.py", "--work", str(wdir))
    v = jload(wdir / "validation.json") if (wdir / "validation.json").is_file() else {}
    vcodes = {x["code"] for x in v.get("violations", [])}
    check("validate PASS", r.returncode == 0 and v.get("status") == "PASS",
          f"rc={r.returncode} violations={sorted(vcodes)}")
    if vcodes:
        print(r.stdout[-3000:])
        print("---- draft CJK stats:", v.get("stats", {}).get("total_cjk"),
              v.get("stats", {}).get("sections"))
    st = v.get("stats", {})
    check("draft CJK in 1600-2600", 1600 <= st.get("total_cjk", 0) <= 2600, str(st.get("total_cjk")))
    check("seven sections all substantive",
          all(s["cjk"] >= 100 for s in st.get("sections", {}).values()),
          str({k: x["cjk"] for k, x in st.get("sections", {}).items()}))
    check("all paragraphs anchored", st.get("anchored_paragraphs") == st.get("paragraphs"),
          f"{st.get('anchored_paragraphs')}/{st.get('paragraphs')}")
    check("claims extracted", st.get("claims", 0) >= 14, str(st.get("claims")))
    check("plan counts (3 goals, 3 WPs, 4 risks, 3 confirmations, 3 gaps)",
          (st.get("goals"), st.get("workpackages"), st.get("risks"), st.get("confirmations"),
           st.get("gaps")) == (3, 3, 4, 3, 3),
          str((st.get("goals"), st.get("workpackages"), st.get("risks"),
               st.get("confirmations"), st.get("gaps"))))
    check("planning units sum 90 <= 100", st.get("units_sum") == 90, str(st.get("units_sum")))
    check("evidence cards used >= 4", st.get("evidence_cards_used", 0) >= 4, str(st.get("evidence_cards_used")))
    emap = jload(wdir / "evidence_map.json")
    check("evidence_map has paragraph->anchor->quote",
          len(emap.get("paragraphs", [])) == st.get("paragraphs") and len(emap.get("claims", [])) >= 14
          and all(c.get("quote") and c.get("locator") for c in emap.get("cards", [])))
    check("audit report written", (wdir / "audit_report.md").is_file()
          and "Audit report" in (wdir / "audit_report.md").read_text(encoding="utf-8"))

    # ---- determinism ----
    w_cmp = base / "det"
    shutil.copytree(wdir, w_cmp)
    for f in ("evidence_cards.json", "validation.json", "evidence_map.json", "audit_report.md"):
        (w_cmp / f).unlink(missing_ok=True)
    run("evidence.py", "--work", str(w_cmp))
    run("validate.py", "--work", str(w_cmp), "--quiet")
    same_cards = jload(w_cmp / "evidence_cards.json") == cards
    same_val = jload(w_cmp / "validation.json") == v
    check("deterministic evidence_cards", same_cards)
    check("deterministic validation", same_val)

    # ---- assemble ----
    r = run("assemble.py", "--work", str(wdir), "--output", str(out))
    check("assemble PASS", r.returncode == 0, r.stdout.strip().splitlines()[0] if r.stdout.strip() else r.stderr[-300:])
    files = {p.name for p in out.iterdir() if p.is_file()}
    expected = {"grant_draft.md", "grant_draft_appendix.md", "evidence_map.json",
                "consistency_matrix.json", "planning_units.json", "risks.json",
                "confirmations.json", "gaps.json", "preserved_facts.json",
                "change_log.json", "audit_report.md", "result.json"}
    check("all 12 deliverables present & non-empty",
          expected <= files and all((out / f).stat().st_size > 0 for f in expected),
          f"missing={sorted(expected - files)}")
    result = jload(out / "result.json")
    contract = brief["output_contract"]
    check("result has case_id + every contract key",
          result.get("case_id") == brief["case_id"] and all(k in result for k in contract),
          f"keys={sorted(set(contract) - set(result))}")
    check("result deliverable -> grant_draft.md", result.get("deliverable") == "grant_draft.md",
          str(result.get("deliverable")))
    check("result status honest", result.get("status") in ("ok", "ok_with_notes", "partial"),
          str(result.get("status")))
    check("result uncertainty lists gaps+confirmations",
          len(result.get("uncertainty", {}).get("gaps", [])) == 3
          and len(result.get("uncertainty", {}).get("open_confirmations", [])) == 3)
    check("deliverable draft keeps all 7 sections",
          all(f"## {s['title']}" in (out / "grant_draft.md").read_text(encoding="utf-8")
              for s in brief["sections"]))
    check("boundary statement inserted in output draft",
          "材料边界与状态说明" in (out / "grant_draft.md").read_text(encoding="utf-8"))
    pf = jload(out / "preserved_facts.json")
    check("preserved_facts has numeric facts + terminology",
          len(pf.get("numeric_facts", [])) >= 3 and len(pf.get("terminology", [])) >= 10,
          f"{len(pf.get('numeric_facts', []))} facts, {len(pf.get('terminology', []))} terms")
    cl = jload(out / "change_log.json")
    check("change_log has actions + unresolved + human_confirmations",
          len(cl.get("actions", [])) >= 5 and len(cl.get("unresolved", [])) >= 3
          and len(cl.get("human_confirmations", [])) >= 2)
    cm = jload(out / "consistency_matrix.json")
    pu = jload(out / "planning_units.json")
    check("matrix has 3 goals each with WP/M/I",
          len(cm.get("goals", [])) == 3 and all(
              g["workpackages"] and g["milestones"] and g["indicators"] for g in cm["goals"]))
    check("planning_units sum 90 within cap", pu.get("sum") == 90 and pu.get("within_cap") is True)

    # ---- stale validation refusal ----
    w_stale = base / "stale"
    shutil.copytree(wdir, w_stale)
    (w_stale / "grant_draft.md").write_text(
        (w_stale / "grant_draft.md").read_text(encoding="utf-8") + "\n补充一段。\n", encoding="utf-8")
    r = run("assemble.py", "--work", str(w_stale), "--output", str(base / "stale_out"))
    check("assemble refuses stale validation", r.returncode != 0 and "changed after validate" in (r.stdout + r.stderr),
          (r.stdout + r.stderr).strip()[:120])

    # ---- negative tests ----
    def make_neg(name):
        w2 = base / ("neg_" + name)
        shutil.copytree(wdir, w2)
        return w2

    def neg(name, mutate, expected):
        w2 = make_neg(name)
        mutate(w2)
        rr = run("validate.py", "--work", str(w2), "--quiet")
        vv = jload(w2 / "validation.json")
        got = {x["code"] for x in vv.get("violations", [])}
        check(f"NEG {name}: {expected}", rr.returncode == 1 and expected in got,
              f"rc={rr.returncode} got={sorted(got)[:6]}")

    def dtext(w2):
        return (w2 / "grant_draft.md").read_text(encoding="utf-8")

    def dset(w2, t):
        (w2 / "grant_draft.md").write_text(t, encoding="utf-8")

    def pget(w2):
        return jload(w2 / "plan.json")

    def pset(w2, p):
        jdump(w2 / "plan.json", p)

    neg("invented_number", lambda w: dset(w, dtext(w).replace("87.3%", "99.9%", 1)), "E_UNSOURCED_NUMBER")
    neg("missing_section", lambda w: dset(w, dtext(w).replace("## 创新点", "## 其他内容", 1)),
        "E_MISSING_SECTION")
    neg("banned_overclaim", lambda w: dset(
        w, dtext(w).replace("## 研究目标\n", "## 研究目标\n\n本研究达到国际领先水平。[@G1]\n", 1)),
        "E_OVERCLAIM")
    neg("unanchored_paragraph", lambda w: dset(
        w, dtext(w).replace("## 研究内容\n", "## 研究内容\n\n该体系还具有成本优势与产业前景。\n\n", 1)),
        "E_UNANCHORED_PARAGRAPH")
    neg("unknown_anchor", lambda w: dset(w, dtext(w).replace("[@G1]", "[@G9]", 1)), "E_UNKNOWN_ANCHOR")

    def m_units(w):
        p = pget(w)
        p["workpackages"][1]["units"] = 60
        pset(w, p)
    neg("units_over_cap", m_units, "E_UNITS_OVER_CAP")

    def m_quote(w):
        cs = jload(w / "evidence_cards.json")
        for c in cs:
            if c["id"] == emap["cards"][0]["id"]:
                c["quote"] = c["quote"] + "（篡改）"
        jdump(w / "evidence_cards.json", cs)
    neg("quote_tampered", m_quote, "E_QUOTE_NOT_IN_SOURCE")

    def m_confirm(w):
        p = pget(w)
        for c in p["confirmations"]:
            c["question"] = "需要确认样品批次与仪器校准记录是否齐全？"
            c["why"] = "缺少记录会影响数据可比性。"
            c["owner"] = "实验员"
            c["topic"] = "quality"
        pset(w, p)
    neg("no_applicant_confirmation", m_confirm, "E_CONF_APPLICANT")

    neg("applicant_ownership", lambda w: dset(
        w, dtext(w).replace("## 研究内容\n", "## 研究内容\n\n申请人已完成全部前期实验并取得稳定结果。[@G1]\n\n", 1)),
        "E_APPLICANT_OWNERSHIP")
    neg("missing_gaps", lambda w: pset(w, {**pget(w), "gaps": []}), "E_GAPS_MISSING")

    def m_ind(w):
        p = pget(w)
        p["indicators"][0]["status"] = "achieved"
        pset(w, p)
    neg("indicator_as_achieved", m_ind, "E_I_STATUS")

    def m_risk(w):
        p = pget(w)
        p["risks"][0].pop("alternative", None)
        pset(w, p)
    neg("risk_without_alternative", m_risk, "E_RISK_NO_ALTERNATIVE")

    def m_goals(w):
        p = pget(w)
        p["goals"] = p["goals"][:2]
        pset(w, p)
    neg("goal_count", m_goals, "E_GOALS_COUNT")

    # ---- ship example output (clearly marked synthetic) ----
    ex_out = ex / "example_output"
    if ex_out.exists():
        shutil.rmtree(ex_out)
    ex_out.mkdir(parents=True)
    for f in expected:
        shutil.copyfile(out / f, ex_out / f)
    (ex_out / "README.md").write_text(
        "# Example output (SYNTHETIC — self-check fixture, NOT a hidden/formal case result)\n\n"
        "Produced by `python3 scripts/selfcheck.py --work <work>` from "
        "`examples/synthetic_case/` (an invented paper about a pectin-derived separator coating).\n"
        "It demonstrates the interface and full flow only; it is not a prepared answer for any "
        "platform case.\n", encoding="utf-8")

    # ---- summary ----
    passed = sum(1 for _, ok, _ in RESULTS if ok)
    total = len(RESULTS)
    print(f"\nRESULT: {'PASS' if passed == total else 'FAIL'} ({passed}/{total} checks)")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
