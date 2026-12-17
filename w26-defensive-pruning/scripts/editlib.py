#!/usr/bin/env python3
"""Shared, dependency-free helpers for defensive-language editing.

The rules here only *flag* candidates and *verify* preservation; they never
rewrite science. Every decision to delete or rephrase a caveat is left to the
agent, which must tie it to the research record.

Categories are heuristics and are deliberately conservative: a flagged
sentence may still be a necessary limitation.
"""
from __future__ import annotations

import difflib
import re
from pathlib import Path

HEDGE_TOKENS = [
    "may", "might", "could", "can", "possibly", "potentially", "perhaps", "probably",
    "arguably", "seemingly", "apparently", "somewhat", "partially", "partly", "tend to",
    "suggests", "suggest", "appears", "appear", "seems", "seem", "indicate", "indicates",
    "likely", "unlikely", "to some extent", "in some sense", "we speculate", "poorly understood",
]

PATTERNS = [
    # (category, regex, default_action, note)
    ("empty_hedge", r"(?i)\b(it is (important|worth) (to note|noting)|it should be noted|needless to say|to some extent|in some sense|it is arguable that)\b", "delete", "开场式空泛退让，通常可删；若后接真实限定则改写"),
    ("empty_hedge", r"(有必要指出|值得注意的是|需要指出的是|在一定程度上|某种意义上|不可否认)", "delete", "中文空泛退让，通常可删；保留其后的事实限定"),
    ("weak_verb_stack", r"(?i)\b((may|might|could)\s+(potentially|possibly|conceivably)|(seems?|appears?)\s+to\s+(suggest|indicate)|has the potential to|might possibly)\b", "simplify", "多重弱化动词叠加，按证据力度保留一个"),
    ("unsupported_confounder", r"(?i)\b((could|can|cannot|unable to)\s+(not\s+)?(be\s+)?(control|controlled|adjust|adjusted|account|accounted|rule out|exclude)|unmeasured|unreported|not (measured|reported|recorded)|other (factors|variables|causes)|residual confounding|confounded by)\b", "check_evidence", "把研究未报告的因素写成缺陷；只有研究记录明确记载时才保留为限制"),
    ("unsupported_confounder", r"(无法排除|不能排除|未能排除|未测量|未报告|未记录|其他因素|混杂因素|潜在混杂|残余混杂|未知因素)", "check_evidence", "未报告因素被写成缺陷；先查研究记录是否明确记载"),
    ("generic_doubt", r"(?i)\b(we cannot be (sure|certain)|it remains (unclear|unknown|uncertain)|it is (unclear|unknown)|whether .{0,40} remains (unclear|unknown)|cannot rule out)\b", "check_evidence", "泛泛的怀疑；若记录没有对应不确定性则删，有则精确写明"),
    ("generic_doubt", r"(尚不清楚|仍不清楚|无法确定|不能确定|仍有待阐明|存在不确定性)", "check_evidence", "泛泛怀疑；与记录核对后决定删/改写"),
    ("boilerplate_future", r"(?i)\b(further (research|studies|work|investigation) (is|are) (needed|required|warranted)|more (research|studies|work) (is|are) (needed|required)|future (studies|research|work) (should|are needed|will need)|it warrants further (study|investigation))\b", "trim_or_link", "模板化未来工作；若作者提纲/记录有具体建议，改成具体建议，否则可删或压缩"),
    ("boilerplate_future", r"(有待进一步(研究|验证|探索)|尚需进一步(研究|验证)|需要进一步(研究|验证)|未来研究(应|需要))", "trim_or_link", "模板化未来工作；与作者后续建议对齐后再保留"),
    ("scope_inflation", r"(?i)\b((in|for|across|to)\s+all\s+(cases|patients|species|populations|settings|tissues|models|cancers|contexts)|all\s+(cancer|disease|patient|cases|species|populations|settings|tissues|models|cell)?\s*(types|cases|patients|species|populations|settings|tissues|models|cancers|contexts)|regardless of|in every case|universally|always|never)\b", "rewrite_bounded", "先扩大适用范围再否认；改为材料支持的具体范围"),
    ("scope_inflation", r"(所有(患者|病例|物种|人群|情况|模型)|无论(何种|什么)|任何情况下|总是|永远|普遍适用|无一例外)", "rewrite_bounded", "先扩大范围再否认；改为材料支持的具体范围"),
    ("overgeneralized_limitation", r"(?i)\b(may not (be )?generaliz(e|able)|cannot be generalized|limited generalizability|may not apply to all)\b", "rewrite_bounded", "泛化的外推限制；若记录只支持某类人群/条件，改写成具体边界"),
    ("overgeneralized_limitation", r"(不能(简单)?外推|难以外推|普适性有限|推广受限)", "rewrite_bounded", "泛化的外推限制；若记录只支持某类人群/条件，改写成具体边界"),
    ("credit_hedge", r"(?i)\b(to (the best of )?our knowledge|we (believe|speculate|suppose)|we are not aware of)\b", "check_evidence", "归因式套话；若材料不支持“首次/据我们所知”，删或改写为可核对的事实"),
    ("credit_hedge", r"(据我们所知|就我们所知|我们推测|我们认为)", "check_evidence", "归因式套话；有依据才留"),
]

