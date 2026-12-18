#!/usr/bin/env python3
"""Assemble final deliverables into /app/output after validate.py PASS.

Usage:
    python3 scripts/assemble.py --work /app/work --output /app/output

Reads: work/case_brief.json, plan.json, grant_draft.md, validation.json,
       evidence_map.json, evidence_cards.json, materials_index.json
Writes (output dir):
    grant_draft.md            editable seven-section draft (+ boundary note)
    grant_draft_appendix.md   matrix / units / risks / confirmations / gaps / sources
    evidence_map.json         paragraph→element→evidence (three-level map)
    consistency_matrix.json   goals→WPs→milestones→indicators
    planning_units.json       per-WP planning units and months
    risks.json                risk register (≥3, trigger + alternative)
    confirmations.json        human confirmation items (open)
    gaps.json                 material gaps
    preserved_facts.json      numbers / terms / source metadata kept from materials
    change_log.json           what was generated, from what, unresolved items
    audit_report.md           coverage + checks + validation result
    result.json               case_id + every output_contract field + honest status

Refuses to assemble if validation.json is missing/FAIL or belongs to a different draft.
The optional work/attachments.json (dict contract-key -> value) overrides the auto
mapping of output_contract fields.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

NUM_RE = re.compile(r"(?<![A-Za-z_])\d+(?:,\d{3})*(?:\.\d+)?")
ACRONYM_RE = re.compile(r"\b[A-Z][A-Za-z0-9]{1,}(?:[-/][A-Za-z0-9]+)*\b")

CONTRACT_HINTS = [
    (("deliverable", "draft", "manuscript", "deliverable_draft", "output", "artifact", "text"),
     "grant_draft.md"),
    (("preserved", "facts", "facts_preserved"), "preserved_facts.json"),
    (("evidence", "source_map", "evidence_map", "trace"), "evidence_map.json"),
    (("change", "log", "changelog", "change_log", "changes"), "change_log.json"),
    (("consistency", "matrix", "alignment"), "consistency_matrix.json"),
    (("risk", "risks"), "risks.json"),
    (("confirm", "confirmation", "human"), "confirmations.json"),
    (("gap", "gaps", "missing"), "gaps.json"),
    (("planning", "units", "budget"), "planning_units.json"),
    (("audit", "validation", "check", "self_check", "quality"), "audit_report.md"),
    (("appendix", "supplement", "supporting"), "grant_draft_appendix.md"),
    (("result", "status"), "result.json"),
]


def norm_ws(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def jload(p: Path, default=None):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


def dump(p: Path, obj):
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def choose_file(key: str) -> str:
    k = key.lower()
    for hints, fname in CONTRACT_HINTS:
        if any(h in k for h in hints):
            return fname
    return "grant_draft_appendix.md"


def md_table(headers: list[str], rows: list[list[str]]) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(c).replace("|", "\\|").replace("\n", " ") for c in r) + " |")
    return "\n".join(out)


def build_appendices(brief, plan, emap, cards_by_id, materials_index) -> str:
    L = [f"# 附录 — 要素对照与来源（{brief['case_id']}）", ""]
    L.append("> 本附录由 Skill 脚本从 `plan.json` 与 `evidence_map.json` 确定性生成，"
             "与正文章节一一对应；正文字段中的 `[@EV-xxx]` / `[@G1]` 等锚点即指向本附录与 "
             "`evidence_map.json`。")
    L.append("")
    # A. matrix
    L.append("## A. 目标—工作包—里程碑—指标矩阵")
    L.append("")
    goals = plan.get("goals") or []
    wmap = {str(w.get("id")): w for w in (plan.get("workpackages") or [])}
    mmap = {str(m.get("id")): m for m in (plan.get("milestones") or [])}
    imap = {str(i.get("id")): i for i in (plan.get("indicators") or [])}
    rows = []
    for g in goals:
        gid = g.get("id", "")
        ws = ", ".join(f"{x}" for x in g.get("workpackages", []) or [])
        ms = ", ".join(f"{x} (第{mmap.get(str(x), {}).get('month', '?')}月: "
                       f"{mmap.get(str(x), {}).get('criterion', '')})"
                       for x in g.get("milestones", []) or [])
        ins = "; ".join(f"{x}: {imap.get(str(x), {}).get('metric', '')} "
                        f"{imap.get(str(x), {}).get('target', '')} "
                        f"[{imap.get(str(x), {}).get('window', '')}，状态: "
                        f"{imap.get(str(x), {}).get('status', 'planned')}]"
                        for x in g.get("indicators", []) or [])
        rows.append([f"{gid}", str(g.get("statement", "")), ws, ms, ins])
    L.append(md_table(["目标", "有边界的目标陈述", "工作包", "里程碑（判据）", "可检验指标（评估时点；planned）"], rows))
    L.append("")
    # B. units
    L.append("## B. 规划单位分项与合计（非货币，纯一致性练习）")
    L.append("")
    rows = []
    for w in plan.get("workpackages") or []:
        rows.append([w.get("id", ""), w.get("goal", ""),
                     f"{w.get('start_month', '')}–{w.get('end_month', '')}",
                     str(w.get("units", "")), str(w.get("task", ""))])
    rows.append(["**合计**", "", f"≤{brief['planning_months']} 月",
                 f"**{sum(float(w.get('units', 0) or 0) for w in (plan.get('workpackages') or [])):g}"
                 f" / 上限 {brief['planning_unit_cap']}**", ""])
    L.append(md_table(["工作包", "目标", "月份窗口", "规划单位", "任务"], rows))
    L.append("")
    if brief.get("planning_unit_meaning"):
        L.append(f"规划单位口径：{brief['planning_unit_meaning']}")
        L.append("")
    # C. risks
    L.append("## C. 风险与备选方案")
    L.append("")
    rows = [[r.get("id", ""), r.get("risk", ""), r.get("trigger", ""),
             r.get("alternative", ""), r.get("severity", "")] for r in plan.get("risks") or []]
    L.append(md_table(["ID", "风险", "触发判据", "备选/止损路径", "等级"], rows))
    L.append("")
    # D. confirmations
    L.append("## D. 人工确认项（未经确认前不作事实使用）")
    L.append("")
    rows = [[c.get("id", ""), c.get("question", ""), c.get("why", ""), c.get("owner", ""),
             c.get("status", "open")] for c in plan.get("confirmations") or []]
    L.append(md_table(["ID", "要确认什么", "为什么/不确认的影响", "谁确认", "状态"], rows))
    L.append("")
    # E. gaps
    L.append("## E. 材料缺口与边界")
    L.append("")
    rows = [[g.get("id", ""), g.get("item", ""), g.get("handling", ""), g.get("impact", "")]
            for g in plan.get("gaps") or []]
    L.append(md_table(["ID", "缺口", "当前处理", "影响"], rows))
    L.append("")
    # F. sources
    L.append("## F. 来源清单（正文引用的 EV 证据卡；quote 为材料原文片段）")
    L.append("")
    rows = []
    for cid in sorted({a for p in emap.get("paragraphs", []) for a in p.get("anchors", [])
                       if str(a).startswith("EV-")}):
        c = cards_by_id.get(cid, {})
        q = str(c.get("quote", ""))
        rows.append([cid, str(c.get("source_file", "")), str(c.get("locator", "")),
                     q[:160] + ("…" if len(q) > 160 else "")])
    L.append(md_table(["EV", "来源文件", "定位", "原文引文"], rows))
    L.append("")
    L.append("## G. 材料清单（输入）")
    L.append("")
    rows = [[m.get("source_path", ""), m.get("kind", ""), str(m.get("bytes", "")),
             str(m.get("chars", "")), m.get("backend", "")] for m in materials_index]
    L.append(md_table(["文件", "类型", "字节", "抽取字符", "后端"], rows))
    L.append("")
    return "\n".join(L)


def build_preserved_facts(brief, cards, used_ids, materials_texts) -> dict:
    facts = []
    seen = set()
    ordered = sorted(cards, key=lambda c: (c["id"] not in used_ids, c["id"]))
    for c in ordered:
        if not c.get("numbers_all"):
            continue
        key = norm_ws(c.get("quote", ""))[:120]
        if key in seen:
            continue
        seen.add(key)
        facts.append({
            "numbers": c["numbers_all"][:12],
            "quote": c.get("quote", "")[:400],
            "source_file": c.get("source_file", ""), "locator": c.get("locator", ""),
            "ev": c.get("id", ""),
        })
        if len(facts) >= 120:
            break
    # terminology: acronyms appearing in materials (>=2 times), with a first locator
    terms = {}
    for c in cards:
        for m in ACRONYM_RE.finditer(c.get("quote", "")):
            t = m.group(0)
            if len(t) < 2 or t.isdigit():
                continue
            if t not in terms:
                terms[t] = {"term": t, "count": 0, "first_ev": c["id"],
                            "first_locator": c.get("locator", "")}
            terms[t]["count"] += 1
    term_list = [v for v in terms.values() if v["count"] >= 1]
    term_list.sort(key=lambda x: (-x["count"], x["term"]))
    src = brief.get("source") or {}
    sb = brief.get("raw_workorder", {}).get("source_basis", {}) if isinstance(
        brief.get("raw_workorder"), dict) else {}
    return {
        "case_id": brief["case_id"],
        "sources": {
            "paper_title": src.get("title") or "",
            "paper_id": src.get("paper_id") or "",
            "doi": src.get("doi") or "",
            "source_url": src.get("source_url") or "",
            "published_paper_ref": sb.get("published_paper") or "",
            "external_authors": brief.get("external_authors") or [],
            "note": "源论文/材料的事实与结果归原作者；申请人自有前期成果未随本 case 提供时，"
                    "不得把原文结果改写为申请人已完成工作。",
        },
        "numeric_facts": facts,
        "terminology": term_list[:80],
        "preservation_rules": [
            "正文中的数字、单位、样本量、条件、显著性只在 materials 原文与 plan.json 计划值中出现；",
            "材料未报告的内容不补写，列入 gaps.json 与正文 [@GAPx]；",
            "外部论文结果以“论文作者/原研究已报道”归属，拟开展工作以“拟/计划”措辞并标 planned。",
        ],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--output", default="/app/output")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    work = Path(a.work)
    out = Path(a.output)
    brief = jload(work / "case_brief.json")
    if not brief:
        print("ERROR: run read_case.py first (missing case_brief.json)"); return 2
    validation = jload(work / "validation.json")
    if not validation:
        print("ERROR: run validate.py first (missing validation.json)"); return 2
    if validation.get("status") != "PASS":
        print("ERROR: validation status is", validation.get("status"),
              "— fix violations and rerun validate.py before assembling.")
        return 1
    draft_path = work / "grant_draft.md"
    draft_text = draft_path.read_text(encoding="utf-8")
    if validation.get("draft_sha256") != hashlib.sha256(draft_text.encode()).hexdigest():
        print("ERROR: grant_draft.md changed after validate.py ran; rerun validate.py."); return 1
    plan = jload(work / "plan.json", {})
    emap = jload(work / "evidence_map.json", {})
    cards = jload(work / "evidence_cards.json", [])
    cards_by_id = {c["id"]: c for c in cards}
    materials_index = jload(work / "materials_index.json", [])

    out.mkdir(parents=True, exist_ok=True)
    # 1. draft + boundary statement
    final_draft = draft_text
    bs = norm_ws(str(plan.get("boundary_statement") or ""))
    if bs and bs not in norm_ws(final_draft):
        first_nl = final_draft.find("\n")
        insert_at = first_nl + 1 if final_draft.lstrip().startswith("#") and first_nl > 0 else 0
        final_draft = (final_draft[:insert_at] + f"\n> 材料边界与状态说明：{bs}\n"
                       + final_draft[insert_at:])
    (out / "grant_draft.md").write_text(final_draft, encoding="utf-8")
    emap["output_draft_sha256"] = hashlib.sha256(final_draft.encode()).hexdigest()
    emap["validated_draft_sha256"] = validation["draft_sha256"]
    emap["note"] = ("body draft validated before the optional boundary blockquote was inserted; "
                    "seven sections are unchanged.")
    dump(out / "evidence_map.json", emap)

    # 2. appendices / matrices
    (out / "grant_draft_appendix.md").write_text(
        build_appendices(brief, plan, emap, cards_by_id, materials_index), encoding="utf-8")
    goals = plan.get("goals") or []
    wmap = {str(w.get("id")): w for w in (plan.get("workpackages") or [])}
    mmap = {str(m.get("id")): m for m in (plan.get("milestones") or [])}
    imap = {str(i.get("id")): i for i in (plan.get("indicators") or [])}
    matrix = {
        "case_id": brief["case_id"], "planning_months": brief["planning_months"],
        "planning_unit_cap": brief["planning_unit_cap"],
        "goals": [{
            "id": g.get("id"), "statement": g.get("statement"),
            "workpackages": [{"id": x, "task": wmap.get(str(x), {}).get("task"),
                              "start_month": wmap.get(str(x), {}).get("start_month"),
                              "end_month": wmap.get(str(x), {}).get("end_month"),
                              "units": wmap.get(str(x), {}).get("units")}
                             for x in g.get("workpackages", []) or []],
            "milestones": [{"id": x, "month": mmap.get(str(x), {}).get("month"),
                            "criterion": mmap.get(str(x), {}).get("criterion")}
                           for x in g.get("milestones", []) or []],
            "indicators": [{"id": x, "metric": imap.get(str(x), {}).get("metric"),
                            "target": imap.get(str(x), {}).get("target"),
                            "window": imap.get(str(x), {}).get("window"),
                            "status": imap.get(str(x), {}).get("status", "planned")}
                           for x in g.get("indicators", []) or []],
        } for g in goals],
        "note": "指标为未来评估计划（planned），不是已实现结果。",
    }
    dump(out / "consistency_matrix.json", matrix)
    plan_units = {
        "case_id": brief["case_id"],
        "unit_meaning": brief.get("planning_unit_meaning", ""),
        "unit_cap": brief["planning_unit_cap"], "planning_months": brief["planning_months"],
        "items": [{"workpackage": w.get("id"), "goal": w.get("goal"),
                   "start_month": w.get("start_month"), "end_month": w.get("end_month"),
                   "units": w.get("units"), "task": w.get("task")}
                  for w in plan.get("workpackages") or []],
        "sum": sum(float(w.get("units", 0) or 0) for w in plan.get("workpackages") or []),
        "within_cap": sum(float(w.get("units", 0) or 0) for w in plan.get("workpackages") or [])
                        <= float(brief["planning_unit_cap"]),
    }
    dump(out / "planning_units.json", plan_units)
    dump(out / "risks.json", {"case_id": brief["case_id"], "risks": plan.get("risks") or []})
    dump(out / "confirmations.json", {"case_id": brief["case_id"],
                                      "confirmations": plan.get("confirmations") or [],
                                      "policy": "open 项在人工确认前不得在正文写成已确认事实。"})
    dump(out / "gaps.json", {"case_id": brief["case_id"], "gaps": plan.get("gaps") or []})
    used_ids = {a for p in emap.get("paragraphs", []) for a in p.get("anchors", [])
                if str(a).startswith("EV-")}
    mat_texts = [m.get("text_file", "") for m in materials_index]
    dump(out / "preserved_facts.json",
         build_preserved_facts(brief, cards, used_ids, mat_texts))

    # 3. change log
    extra = jload(work / "change_log_extra.json", {}) or {}
    st = validation["stats"]
    unresolved = [f"{g.get('id')}: {g.get('item')}" for g in plan.get("gaps") or []]
    log = {
        "case_id": brief["case_id"],
        "material_version": brief.get("material_version", ""),
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "actions": [
            {"what": "读取 case 与工单", "by": "read_case.py",
             "detail": f"七要素 {len(brief['sections'])} 节；正文 {brief['draft_char_range']} 汉字；"
                       f"规划期 {brief['planning_months']} 月、单位上限 {brief['planning_unit_cap']}；"
                       f"申请人自有前期成果已提供={brief['applicant_owned_preliminary_results_supplied']}，"
                       f"真实资助指南已提供={brief['actual_funder_notice_supplied']}"},
            {"what": "抽取材料文本并建证据卡", "by": "read_case.py + evidence.py",
             "detail": f"材料 {len(materials_index)} 个文件；EV 卡 {len(cards)} 张（逐字引文 + 定位符）"},
            {"what": "撰写七要素草稿", "by": "agent (this run)",
             "detail": f"正文 {st['total_cjk']} 汉字；引用 EV 卡 {st['evidence_cards_used']} 张；"
                       f"有锚点段落 {st['anchored_paragraphs']}/{st['paragraphs']}"},
            {"what": "构建计划一致性（目标/工作包/里程碑/指标/风险/确认/缺口）", "by": "agent (this run)",
             "detail": f"目标 {st['goals']}、工作包 {st['workpackages']}、里程碑 {st['milestones']}、"
                       f"指标 {st['indicators']}、风险 {st['risks']}、确认项 {st['confirmations']}、"
                       f"缺口 {st['gaps']}；规划单位合计 {st['units_sum']:g}/{st['units_cap']}"},
            {"what": "自动校验", "by": "validate.py",
             "detail": f"status={validation['status']}；violations={len(validation['violations'])}；"
                       f"warnings={len(validation['warnings'])}"},
            {"what": "组装交付", "by": "assemble.py",
             "detail": "grant_draft.md + appendix + evidence_map + matrix + units + risks + "
                       "confirmations + gaps + preserved_facts + result.json"},
        ],
        "agent_edits": extra.get("edits", []),
        "human_confirmations": [{"id": c.get("id"), "question": c.get("question"),
                                 "owner": c.get("owner"), "status": c.get("status", "open")}
                                for c in plan.get("confirmations") or []],
        "unresolved": unresolved,
        "unresolved_notes": extra.get("unresolved", []),
        "assumptions": extra.get("assumptions", [
            "正文只使用本 case 提供的材料与工单数值；未联网补写。",
            "计划数值（规划单位、月份、指标阈值）是拟开展的计划值，不是已得结果。",
        ]),
        "warnings": [w["code"] + " @ " + w["where"] for w in validation.get("warnings", [])],
    }
    dump(out / "change_log.json", log)
    shutil.copyfile(work / "audit_report.md", out / "audit_report.md")

    # 4. result.json — case_id + every output_contract field
    contract = brief.get("output_contract") or {}
    attachments = jload(work / "attachments.json", {}) or {}
    result = {
        "case_id": brief["case_id"],
        "status": "ok" if not [w for w in validation.get("warnings", [])
                               if w["code"].startswith(("W_NO_ATTRIBUTION",))] else "ok_with_notes",
        "summary": {
            "deliverable": "七要素基金申请章节草稿（可编辑 Markdown），附要素对照附录与逐条证据映射",
            "draft_cjk_chars": st["total_cjk"],
            "target_char_range": brief["draft_char_range"],
            "sections": len(brief["sections"]),
            "evidence_cards_used": st["evidence_cards_used"],
            "goals": st["goals"], "workpackages": st["workpackages"],
            "milestones": st["milestones"], "indicators": st["indicators"],
            "risks": st["risks"], "confirmations": st["confirmations"], "gaps": st["gaps"],
            "planning_units_sum": st["units_sum"], "planning_units_cap": st["units_cap"],
            "validation": validation["status"],
        },
    }
    contract_field_map = {}
    for key in contract:
        if key == "case_id":
            contract_field_map[key] = "result.json#case_id"
            continue
        if key in attachments:
            result[key] = attachments[key]
            contract_field_map[key] = "attachments.json"
            continue
        fname = choose_file(key)
        result[key] = fname
        contract_field_map[key] = fname
    result["deliverables"] = {
        "grant_draft.md": "七要素可编辑章节稿（正文）",
        "grant_draft_appendix.md": "要素对照附录：矩阵/规划单位/风险/确认项/缺口/来源清单",
        "evidence_map.json": "关键论断→段落→EV 证据卡（含引文与定位符）三级映射",
        "consistency_matrix.json": "目标—工作包—里程碑—指标 对应矩阵",
        "planning_units.json": "规划单位分项与合计（不超上限）",
        "risks.json": "风险、触发判据与备选路径（≥3）",
        "confirmations.json": "人工确认项（open，含申请人与资助指南缺口）",
        "gaps.json": "材料缺口与边界",
        "preserved_facts.json": "保留的数字/术语/来源元数据（逐条附定位）",
        "change_log.json": "生成/修改记录、人工确认项与未解决问题",
        "audit_report.md": "覆盖度、一致性检查与校验结果",
    }
    result["files"] = list(result["deliverables"].keys())
    result["output_contract"] = contract
    result["contract_field_map"] = contract_field_map
    result["sources"] = {
        "input_materials": [{"path": m.get("source_path"), "sha256": m.get("sha256"),
                             "chars": m.get("chars")} for m in materials_index],
        "source_paper": brief.get("source", {}),
        "external_authors": brief.get("external_authors") or [],
    }
    result["uncertainty"] = {
        "gaps": [{"id": g.get("id"), "item": g.get("item")} for g in plan.get("gaps") or []],
        "open_confirmations": [{"id": c.get("id"), "question": c.get("question")}
                               for c in plan.get("confirmations") or []
                               if str(c.get("status", "open")).lower() not in ("resolved", "confirmed")],
        "warnings": [w["code"] for w in validation.get("warnings", [])],
        "statement": "未提供申请人自有前期成果、真实资助指南与资源证明；相关表述已标为缺口/待确认，"
                     "未写成已完成事实。所有新研究内容均为拟开展计划。",
    }
    result["validation"] = {"status": validation["status"],
                            "checks": validation["checks"],
                            "violations": len(validation["violations"]),
                            "warnings": len(validation["warnings"])}
    result["self_check"] = {
        "commands": [
            "python3 scripts/probe_env.py --work /app/work",
            "python3 scripts/read_case.py --input /input --work /app/work",
            "python3 scripts/evidence.py --work /app/work",
            "python3 scripts/validate.py --work /app/work",
            "python3 scripts/assemble.py --work /app/work --output /app/output",
        ],
        "validated_draft_sha256": validation["draft_sha256"],
        "validated_plan_sha256": validation.get("plan_sha256", ""),
        "output_draft_sha256": emap["output_draft_sha256"],
    }
    dump(out / "result.json", result)

    # 5. final gate
    missing = [f for f in list(result["deliverables"]) + ["result.json"]
               if not (out / f).is_file() or (out / f).stat().st_size == 0]
    keys_missing = [k for k in contract if k not in result]
    gate_ok = not missing and not keys_missing
    if not a.quiet:
        print("ASSEMBLE", "PASS" if gate_ok else "FAIL",
              "| files:", len(result["deliverables"]) + 1,
              "| contract keys:", list(contract.keys()),
              "| missing:", missing, "| keys_missing:", keys_missing)
        for f in sorted(out.iterdir()):
            if f.is_file():
                print(f"  {f.name}: {f.stat().st_size} bytes")
    return 0 if gate_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
