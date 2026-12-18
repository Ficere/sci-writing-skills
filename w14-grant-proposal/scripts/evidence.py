#!/usr/bin/env python3
"""Turn extracted materials into citable evidence cards with locators.

Usage:
    python3 scripts/evidence.py --work /app/work [--max-cards 800] [--per-source 320]

Outputs
    <work>/evidence_cards.json   list of {id, source_file, locator, quote, kind, numbers,
                                       numbers_all, chars, certainty}
    <work>/numbers_index.json    {"EV-001": ["2.3", "15"], ...}
    <work>/evidence_digest.md    human-readable digest (read this before drafting)

Every card quote is an exact, whitespace-normalised substring of the extracted
material text. The validator re-checks that later, so quotes must never be edited
into something the source does not say. IDs are deterministic (EV-001 ...).

Card fields are a starting point for the agent: you may lower `--max-cards` or
hand-add cards (with `manual: true`), but every card must keep a verbatim quote
and a locator that a third party can follow.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

KIND_RULES = [
    ("limitation", r"局限|不足|限制|limitation|future work|further work|尚未|有待|not yet"),
    ("method", r"方法|步骤|制备|合成|流程|装置|protocol|method|fabricat|synthes|procedure|we (?:used|prepared|measured)"),
    ("result", r"结果|表明|显著|提高|降低|增加|减少|优于|呈现|\bp\s*[<=>]|significant|we found|we observed|results? show|increase|decrease|improve|yield"),
    ("background", r"背景|近年来|已有研究|先前|综述|introduction|prior work|previous studies|reported"),
]
NUM_UNIT_RE = re.compile(
    r"(?<![A-Za-z0-9_])[-+]?\d+(?:\.\d+)?(?:\s*[×xX]\s*10\s*\^?\s*[-+]?\d+)?"
    r"(?:\s*(?:%|％|°C|℃|mm|cm|μm|um|nm|kg|mg|g|mL|ml|μL|uL|L|h|min|s|ms|MPa|GPa|kPa|Pa|N|Hz|kHz|MHz|"
    r"W|kW|V|mV|mA|A|Ω|eV|keV|MeV|K|years?|days?|weeks?|months?|小时|分钟|天|周|月|年|个|例|名|次))?"
)
SENT_SPLIT = re.compile(r"(?<=[。！？!?\.;；])\s+")


def norm_ws(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def number_tokens(text: str) -> list[str]:
    out = []
    for m in re.finditer(r"\d+(?:[.,]\d+)?", text):
        t = m.group(0).replace(",", "")
        if len(t) > 12:
            continue
        out.append(t)
    return out


def kind_of(text: str) -> str:
    for name, pat in KIND_RULES:
        if re.search(pat, text, re.I):
            return name
    return "other"


def sentence_chunks(para: str, max_len: int = 520) -> list[str]:
    """Split one paragraph into chunks of <= max_len on sentence boundaries."""
    if len(para) <= max_len:
        return [para]
    sents = SENT_SPLIT.split(para)
    chunks, cur = [], ""
    for s in sents:
        if not s.strip():
            continue
        if cur and len(cur) + len(s) + 1 > max_len:
            chunks.append(cur.strip())
            cur = s
        else:
            cur = (cur + " " + s).strip() if cur else s
    if cur.strip():
        chunks.append(cur.strip())
    out = []
    for c in chunks:
        if len(c) <= max_len * 1.6:
            out.append(c)
        else:
            for i in range(0, len(c), max_len):
                out.append(c[i:i + max_len])
    return out


def paragraphs(text: str) -> list[str]:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    raw = re.split(r"\n\s*\n+", text)
    out = []
    for p in raw:
        p = p.strip()
        if not p:
            continue
        # merge tiny lines that belong together (PDF line breaks, bullet lists)
        if out and len(p) < 120 and not re.match(r"^([#*\-\d]+[.)]?\s|[A-Z][a-z]+ \d+)", p):
            if len(out[-1]) + len(p) + 1 <= 900 and not out[-1].endswith("."):
                out[-1] = out[-1] + " " + p
                continue
        out.append(p)
    return out


def sample(items: list, limit: int) -> list:
    if len(items) <= limit:
        return items
    step = len(items) / limit
    idx = sorted({min(len(items) - 1, int(i * step)) for i in range(limit)})
    return [items[i] for i in idx]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--max-cards", type=int, default=800)
    ap.add_argument("--per-source", type=int, default=320)
    a = ap.parse_args()
    work = Path(a.work)
    idx_path = work / "materials_index.json"
    if not idx_path.is_file():
        print("ERROR: run scripts/read_case.py first (missing materials_index.json)")
        return 2
    index = json.loads(idx_path.read_text(encoding="utf-8"))
    cards = []
    seq = 0
    sources = []
    for m in index:
        tf = work / "materials" / m["text_file"]
        if tf.is_file():
            sources.append((m["source_path"], tf, False))
    # Optional: text the agent extracted another way (e.g. harness pdf-text-tool / OCR) and
    # dropped into work/materials_extra/<name>.txt. quotes are still checked verbatim.
    extra_dir = work / "materials_extra"
    if extra_dir.is_dir():
        for tf in sorted(extra_dir.glob("*.txt")):
            sources.append((tf.stem, tf, True))
    for source_name, tf, manual_source in sources:
        text = tf.read_text(encoding="utf-8", errors="replace")
        if not text.strip():
            continue
        paras = paragraphs(text)
        segs = []
        for pi, p in enumerate(paras):
            for k, c in enumerate(sentence_chunks(p)):
                loc = f"{source_name}#p{pi}" + (f".{k}" if k else "")
                segs.append((loc, c))
        segs = sample(segs, a.per_source)
        for loc, c in segs:
            q = norm_ws(c)
            if len(q) < 28:
                continue
            seq += 1
            cards.append({
                "id": f"EV-{seq:03d}",
                "source_file": source_name,
                "locator": loc,
                "quote": q[:900],
                "kind": kind_of(q),
                "numbers": [NUM_UNIT_RE.search(q).group(0).strip()] if NUM_UNIT_RE.search(q) else [],
                "numbers_all": number_tokens(q),
                "chars": len(q),
                "certainty": "reported_in_material",
                "manual": False,
                "manual_source": manual_source,
            })
    if len(cards) > a.max_cards:
        cards = sample(cards, a.max_cards)
        for i, c in enumerate(cards, 1):
            c["id"] = f"EV-{i:03d}"
    (work / "evidence_cards.json").write_text(json.dumps(cards, ensure_ascii=False, indent=1),
                                              encoding="utf-8")
    numbers_index = {c["id"]: c["numbers_all"] for c in cards}
    (work / "numbers_index.json").write_text(json.dumps(numbers_index, ensure_ascii=False, indent=1),
                                             encoding="utf-8")
    # digest
    lines = ["# Evidence digest (auto-generated; quote = verbatim from material)",
             "",
             f"{len(cards)} cards from {len(index)} material file(s). Use the ID with `[@EV-012]` "
             "in the draft; the quote/locator go into evidence_map.json automatically.",
             ""]
    by_src: dict[str, list] = {}
    for c in cards:
        by_src.setdefault(c["source_file"], []).append(c)
    for src, cs in by_src.items():
        lines.append(f"## {src}  ({len(cs)} cards)")
        lines.append("")
        lines.append("| id | locator | kind | nums | quote |")
        lines.append("|---|---|---|---|---|")
        for c in cs:
            q = c["quote"].replace("|", "\\|")
            if len(q) > 220:
                q = q[:217] + "…"
            nums = ",".join(c["numbers"][:4])
            lines.append(f"| {c['id']} | {c['locator']} | {c['kind']} | {nums} | {q} |")
        lines.append("")
    (work / "evidence_digest.md").write_text("\n".join(lines), encoding="utf-8")
    kinds: dict[str, int] = {}
    for c in cards:
        kinds[c["kind"]] = kinds.get(c["kind"], 0) + 1
    print(f"evidence cards: {len(cards)} | kinds: {kinds}")
    print("digest:", work / "evidence_digest.md")
    print("next: read the digest + task.md, then write", work / "grant_draft.md",
          "and", work / "plan.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