LIMITATION_MARKERS = [
    r"(?i)\b(non[- ]?randomi[sz]ed|randomi[sz]ed|observational|retrospective|prospective|cross[- ]sectional|single[- ](center|centre)|small sample|sample size|underpowered|power(ed)? to detect|limitation|generali[sz]|confidence interval|wide interval|negative (result|finding)|null (result|finding)|no significant|not significant|no difference|did not differ|did not reach|failed to|dropout|attrition|missing data|selection bias|unmeasured|confound\w*|follow[- ]up|in vitro|in vivo|animal model|preclinical|sex|age|retrospective design)\b",
    r"(非随机|随机(分组|对照)|回顾性|前瞻性|横断面|单中心|样本量|把握度|功效|局限|外推|置信区间|阴性(结果)?|无显著|无差异|未降至|未达到|未检出|失访|缺失|选择偏倚|未测量|混杂|随访|体外|体内|动物模型|年龄|性别)",
]

NEGATION_RE = re.compile(r"(?i)\b(no|not|none|never|neither|nor|cannot|can't|without|failed to|did not|does not|do not)\b|(未|无|不|没有|并未|未能|不能|非)")

STOPWORDS = set("""the a an of and or in on for to with from by as at is are was were be been being that this these those it its we our they their he she his her
has have had do does did not no than then so such but however although though while whereas more most less least very can could may might will would should
also between among within into about across during after before under over per via using used use study studies result results finding findings data we""".split())


def split_sentences(text: str):
    """Sentence split that protects common abbreviations and decimals."""
    t = text or ""
    # protect abbreviations / decimals / initials with a placeholder for the dot
    prot = re.sub(r"(?i)\b(et al|e\.g|i\.e|vs|cf|Fig|Figs|Eq|Ref|approx|Dr|No|Fig\.?|p\.?)(\.)", lambda m: m.group(1) + "§", t)
    prot = re.sub(r"(\d)\.(\d)", r"\1§\2", prot)
    parts = re.split(r"(?<=[.!?。！？])[\s\u3000]*", prot)
    out = []
    for p in parts:
        p = p.replace("§", ".").strip()
        if p:
            out.append(p)
    return out


def extract_numbers(text: str):
    """Numeric facts with units/statistical notation (used for preservation checks)."""
    t = text or ""
    pats = [
        r"[pP]\s*[=<>≤≥]\s*0?\.\d+",
        r"\b(?:OR|HR|RR|IRR|aHR|β|B)\s*=\s*\d+(?:\.\d+)?",
        r"\d+(?:\.\d+)?\s*%\s*(?:CI|confidence interval)?",
        r"[-−]?\d+(?:\.\d+)?\s*(?:%|mg/m?L|g/L|mg/g|µg|μg|ng|kg|mg|µg|mL|mL/min|mL/L|L|mol|mmol|µmol|μmol|nmol|nM|µM|μM|mM|M|kDa|Da|nm|µm|μm|mm|cm|km|h\b|min|s\b|days?|weeks?|months?|years?|fold|°C|℃|bp|kb|Mb|GPa|MPa|kV|Hz)",
        r"\b\d+(?:\.\d+)?\s*[–\-]\s*\d+(?:\.\d+)?\s*(?:%|CI|kDa|nm|µm|μm|mm|cm|mg|g|L|h|min|days?|weeks?|months?|years?)",
        r"\b[nN]\s*=\s*\d+",
        r"\b\d{2,}\b",
    ]
    found = []
    for pat in pats:
        for m in re.finditer(pat, t):
            s = m.group(0).strip()
            if s and s not in found:
                found.append(s)
    return found


