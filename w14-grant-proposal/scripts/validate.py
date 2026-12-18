#!/usr/bin/env python3
"""Hard gate for the grant-proposal draft: seven elements, source traceability,
plan consistency, honesty boundaries. Writes evidence_map.json + audit_report.md.

Usage:
    python3 scripts/validate.py --work /app/work [--draft PATH] [--plan PATH] [--quiet]

Exit code 0 = PASS, 1 = FAIL (violations listed with code/where/message).
Never edits the draft or invents content. Fix the draft/plan it points at and rerun.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

CJK_RE = re.compile(r"[\u4e00-\u9fff]")
ANCHOR_RE = re.compile(r"\[@\s*([^\]]+?)\s*\]")
ENTITY_TOKEN_RE = re.compile(r"\b(?:G|WP|M|I|R|C|K|GAP)\s?-?\d+\b")
NUM_RE = re.compile(r"(?<![A-Za-z_])\d+(?:,\d{3})*(?:\.\d+)?")
HEAD_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
QUOTED_RE = re.compile(r"“[^”]*”|\"[^\"]*\"|「[^」]*」|『[^』]*』|`[^`]*`")

BANNED_CLAIMS = [
    "首次", "国际领先", "国际先进", "世界领先", "全球领先", "填补空白", "世界首创",
    "国内首创", "国内领先", "国际首创", "史无前例", "独一无二", "重大突破",
    "首次提出", "首次实现", "首次报道", "世界第一", "国内第一",
    "world-leading", "world leading", "world first", "world-first", "first-ever",
    "first ever", "fill the gap", "fills the gap", "breakthrough",
]
DEFAULT_SYNONYMS = {
    "background": ["立项依据", "研究背景与意义", "立项背景"],
    "question": ["科学问题", "关键科学问题", "拟解决的关键科学问题"],
    "goals": ["研究目标", "研究目标与内容"],
    "content": ["研究内容"],
    "innovation": ["创新点", "特色与创新"],
    "route": ["技术路线", "研究方案与技术路线", "技术路线与可行性"],
    "foundation": ["研究基础与可行性", "研究基础", "工作基础与可行性"],
}
PLANNED_CUES = ["拟", "计划", "将", "预计", "旨在", "目标", "预期", "未来", "下一步"]
BANNED_INDICATOR = ["已实现", "已达到", "保证达到", "必将", "一定能", "必然实现"]


def norm_ws(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def squash(s: str) -> str:
    return re.sub(r"\s+", "", s or "")


def num_norm(tok: str) -> str:
    t = tok.replace(",", "").strip()
    try:
        f = float(t)
    except ValueError:
        return t
    if f == int(f) and abs(f) < 1e15:
        return str(int(f))
    return ("%.10g" % f)


def cjk_count(s: str) -> int:
    return len(CJK_RE.findall(s or ""))


def as_list(v):
    if v is None:
        return []
    if isinstance(v, list):
        return v
    return [v]


def first(rec: dict, *keys, default=None):
    for k in keys:
        if isinstance(rec, dict) and k in rec and rec[k] not in (None, "", []):
            return rec[k]
    return default


def split_anchors(text: str) -> tuple[list[str], str]:
    toks: list[str] = []
    for m in ANCHOR_RE.finditer(text or ""):
        for t in re.split(r"[,，;；\s]+", m.group(1).strip()):
            t = t.strip().strip("`")
            if t:
                toks.append(t)
    cleaned = ANCHOR_RE.sub(" ", text or "")
    return toks, cleaned


def numbers_in(text: str) -> list[str]:
    return [m.group(0) for m in NUM_RE.finditer(text or "")]


def match_section(heading: str, sections: list[dict]) -> str | None:
    h = heading.strip()
    h_clean = re.sub(r"^(第?[一二三四五六七八九十\d]+[节章]?[.、)）:：]?\s*|\d+\s*[.)、:：]\s*)", "", h)
    h_low = h_clean.lower()
    for s in sections:
        sid, title = str(s["id"]), str(s["title"])
        if re.search(rf"(?<![A-Za-z]){re.escape(sid.lower())}(?![A-Za-z])", h_low):
            return sid
        if title and title in h_clean:
            return sid
    for sid, syns in DEFAULT_SYNONYMS.items():
        for syn in syns:
            if syn and syn in h_clean:
                return sid
    return None


def parse_draft(text: str, sections: list[dict]) -> dict:
    lines = (text or "").replace("\r\n", "\n").split("\n")
    body: dict[str, list[str]] = {str(s["id"]): [] for s in sections}
    titles: dict[str, str] = {}
    found_order: list[str] = []
    current: str | None = None
    in_code = False
    preamble: list[str] = []
    unknown_headings: list[str] = []
    duplicates: list[str] = []
    for ln in lines:
        if ln.strip().startswith("```"):
            in_code = not in_code
            if current:
                body[current].append(ln)
            else:
                preamble.append(ln)
            continue
        m = HEAD_RE.match(ln)
        if m and not in_code:
            level = len(m.group(1))
            heading = m.group(2)
            sid = match_section(heading, sections)
            if sid and level >= 2:
                if body[sid] or sid in titles:
                    duplicates.append(sid)
                current = sid
                titles[sid] = heading
                if sid not in found_order:
                    found_order.append(sid)
                continue
            if level <= 2:
                current = None
                if level == 1:
                    preamble.append(ln)
                else:
                    unknown_headings.append(heading)
                continue
            # level >= 3 inside a section stays body
            if current:
                body[current].append(ln)
            continue
        if current:
            body[current].append(ln)
        else:
            preamble.append(ln)
    out = {"order": found_order, "titles": titles, "duplicates": duplicates,
           "unknown_headings": unknown_headings, "preamble": "\n".join(preamble)}
    for sid, blines in body.items():
        txt = "\n".join(blines)
        paras = []
        cur: list[str] = []
        in_tbl = False
        for ln in txt.split("\n"):
            s = ln.strip()
            if not s:
                if cur:
                    paras.append("\n".join(cur)); cur = []
                in_tbl = False
                continue
            if re.match(r"^#{3,6}\s", s):  # sub-heading, not a paragraph
                if cur:
                    paras.append("\n".join(cur)); cur = []
                continue
            if re.match(r"^\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?$", s) and "|" in s:
                continue
            if s.startswith("|") or in_tbl:
                in_tbl = True
                cur.append(s)
                continue
            cur.append(s)
        if cur:
            paras.append("\n".join(cur))
        out[sid] = {"title": titles.get(sid, ""), "text": txt, "paragraphs": paras}
    return out


def load_materials_text(work: Path) -> tuple[str, list[str]]:
    texts = []
    idx = work / "materials_index.json"
    if idx.is_file():
        for m in json.loads(idx.read_text(encoding="utf-8")):
            tf = work / "materials" / m["text_file"]
            if tf.is_file():
                texts.append(tf.read_text(encoding="utf-8", errors="replace"))
    extra = work / "materials_extra"
    if extra.is_dir():
        for tf in sorted(extra.glob("*.txt")):
            texts.append(tf.read_text(encoding="utf-8", errors="replace"))
    return norm_ws("\n\n".join(texts)), texts


def validate(work: Path, draft_path: Path, plan_path: Path) -> tuple[dict, dict, str]:
    brief = json.loads((work / "case_brief.json").read_text(encoding="utf-8"))
    cards = json.loads((work / "evidence_cards.json").read_text(encoding="utf-8"))
    draft_text = draft_path.read_text(encoding="utf-8")
    plan = json.loads(plan_path.read_text(encoding="utf-8")) if plan_path.is_file() else {}
    sections = brief["sections"]
    sid_of = {str(s["id"]): s for s in sections}
    order = [str(s["id"]) for s in sections]
    violations: list[dict] = []
    warnings: list[dict] = []
    checks: list[dict] = []

    def bad(code, where, message):
        violations.append({"code": code, "where": where, "message": message})

    def warn(code, where, message):
        warnings.append({"code": code, "where": where, "message": message})

    def check(cid, ok, detail):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})
        return ok

    # ---------- parse draft ----------
    parsed = parse_draft(draft_text, sections)
    missing = [s for s in order if s not in parsed["order"]]
    if missing:
        bad("E_MISSING_SECTION", "draft",
            "缺少正文章节: " + ", ".join(f"{s}（{sid_of[s]['title']}）" for s in missing)
            + "。章节须为 `## 标题` 形式，七要素各一节。")
    check("C01_seven_sections_present", not missing,
          f"found {len(parsed['order'])}/{len(order)} sections")
    if parsed["duplicates"]:
        bad("E_DUP_SECTION", "draft", "章节标题重复: " + ", ".join(parsed["duplicates"]))
    if parsed["unknown_headings"]:
        warn("W_UNKNOWN_HEADING", "draft",
             "以下二级标题不匹配七要素（如需附录请用 `## 附录…` 或 `###`）: "
             + "; ".join(parsed["unknown_headings"][:6]))
    if parsed["order"] and parsed["order"] != [s for s in order if s in parsed["order"]]:
        warn("W_SECTION_ORDER", "draft", "章节顺序与工单不同: " + " > ".join(parsed["order"]))

    # ---------- anchors / plan entities ----------
    plan_ids = {str(c["id"]) for c in cards if c.get("id")}
    card_by_id = {str(c["id"]): c for c in cards}
    goals = as_list(plan.get("goals"))
    wps = as_list(plan.get("workpackages") or plan.get("work_packages"))
    ms = as_list(plan.get("milestones"))
    inds = as_list(plan.get("indicators"))
    risks = as_list(plan.get("risks"))
    cons = as_list(plan.get("confirmations"))
    gaps = as_list(plan.get("gaps"))
    entity_ids: dict[str, dict] = {}
    for coll, prefix in ((goals, "G"), (wps, "WP"), (ms, "M"), (inds, "I"),
                         (risks, "R"), (cons, "C"), (gaps, "GAP")):
        for rec in coll:
            if isinstance(rec, dict) and rec.get("id"):
                rid = str(rec["id"])
                if rid in entity_ids:
                    bad("E_DUP_ENTITY_ID", "plan.json", f"实体 id 重复: {rid}")
                entity_ids[rid] = rec
                plan_ids.add(rid)
    for rid, rec in entity_ids.items():
        if not re.match(r"^(G|WP|M|I|R|C|GAP)\d+$", rid):
            bad("E_BAD_ENTITY_ID", "plan.json",
                f"实体 id `{rid}` 不符合命名约定（G1/WP1/M1/I1/R1/C1/GAP1）。")

    # normalise EV ids case-insensitively
    ev_lookup = {k.lower(): k for k in card_by_id}
    resolved_anchors: dict[str, str] = {}

    def resolve(tok: str) -> str | None:
        if tok in entity_ids:
            return tok
        k = ev_lookup.get(tok.lower())
        if k:
            return k
        return None

    # ---------- material allow-list for numbers ----------
    mat_text, mat_texts = load_materials_text(work)
    mat_squash = squash(mat_text)
    case_raw = (work / "case.json").read_text(encoding="utf-8") if (work / "case.json").is_file() else "{}"
    task_md = Path(brief.get("input_dir", "/input")) / "task.md"
    task_text = task_md.read_text(encoding="utf-8", errors="replace") if task_md.is_file() else ""
    derived = [len(sections), brief.get("goals_count"), brief.get("risks_min"),
               brief.get("confirmations_min"), brief.get("planning_months"),
               brief.get("planning_unit_cap"), *brief.get("draft_char_range", []),
               len(cards), brief.get("goals_count", 0) * 2]
    try:
        derived.append(sum(float(first(w, "units", "planning_units", "unit", default=0) or 0)
                           for w in wps if isinstance(w, dict)))
        derived.append(len(goals) + len(wps) + len(ms) + len(inds))
    except Exception:  # noqa: BLE001
        pass
    allowed = set()
    for blob in [mat_text, case_raw, task_text, json.dumps(brief, ensure_ascii=False),
                 json.dumps(plan, ensure_ascii=False)]:
        for n in numbers_in(blob):
            allowed.add(num_norm(n))
    for d in derived:
        if isinstance(d, (int, float)):
            allowed.add(num_norm(str(d)))
    allowed |= {"1"}  # every reasonable enumeration

    # ---------- per-paragraph analysis ----------
    min_total = int(brief.get("draft_char_range", [1600, 2600])[0])
    max_total = int(brief.get("draft_char_range", [1600, 2600])[1])
    min_section = max(90, int(min_total / max(1, len(order)) * 0.45))
    para_records = []
    claim_records = []
    used_cards: dict[str, list] = {}
    total_cjk = 0
    numeric_issues = []
    cited_weak = []
    plan_cue_issues = []
    banned_hits = []
    attribution_hits = []
    claim_seq = 0
    cited_numbers_union_global = set()

    for sid in order:
        if sid not in parsed:
            continue
        sec = parsed[sid]
        body_text = sec["text"]
        cjk = cjk_count(ANCHOR_RE.sub(" ", body_text))
        total_cjk += cjk
        if cjk < min_section:
            bad("E_SECTION_TOO_SHORT", f"{sid}（{sid_of[sid]['title']}）",
                f"该节正文仅 {cjk} 个汉字，低于每节最低 {min_section}（总目标 {min_total}–{max_total}）。"
                "请补实质论证（不是标题/清单）。")
        elif cjk < int(min_section * 1.4):
            warn("W_SECTION_THIN", f"{sid}（{sid_of[sid]['title']}）",
                 f"该节 {cjk} 个汉字，偏薄；建议加厚到 {int(min_section * 1.4)}+。")
        paras = sec["paragraphs"]
        if not paras:
            bad("E_EMPTY_SECTION", f"{sid}（{sid_of[sid]['title']}）", "该节没有正文段落。")
        anchored_paras = 0
        ev_in_sec: set[str] = set()
        for pi, para in enumerate(paras, 1):
            toks, clean = split_anchors(para)
            resid: list[str] = []
            for t in toks:
                r = resolve(t)
                if r != t:
                    if r and r.lower() != t.lower():
                        resid.append(f"{t}→{r}")
                if r is None:
                    bad("E_UNKNOWN_ANCHOR", f"{sid}¶{pi}",
                        f"锚点 `[@...]` 中的 `{t}` 未定义：EV 卡见 evidence_cards.json，"
                        f"计划实体见 plan.json（G/WP/M/I/R/C/GAP）。")
                else:
                    ev_in_sec.add(r)
                    if r.startswith("EV-"):
                        used_cards.setdefault(r, []).append({"section": sid, "paragraph": f"P{pi}"})
                        cited_numbers_union_global |= set(
                            card_by_id.get(r, {}).get("numbers_all", []))
            if resid:
                warn("W_ANCHOR_CASE", f"{sid}¶{pi}", "锚点大小写已归一: " + ", ".join(resid))
            cjk_p = cjk_count(clean)
            short_fragment = cjk_p < 12 and not toks and not para.startswith("|")
            if not toks and not short_fragment:
                bad("E_UNANCHORED_PARAGRAPH", f"{sid}¶{pi}",
                    f"段落没有任何来源/计划锚点（{cjk_count(clean)} 汉字）。段末加 `[@EV-xxx]`"
                    "（材料事实）或 `[@G1]`/`[@WP1]`/`[@M1]`/`[@I1]`/`[@R1]`/`[@C1]`/`[@GAP1]`"
                    "（计划/边界）。若仅为承接句，请合并进相邻段落。")
            else:
                anchored_paras += 1
            if not toks and short_fragment:
                plan_cue_issues.append(f"{sid}¶{pi}: 短片段未加锚点")
            # numbers
            clean2 = ENTITY_TOKEN_RE.sub(" ", clean)
            clean2 = re.sub(r"https?://\S+|www\.\S+", " ", clean2)
            nums = numbers_in(clean2)
            unsourced = [n for n in nums if num_norm(n) not in allowed]
            for n in unsourced:
                numeric_issues.append({"section": sid, "paragraph": f"P{pi}", "number": n,
                                       "issue": "not_in_materials_or_plan"})
            # cited-evidence support (warning only)
            ev_toks = [resolve(t) for t in toks if t.lower().startswith("ev-") or t.upper().startswith("EV-")]
            ev_toks = [e for e in ev_toks if e]
            if ev_toks and nums:
                cited = set()
                for e in ev_toks:
                    cited |= set(card_by_id.get(e, {}).get("numbers_all", []))
                plan_numbers = {num_norm(n) for n in numbers_in(json.dumps(plan, ensure_ascii=False))}
                workorder_numbers = {num_norm(n) for n in numbers_in(case_raw + task_text)}
                weak = [n for n in nums if num_norm(n) not in {num_norm(x) for x in cited}
                        and num_norm(n) not in plan_numbers and num_norm(n) not in workorder_numbers]
                if weak:
                    cited_weak.append({"section": sid, "paragraph": f"P{pi}",
                                       "numbers": weak, "ev": ev_toks})
            # planned cues in plan sections
            if sid in ("goals", "content", "route") and cjk_p >= 20:
                if not any(c in clean for c in PLANNED_CUES):
                    plan_cue_issues.append(f"{sid}¶{pi}: 无“拟/计划/将/目标/预期”等拟开展措辞")

            # claims (sentences with anchors)
            sents = re.split(r"(?<=[。！？!?；;])\s*", para)
            for s in sents:
                if not ANCHOR_RE.search(s):
                    continue
                stoks, sclean = split_anchors(s)
                if not stoks or cjk_count(sclean) < 4:
                    continue
                claim_seq += 1
                cert = "proposed"
                if any(t.lower().startswith("ev-") for t in stoks):
                    cert = "source_reported"
                if any(t.startswith("GAP") or t.startswith("C") for t in stoks):
                    cert = "boundary_or_gap"
                claim_records.append({
                    "claim_id": f"CL-{claim_seq:03d}", "section": sid,
                    "paragraph": f"P{pi}", "claim": norm_ws(sclean),
                    "anchors": [resolve(t) or t for t in stoks], "certainty": cert,
                })
            para_records.append({"section": sid, "paragraph": f"P{pi}",
                                 "anchors": [resolve(t) or t for t in toks],
                                 "chars": cjk_p, "text": norm_ws(clean)[:600]})
        # section-level anchor requirement
        if paras and anchored_paras == 0:
            bad("E_SECTION_NO_ANCHOR", f"{sid}（{sid_of[sid]['title']}）", "该节没有任何可追溯锚点。")

    # ---------- banned over-claim terms ----------
    stripped = QUOTED_RE.sub(" ", draft_text)
    for term in BANNED_CLAIMS:
        for m in re.finditer(re.escape(term), stripped, re.I):
            line_start = stripped.rfind("\n", 0, m.start()) + 1
            line_end = stripped.find("\n", m.end())
            ctx = stripped[line_start: line_end if line_end > 0 else len(stripped)]
            banned_hits.append({"term": term, "context": norm_ws(ctx)[:160]})
    if banned_hits:
        bad("E_OVERCLAIM", "draft",
            "出现不可核验的绝对化修饰（若确为原文引用请放中文引号内）: "
            + "; ".join(f"`{h['term']}` @ {h['context'][:60]}…" for h in banned_hits[:6]))
    check("C08_no_banned_overclaim", not banned_hits, f"{len(banned_hits)} hits")

    # ---------- applicant result attribution ----------
    if brief.get("applicant_owned_preliminary_results_supplied") is False:
        pat = re.compile(r"(申请人|本课题组|本团队|我们|课题组)[^。；;\n]{0,18}?"
                         r"(已|曾)(完成|发表|构建|实现|建立|开发|获得|验证|制备|报道|开展)")
        for m in pat.finditer(stripped):
            attribution_hits.append(norm_ws(m.group(0))[:120])
        if attribution_hits:
            bad("E_APPLICANT_OWNERSHIP", "draft",
                "工单声明未提供申请人自有前期成果；以下表述把外部作者结果写成了申请人已完成工作，"
                "须改为“论文作者已…（原作者）”或将新工作标为拟开展: "
                + "; ".join(f"“{h}”" for h in attribution_hits[:5]))
        if not any(k in draft_text for k in ("论文作者", "原作者", "原研究", "已有研究", "原文",
                                             "该研究", "作者报告", "作者已")):
            warn("W_NO_ATTRIBUTION", "draft",
                 "未见对源论文作者的归属表述；请明确“论文作者已报道…”，避免被读成申请人成果。")
        authors = brief.get("external_authors") or []
        surnames = [str(a).split()[-1] for a in authors if str(a).strip()]
        if surnames and not any(sn.lower() in draft_text.lower() for sn in surnames if len(sn) > 1) \
                and "论文作者" not in draft_text:
            warn("W_NO_AUTHOR_NAME", "draft", "建议写出源论文作者名以固定归属（如 " + ", ".join(surnames[:2]) + "）。")
    check("C09_applicant_ownership_guard", not attribution_hits, f"{len(attribution_hits)} hits")

    # ---------- totals ----------
    if total_cjk < min_total * 0.85:
        bad("E_DRAFT_TOO_SHORT", "draft",
            f"七节正文合计 {total_cjk} 汉字，低于工单要求下限 {min_total} 的 85%。")
    elif total_cjk > max_total * 1.2:
        warn("W_DRAFT_TOO_LONG", "draft",
             f"七节正文合计 {total_cjk} 汉字，超过工单上限 {max_total} 的 120%，建议压缩。")
    check("C02_draft_length", min_total * 0.85 <= total_cjk <= max_total * 1.2,
          f"{total_cjk} CJK chars, target {min_total}-{max_total}")
    if numeric_issues:
        bad("E_UNSOURCED_NUMBER", "draft",
            f"{len(numeric_issues)} 个数字不在材料/工单/计划数值中，疑为编造（或需补来源）: "
            + "; ".join(f"{x['section']}¶{x['paragraph']}:{x['number']}" for x in numeric_issues[:12]))
    if cited_weak:
        warn("W_NUMBER_NOT_IN_CITED", "draft",
            f"{sum(len(x['numbers']) for x in cited_weak)} 个数字在材料中出现但不在所引 EV 卡里: "
            + "; ".join(f"{x['section']}¶{x['paragraph']} {x['numbers']} ev={x['ev']}"
                        for x in cited_weak[:8]))
    if plan_cue_issues:
        warn("W_PLANNED_CUE", "draft", "拟开展措辞/短段提示: " + "; ".join(plan_cue_issues[:8]))
    check("C03_numbers_traceable", not numeric_issues,
          f"{len(numeric_issues)} unsourced numbers")

    # ---------- evidence card verification ----------
    bad_cards = []
    for cid, uses in used_cards.items():
        c = card_by_id[cid]
        quote = norm_ws(c.get("quote", ""))
        if not quote:
            bad_cards.append({"id": cid, "issue": "empty_quote"})
            continue
        src = c.get("source_file", "")
        if not c.get("manual_source") and not any(src == m.get("source_path") for m in json.loads(
                (work / "materials_index.json").read_text(encoding="utf-8"))):
            bad_cards.append({"id": cid, "issue": f"source_file 不在 materials_index: {src}"})
            continue
        ok = norm_ws(quote) in mat_text or squash(quote) in mat_squash
        if not ok:
            # try removing ellipsis
            q2 = quote.rstrip("…").strip()
            ok = q2 in mat_text or squash(q2) in mat_squash
        if not ok:
            bad_cards.append({"id": cid, "issue": "quote 不是材料逐字子串（须逐字引用；"
                                                   "可截到材料中真实片段）"})
    if bad_cards:
        bad("E_QUOTE_NOT_IN_SOURCE", "evidence_cards.json",
            f"{len(bad_cards)} 张被引用证据卡无法回溯: "
            + "; ".join(f"{b['id']}({b['issue']})" for b in bad_cards[:8]))
    check("C04_quotes_verbatim", not bad_cards, f"{len(bad_cards)} bad / {len(used_cards)} used cards")
    if not used_cards:
        bad("E_NO_EVIDENCE_CARDS", "draft", "正文没有引用任何 EV 证据卡（七要素草稿须有材料依据）。")

    # ---------- plan.json validation ----------
    gids = [str(g.get("id")) for g in goals if isinstance(g, dict)]
    wpids = {str(w.get("id")): w for w in wps if isinstance(w, dict)}
    mids = {str(m.get("id")): m for m in ms if isinstance(m, dict)}
    iids = {str(i.get("id")): i for i in inds if isinstance(i, dict)}

    def need(cond, code, where, message):
        if not cond:
            bad(code, where, message)
        return bool(cond)

    goals_min = int(brief.get("goals_count") or 3)
    need(goals, "E_NO_GOALS", "plan.goals", "plan.json 缺少 goals。")
    need(len(goals) == goals_min, "E_GOALS_COUNT", "plan.goals",
         f"工单要求 {goals_min} 个有边界目标（G1/G2/G3），当前 {len(goals)} 个。")
    for g in goals:
        if not isinstance(g, dict):
            continue
        gid = str(g.get("id", "?"))
        stmt = str(first(g, "statement", "text", "goal", default="") or "")
        need(cjk_count(stmt) >= 12, "E_GOAL_THIN", f"plan.goals[{gid}]", "目标陈述过短（<12 汉字），需有边界、可考核。")
        gwp = [str(x) for x in as_list(first(g, "workpackages", "work_packages", "workpackage", default=[]))]
        gm = [str(x) for x in as_list(first(g, "milestones", "milestone", default=[]))]
        gi = [str(x) for x in as_list(first(g, "indicators", "indicator", default=[]))]
        need(gwp, "E_GOAL_NO_WP", f"plan.goals[{gid}]", "每个目标至少对应 1 个工作包（workpackages）。")
        need(gm, "E_GOAL_NO_MILESTONE", f"plan.goals[{gid}]", "每个目标至少对应 1 个里程碑。")
        need(gi, "E_GOAL_NO_INDICATOR", f"plan.goals[{gid}]", "每个目标至少对应 1 个可检验指标。")
        for w in gwp:
            need(w in wpids, "E_GOAL_WP_UNDEFINED", f"plan.goals[{gid}]", f"引用了未定义的工作包 {w}。")
        for m in gm:
            need(m in mids, "E_GOAL_M_UNDEFINED", f"plan.goals[{gid}]", f"引用了未定义的里程碑 {m}。")
        for i in gi:
            need(i in iids, "E_GOAL_I_UNDEFINED", f"plan.goals[{gid}]", f"引用了未定义的指标 {i}。")

    ref_wp: set[str] = set()
    for g in goals:
        for x in as_list(first(g, "workpackages", "work_packages", "workpackage", default=[])):
            ref_wp.add(str(x))
    units_sum = 0.0
    for wid, w in wpids.items():
        where = f"plan.workpackages[{wid}]"
        need(str(w.get("goal", "")) in gids, "E_WP_GOAL", where, "工作包必须归属一个存在的目标 id。")
        need(cjk_count(str(first(w, "task", "name", "description", default="") or "")) >= 8,
             "E_WP_THIN", where, "工作包任务描述过短。")
        try:
            s = int(w.get("start_month")); e = int(w.get("end_month"))
            need(1 <= s <= e <= int(brief["planning_months"]), "E_WP_MONTHS", where,
                 f"月份窗口 [{s},{e}] 须在 1..{brief['planning_months']} 且 start<=end。")
        except Exception:  # noqa: BLE001
            bad("E_WP_MONTHS", where, "缺少整型 start_month / end_month。")
        try:
            u = float(first(w, "units", "planning_units", "unit", default=0) or 0)
            need(u > 0, "E_WP_UNITS", where, "规划单位 units 必须 > 0。")
            units_sum += u
        except Exception:  # noqa: BLE001
            bad("E_WP_UNITS", where, "units 非数值。")
        need(wid in ref_wp, "E_WP_UNREFERENCED", where,
             f"工作包 {wid} 未被任何 goal 的 workpackages 引用（目标—工作包不一致）。")
    if wps:
        need(units_sum <= float(brief["planning_unit_cap"]), "E_UNITS_OVER_CAP", "plan.workpackages",
             f"规划单位合计 {units_sum:g} 超过上限 {brief['planning_unit_cap']}。")
    for mid, m in mids.items():
        where = f"plan.milestones[{mid}]"
        need(str(m.get("goal", "")) in gids, "E_M_GOAL", where, "里程碑必须归属一个存在的目标 id。")
        try:
            mo = int(m.get("month"))
            need(1 <= mo <= int(brief["planning_months"]), "E_M_MONTH", where,
                 f"里程碑 month={mo} 须在 1..{brief['planning_months']} 内。")
        except Exception:  # noqa: BLE001
            bad("E_M_MONTH", where, "缺少整型 month。")
        need(cjk_count(str(first(m, "criterion", "name", "description", default="") or "")) >= 8,
             "E_M_THIN", where, "里程碑验收判据过短。")
    for iid, ind in iids.items():
        where = f"plan.indicators[{iid}]"
        need(str(ind.get("goal", "")) in gids, "E_I_GOAL", where, "指标必须归属一个存在的目标 id。")
        metric = str(first(ind, "metric", "name", default="") or "")
        target = str(first(ind, "target", "value", "threshold", default="") or "")
        need(cjk_count(metric) + len(metric) >= 5 and target, "E_I_THIN", where,
             "指标需有 metric 与 target。")
        need(re.search(r"\d", target) is not None, "E_I_NOT_MEASURABLE", where,
             "指标 target 需包含可检验的数值或比较式（如 '≥90%'、'≤2 周'）。")
        win = str(first(ind, "window", "by_month", "timeline", "month", default="") or "")
        need(bool(win), "E_I_NO_WINDOW", where, "指标需有 window/by_month（评估时间点）。")
        m = re.search(r"\d+", win)
        if m:
            need(1 <= int(m.group(0)) <= int(brief["planning_months"]), "E_I_WINDOW_RANGE", where,
                 f"指标评估时间 {win} 超出规划期 {brief['planning_months']} 个月。")
        status = str(ind.get("status", "planned")).lower()
        need(status in ("planned", "proposed", "future"), "E_I_STATUS", where,
             "指标是未来评估计划：status 须为 planned（不得写成已达成的结果）。")
        txt = metric + " " + target
        hit = [b for b in BANNED_INDICATOR if b in txt]
        need(not hit, "E_I_PROMISE", where, f"指标不得写成保证/已完成（命中: {hit}）。")

    # risks
    rmin = int(brief.get("risks_min") or 3)
    need(len(risks) >= rmin, "E_RISKS_COUNT", "plan.risks",
         f"至少 {rmin} 项风险（当前 {len(risks)}）。")
    for r in risks:
        if not isinstance(r, dict):
            continue
        rid = str(r.get("id", "?")); where = f"plan.risks[{rid}]"
        need(cjk_count(str(first(r, "risk", "name", "description", default="") or "")) >= 8,
             "E_RISK_THIN", where, "风险描述过短。")
        need(cjk_count(str(first(r, "trigger", "indicator", "signal", "judge", default="") or "")) >= 4,
             "E_RISK_NO_TRIGGER", where, "风险需有可观察的触发判据 trigger。")
        need(cjk_count(str(first(r, "alternative", "fallback", "plan_b", "mitigation", default="") or "")) >= 6,
             "E_RISK_NO_ALTERNATIVE", where, "风险需有备选方案/止损路径 alternative（不能只写“注意安全”）。")
        sev = str(first(r, "severity", "level", default="medium")).lower()
        need(sev in ("high", "medium", "low", "高", "中", "低"), "E_RISK_SEVERITY", where,
             "severity 需为 high/medium/low。")

    # confirmations
    cmin = int(brief.get("confirmations_min") or 2)
    need(len(cons) >= cmin, "E_CONFIRMATIONS_COUNT", "plan.confirmations",
         f"至少 {cmin} 项人工确认（当前 {len(cons)}）。")
    conf_blob = ""
    for c in cons:
        if not isinstance(c, dict):
            continue
        cid = str(c.get("id", "?")); where = f"plan.confirmations[{cid}]"
        q = str(first(c, "question", "item", "what_to_confirm", "topic", default="") or "")
        need(cjk_count(q) + len(q) >= 10, "E_CONF_THIN", where, "确认项需写清要确认什么（question）。")
        need(bool(first(c, "why", "reason", "risk_if_unresolved", "impact", default="")),
             "E_CONF_NO_WHY", where, "确认项需写清为什么必须人工确认、不确认的影响。")
        need(bool(first(c, "owner", "who", "role", default="")), "E_CONF_NO_OWNER", where,
             "确认项需指定 owner（谁确认，如申请人/科研处/伦理委员会）。")
        st = str(first(c, "status", default="open") or "open").lower()
        need(st in ("open", "pending", "unresolved", "待确认", "未解决"), "E_CONF_STATUS", where,
             "确认项必须如实标为 open/pending（未经确认不得写成已完成）。")
        conf_blob += " " + q + " " + str(first(c, "why", "reason", "topic", default="")) + \
            " " + str(first(c, "owner", "who", "role", default=""))
    if brief.get("applicant_owned_preliminary_results_supplied") is False and cons:
        need(re.search(r"申请人|前期|自有|已有成果|工作基础|preliminary|applicant", conf_blob, re.I)
             is not None, "E_CONF_APPLICANT", "plan.confirmations",
             "工单无申请人自有前期成果证明：确认项必须含“真实申请人证据/前期成果”一项。")
    if brief.get("actual_funder_notice_supplied") is False and cons:
        need(re.search(r"指南|资助|申报|基金|通知|政策|评审|funder|guideline|call|notice|policy", conf_blob, re.I)
             is not None, "E_CONF_FUNDER", "plan.confirmations",
             "工单无真实资助指南：确认项必须含“真实资助要求/指南口径”一项。")

    # gaps
    need(len(gaps) >= 1, "E_GAPS_MISSING", "plan.gaps",
         "至少需 1 条材料/证据缺口（申请人的自有前期成果、真实指南、资源证明等），"
         "并在正文中以 [@GAP1] 引用。")
    for g in gaps:
        if not isinstance(g, dict):
            continue
        gid = str(g.get("id", "?")); where = f"plan.gaps[{gid}]"
        need(cjk_count(str(first(g, "item", "gap", "missing", "description", default="") or "")) >= 4,
             "E_GAP_THIN", where, "缺口需写清缺什么（item）。")
        need(bool(first(g, "handling", "impact", "effect", "how_handled", default="")),
             "E_GAP_NO_HANDLING", where, "缺口需写清如何处理/影响（handling）。")
        if gid not in entity_ids:
            bad("E_GAP_ID", where, "缺口缺 id。")

    # boundary statement
    if plan.get("boundary_statement"):
        bs = norm_ws(str(plan["boundary_statement"]))
        if bs not in norm_ws(draft_text):
            warn("W_BOUNDARY_ABSENT", "plan.boundary_statement",
                 "boundary_statement 未出现在草稿中；assemble.py 会自动把它作为文首材料边界说明加入。")
    else:
        warn("W_BOUNDARY_MISSING", "plan.boundary_statement",
             "建议提供一句话材料边界声明（assemble 会放在文首）。")

    # plan entity coverage in draft (warning)
    anchor_set = {a for p in para_records for a in p["anchors"]}
    unreferenced = [i for i in (gids + list(wpids) + list(mids) + list(iids)) if i not in anchor_set]
    if unreferenced:
        warn("W_PLAN_ENTITIES_UNREFERENCED", "draft",
             "以下计划实体未在正文被锚点引用（建议在对应节写 [@id]）: " + ", ".join(unreferenced[:20]))
    if not any(a.startswith("GAP") for a in anchor_set):
        warn("W_GAP_UNREFERENCED", "draft", "缺口未在正文以 [@GAP1] 引用；材料边界需在正文可见。")

    # ---------- summary stats ----------
    stats = {
        "total_cjk": total_cjk,
        "draft_char_range": brief.get("draft_char_range"),
        "sections": {sid: {"cjk": cjk_count(ANCHOR_RE.sub(" ", parsed[sid]["text"])) if sid in parsed else 0,
                           "paragraphs": len(parsed[sid]["paragraphs"]) if sid in parsed else 0}
                     for sid in order},
        "paragraphs": len(para_records),
        "anchored_paragraphs": sum(1 for p in para_records if p["anchors"]),
        "claims": len(claim_records),
        "evidence_cards_used": len(used_cards),
        "evidence_cards_total": len(cards),
        "numeric_issues": numeric_issues,
        "cited_weak_numbers": cited_weak,
        "banned_terms": banned_hits,
        "attribution_hits": attribution_hits,
        "planned_cue_issues": plan_cue_issues,
        "goals": len(goals), "workpackages": len(wps), "milestones": len(ms),
        "indicators": len(inds), "risks": len(risks), "confirmations": len(cons),
        "gaps": len(gaps), "units_sum": units_sum,
        "units_cap": brief["planning_unit_cap"], "planning_months": brief["planning_months"],
    }
    status = "PASS" if not violations else "FAIL"
    validation = {
        "case_id": brief["case_id"], "status": status,
        "generated_by": "validate.py", "draft_sha256": hashlib.sha256(draft_text.encode()).hexdigest(),
        "plan_sha256": hashlib.sha256(plan_path.read_bytes()).hexdigest() if plan_path.is_file() else "",
        "checks": checks, "violations": violations, "warnings": warnings, "stats": stats,
    }
    evidence_map = {
        "case_id": brief["case_id"],
        "generated_by": "validate.py",
        "draft_sha256": validation["draft_sha256"],
        "anchor_format": "[@EV-012] / [@G1] [@WP1] [@M1] [@I1] [@R1] [@C1] [@GAP1]",
        "cards": [{**{k: card_by_id[cid].get(k) for k in
                      ("id", "source_file", "locator", "quote", "kind", "numbers", "manual")},
                   "used_by": used_cards[cid],
                   "verbatim_in_source": True}
                  for cid in sorted(used_cards)],
        "paragraphs": para_records,
        "claims": claim_records,
        "number_checks": {
            "unsourced": numeric_issues,
            "not_in_cited_card": cited_weak,
            "note": "unsourced numbers are not present anywhere in materials/workorder/plan; "
                    "not_in_cited_card numbers exist in materials but not in the cited EV card(s) of that paragraph.",
        },
        "coverage": {
            "sections_found": parsed["order"], "anchored_paragraphs": stats["anchored_paragraphs"],
            "paragraphs": stats["paragraphs"],
            "evidence_cards_used": stats["evidence_cards_used"],
        },
    }
    return validation, {"evidence_map": evidence_map}, render_audit(brief, plan, validation, evidence_map)


def render_audit(brief: dict, plan: dict, validation: dict, emap: dict) -> str:
    st = validation["stats"]
    L = []
    L.append(f"# Audit report — {brief['case_id']}")
    L.append("")
    L.append(f"- status: **{validation['status']}** (violations {len(validation['violations'])}, "
             f"warnings {len(validation['warnings'])})")
    L.append(f"- 七节正文: {st['total_cjk']} 汉字 (目标 {st['draft_char_range']})")
    L.append(f"- 段落 {st['paragraphs']}，有锚点 {st['anchored_paragraphs']}；claims {st['claims']}；"
             f"EV 卡 {st['evidence_cards_used']}/{st['evidence_cards_total']}")
    L.append(f"- 目标 {st['goals']} / 工作包 {st['workpackages']} / 里程碑 {st['milestones']} / "
             f"指标 {st['indicators']} / 风险 {st['risks']} / 确认项 {st['confirmations']} / 缺口 {st['gaps']}")
    L.append(f"- 规划单位合计 {st['units_sum']:g} / 上限 {st['units_cap']}；规划期 {st['planning_months']} 月")
    L.append("")
    L.append("## 1. 七要素覆盖 (paragraph→element→evidence)")
    L.append("")
    L.append("| section | title | CJK | paragraphs | anchored |")
    L.append("|---|---|---:|---:|---:|")
    sid_to_title = {str(s["id"]): str(s["title"]) for s in brief["sections"]}
    for s in brief["sections"]:
        sid = str(s["id"]); info = st["sections"].get(sid, {})
        L.append(f"| {sid} | {sid_to_title[sid]} | {info.get('cjk', 0)} | {info.get('paragraphs', 0)} | "
                 f"{sum(1 for p in emap['paragraphs'] if p['section'] == sid and p['anchors'])} |")
    L.append("")
    L.append("## 2. 目标—工作包—里程碑—指标矩阵 (from plan.json)")
    L.append("")
    L.append("| Goal | Work package | months | units | Milestone | Indicator |")
    L.append("|---|---|---|---:|---|---|")
    goals = plan.get("goals") or []
    for g in goals:
        gid = g.get("id", "")
        wmap = {str(w.get("id")): w for w in (plan.get("workpackages") or [])}
        mmap = {str(m.get("id")): m for m in (plan.get("milestones") or [])}
        imap = {str(i.get("id")): i for i in (plan.get("indicators") or [])}
        wl, ml, il = [], [], []
        for x in g.get("workpackages", []) or []:
            w = wmap.get(str(x), {})
            wl.append(f"{x} ({w.get('start_month','?')}–{w.get('end_month','?')}月, {w.get('units','?')}u)")
        for x in g.get("milestones", []) or []:
            m = mmap.get(str(x), {})
            ml.append(f"{x}@M{m.get('month','?')}")
        for x in g.get("indicators", []) or []:
            i = imap.get(str(x), {})
            il.append(f"{x}: {i.get('metric','')} {i.get('target','')} ({i.get('window','')})")
        L.append(f"| {gid}: {str(g.get('statement',''))[:40]} | {'; '.join(wl)} | | | "
                 f"{'; '.join(ml)} | {'; '.join(il)} |")
    L.append("")
    L.append("## 3. 规划单位与时间")
    L.append("")
    L.append("| WP | goal | months | units | task |")
    L.append("|---|---|---|---:|---|")
    for w in plan.get("workpackages") or []:
        L.append(f"| {w.get('id','')} | {w.get('goal','')} | {w.get('start_month','')}–{w.get('end_month','')} | "
                 f"{w.get('units','')} | {str(w.get('task',''))[:50]} |")
    L.append(f"| **合计** | | ≤{brief['planning_months']}月 | **{st['units_sum']:g}/{st['units_cap']}** | |")
    L.append("")
    L.append("## 4. 风险 / 人工确认 / 材料缺口")
    L.append("")
    L.append("| type | id | content | trigger/why | alternative/owner | severity/status |")
    L.append("|---|---|---|---|---|---|")
    for r in plan.get("risks") or []:
        L.append(f"| risk | {r.get('id','')} | {str(r.get('risk',''))[:40]} | "
                 f"{str(r.get('trigger',''))[:30]} | {str(r.get('alternative',''))[:36]} | {r.get('severity','')} |")
    for c in plan.get("confirmations") or []:
        L.append(f"| confirm | {c.get('id','')} | {str(c.get('question',''))[:40]} | "
                 f"{str(c.get('why',''))[:30]} | {str(c.get('owner',''))[:20]} | {c.get('status','')} |")
    for g in plan.get("gaps") or []:
        L.append(f"| gap | {g.get('id','')} | {str(g.get('item',''))[:40]} | "
                 f"{str(g.get('handling',''))[:30]} | | |")
    L.append("")
    L.append("## 5. 检查项")
    L.append("")
    L.append("| check | ok | detail |")
    L.append("|---|---|---|")
    for c in validation["checks"]:
        L.append(f"| {c['id']} | {'PASS' if c['ok'] else 'FAIL'} | {str(c['detail'])[:90]} |")
    L.append("")
    if validation["violations"]:
        L.append("## 6. Violations (must fix)")
        L.append("")
        for v in validation["violations"]:
            L.append(f"- **{v['code']}** @ {v['where']}: {v['message']}")
        L.append("")
    if validation["warnings"]:
        L.append("## 7. Warnings (quality hints)")
        L.append("")
        for w in validation["warnings"]:
            L.append(f"- **{w['code']}** @ {w['where']}: {w['message']}")
        L.append("")
    L.append("## 8. 统计")
    L.append("")
    L.append("```json")
    L.append(json.dumps({k: v for k, v in st.items() if k not in
                         ("numeric_issues", "cited_weak_numbers", "banned_terms",
                          "attribution_hits", "planned_cue_issues", "sections")},
                        ensure_ascii=False, indent=1))
    L.append("```")
    L.append("")
    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--draft", default="")
    ap.add_argument("--plan", default="")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    work = Path(a.work)
    draft_path = Path(a.draft) if a.draft else work / "grant_draft.md"
    plan_path = Path(a.plan) if a.plan else work / "plan.json"
    if not (work / "case_brief.json").is_file():
        print("ERROR: run read_case.py first"); return 2
    if not draft_path.is_file():
        print(f"ERROR: missing draft {draft_path}"); return 2
    if not plan_path.is_file():
        print(f"ERROR: missing plan {plan_path}"); return 2
    validation, packs, audit = validate(work, draft_path, plan_path)
    (work / "validation.json").write_text(json.dumps(validation, ensure_ascii=False, indent=1),
                                          encoding="utf-8")
    (work / "evidence_map.json").write_text(json.dumps(packs["evidence_map"], ensure_ascii=False, indent=1),
                                            encoding="utf-8")
    (work / "audit_report.md").write_text(audit, encoding="utf-8")
    status = validation["status"]
    if not a.quiet:
        st = validation["stats"]
        print(f"VALIDATION {status}: {len(validation['violations'])} violations, "
              f"{len(validation['warnings'])} warnings | CJK={st['total_cjk']} "
              f"| EV used={st['evidence_cards_used']} | goals={st['goals']} "
              f"| WPs={st['workpackages']} | units={st['units_sum']:g}/{st['units_cap']}")
        for v in validation["violations"]:
            print(f"  VIOLATION {v['code']} @ {v['where']}: {v['message']}")
        for w in validation["warnings"]:
            print(f"  warning   {w['code']} @ {w['where']}: {w['message']}")
        print("wrote", work / "validation.json", "|", work / "evidence_map.json", "|",
              work / "audit_report.md")
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