def extract_citations(text: str):
    t = text or ""
    pats = [r"\[\d+(?:\s*[,\-–]\s*\d+)*\]", r"\((?:[A-Z][A-Za-z\-]+(?:\s+et\s+al\.)?),\s*(?:19|20)\d{2}[a-z]?\)"]
    out = []
    for pat in pats:
        for m in re.finditer(pat, t):
            if m.group(0) not in out:
                out.append(m.group(0))
    return out


def has_limitation_marker(sentence: str) -> bool:
    return any(re.search(p, sentence) for p in LIMITATION_MARKERS)


def negation_tokens(sentence: str):
    return [m.group(0).lower() for m in NEGATION_RE.finditer(sentence or "")]


def scan_defensive(text: str):
    """Return candidate spans with categories. Never edits anything."""
    sents = split_sentences(text)
    cands = []
    prev_scope = False
    for i, s in enumerate(sents, 1):
        matched = []
        for cat, rx, action, note in PATTERNS:
            for m in re.finditer(rx, s):
                matched.append({"category": cat, "span": m.group(0), "default_action": action,
                                "note": note})
        # multiple hedges in one sentence is a stack even if no explicit pattern
        hedges = [h for h in HEDGE_TOKENS if re.search(r"(?i)\b" + re.escape(h) + r"\b", s)]
        if len(set(hedges)) >= 2:
            matched.append({"category": "hedge_stack", "span": ", ".join(sorted(set(hedges))),
                            "default_action": "trim_hedges",
                            "note": "一句内叠用多个弱化/推断词；按证据力度保留一个"})
        retraction = re.search(
            r"(?i)\b(but|however|yet|although|though|cannot|not necessarily|limited|caution|cannot be generali[sz]ed)\b|(但|然而|不过|当然|不能|未必|局限)", s)
        if any(m["category"] == "scope_inflation" for m in matched) and retraction:
            matched.append({"category": "scope_then_retract", "span": "inflated scope + retraction in one sentence",
                            "default_action": "rewrite_bounded",
                            "note": "先扩大范围再否认：只保留材料支持的有限主张，删除放大与回撤"})
        elif prev_scope and retraction:
            matched.append({"category": "scope_then_retract", "span": "inflated scope in previous sentence + retraction here",
                            "default_action": "rewrite_bounded",
                            "note": "上一句扩大适用范围、本句又回撤：只保留材料支持的有限主张，删除放大与回撤"})
        prev_scope = any(m["category"] == "scope_inflation" for m in matched)
        if matched:
            cands.append({"sentence_id": f"S{i}", "sentence": s, "matches": matched,
                          "has_limitation_marker": has_limitation_marker(s),
                          "negation_tokens": negation_tokens(s)})
    return sents, cands


def evidence_terms(sentence: str):
    """Content words / numbers to look for in the research record."""
    nums = extract_numbers(sentence)
    words = re.findall(r"[A-Za-z][A-Za-z\-]{4,}|[\u4e00-\u9fff]{2,}", sentence)
    words = [w for w in words if not re.search(r"(?i)^(which|their|there|these|those|should|would|could|might|about|between|through|however|although|furthermore|therefore|suggest|indicates?|results?|study|findings?)$", w)]
    uniq = []
    for w in nums + words:
        if w.lower() not in {u.lower() for u in uniq}:
            uniq.append(w)
    return uniq[:12]


def evidence_overlap(sentence: str, evidence_text: str):
    ev = evidence_text or ""
    terms = evidence_terms(sentence)
    hit = [t for t in terms if t.lower() in ev.lower()]
    return {"checked_terms": terms, "hits": hit,
            "ratio": round(len(hit) / max(1, len(terms)), 2)}


def sentence_diff(original: str, revised: str):
    a, b = split_sentences(original), split_sentences(revised)
    sm = difflib.SequenceMatcher(a=a, b=b)
    ops = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        ops.append({"op": tag, "original": a[i1:i2], "revised": b[j1:j2]})
    return ops


def word_count_cjk(text: str) -> int:
    """Chinese convention: count CJK characters plus alphanumeric tokens."""
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text or ""))
    tokens = len(re.findall(r"[A-Za-z0-9]+(?:[.\-][A-Za-z0-9]+)*", text or ""))
    return cjk + tokens


def word_count_en(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9]+(?:['’\-][A-Za-z0-9]+)*", text or ""))
