#!/usr/bin/env python3
"""Extract source documents into block-anchored, quote-verifiable evidence.

Usage: python3 extract_sources.py --input /input --work /app/work

Outputs:
  sources.json   per source: id, file, route/status, pages, title, authors, year, doi,
                 venue, study design hints, sample-size hints, references[], sections
  blocks.json    [{id: bNNNN, source_id, page, section, text}]
  materials.txt  readable block-anchored full text ("[b0001] (S01 p.2 §Results) ...")
  inventory.json figure/table mentions, numeric blocks, headings, per-source stats
  case.pretty.json / source_meta.json  (case.json copy + case_id/source fields)

Quotes in claims.json must be verbatim in the normalised block text; check_claims.py
verifies them. Never paraphrase a quote.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from skilllib import (  # noqa: E402
    extract_docx_paragraphs, extract_html_text, extract_pdf_pages, extract_pptx_text,
    make_blocks, norm_text, read_json, read_text, sha256_file, split_paragraphs, truncate, write_json,
)

SKIP_NAMES = {"case.json", "task.md", "config.json", "manifest.json", "public-manifest.json", "readme.md",
              "output-contract.md", "example-input.json", "resources.yaml"}
SKIP_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tif", ".tiff", ".svg", ".zip", ".tar", ".gz",
            ".xlsx", ".xls", ".pptx", ".potx", ".ppt", ".odp", ".mp4", ".wav", ".mp3", ".pyc"}
TEXT_EXT = {".txt", ".md", ".markdown", ".rst", ".csv", ".tsv", ".tex", ".bib", ".ris", ".yaml", ".yml", ".json"}

DOI_RE = re.compile(r"10\.\d{4,9}/[^\s\"'<>\]\)]+")
YEAR_RE = re.compile(r"\b(19|20)\d{2}\b")
REF_HEAD_RE = re.compile(r"^(?:references?|bibliography|参考文献|works cited)\s*[:.]?\s*$", re.I)
DESIGN_PATTERNS = [
    ("meta-analysis", r"meta[- ]analys[ie]s"), ("systematic review", r"systematic review"),
    ("randomized controlled trial", r"randomi[sz]ed (?:controlled )?trial|\bRCT\b"),
    ("cohort", r"\bcohort\b"), ("case-control", r"case[- ]control"), ("cross-sectional", r"cross[- ]sectional"),
    ("case report", r"case report"), ("case series", r"case series"), ("retrospective", r"retrospective"),
    ("prospective", r"prospective"), ("in vitro", r"in vitro"), ("in vivo", r"in vivo|animal model"),
    ("review", r"\b(?:narrative )?review\b"), ("preprint", r"bioRxiv|medRxiv|arXiv|preprint"),
    ("conference abstract", r"conference abstract|meeting abstract"),
]
SAMPLE_RE = re.compile(r"(?i)\bn\s*=\s*(\d[\d,]{1,6})|(\d[\d,]{1,6})\s+(?:participants|patients|subjects|individuals|mice|rats|samples|records|papers|studies)")


def detect_design(text):
    hits = []
    low = (text or "").lower()
    for name, pat in DESIGN_PATTERNS:
        if re.search(pat, low, re.I):
            hits.append(name)
    return hits


def guess_authors(first_text):
    lines = [ln.strip() for ln in (first_text or "").splitlines() if ln.strip()]
    for ln in lines[:8]:
        if re.match(r"^(abstract|summary|introduction|摘要)\b", ln, re.I):
            break
        if 10 <= len(ln) <= 220 and ("," in ln or " and " in ln or "·" in ln or "，" in ln):
            if not re.search(r"doi|http|www\.|@|university|institute|department", ln, re.I):
                return ln
    return ""


def guess_venue(first_text):
    for ln in (first_text or "").splitlines()[:15]:
        ln = ln.strip()
        if 3 <= len(ln) <= 160 and re.search(r"journal|proceedings|nature|science|cell\b|biorxiv|medrxiv|"
                                              r"arxiv|letters|reports|transactions|annals|quarterly|review", ln, re.I):
            if not re.match(r"^(abstract|summary)", ln, re.I):
                return ln
    return ""


def extract_file(path: Path, source_id: str):
    ext = path.suffix.lower()
    warnings = []
    if ext == ".pdf":
        pages, route, errors = extract_pdf_pages(path)
        if not pages:
            return [], {"parse_route": route, "parse_status": "failed", "warnings": errors or ["no text extracted"]}
        text_len = sum(len(p) for p in pages)
        status = "ok" if text_len >= 200 else "low_quality"
        if status != "ok":
            warnings.append("very little text extracted: possibly a scanned PDF")
        blocks = make_blocks(pages, source_id)
        first = (pages[0] or "")[:4000]
        return blocks, {"parse_route": route, "parse_status": status, "page_count": len(pages),
                        "warnings": warnings, "first_text": first}
    if ext in (".docx", ".doc"):
        items = extract_docx_paragraphs(path)
        chunks = ["\n\n".join(t for t, _, _ in items[i:i + 40]) for i in range(0, len(items), 40)]
        blocks = make_blocks(chunks, source_id)
        first = "\n".join(t for t, _, _ in items[:25])[:4000]
        return blocks, {"parse_route": "stdlib-zip-xml", "parse_status": "ok", "page_count": len(chunks),
                        "warnings": warnings, "first_text": first}
    if ext in (".pptx", ".potx", ".ppt"):
        items = extract_pptx_text(path)
        blocks = make_blocks([t for _, t in items], source_id)
        return blocks, {"parse_route": "stdlib-zip-xml", "parse_status": "ok", "page_count": len(items),
                        "warnings": warnings, "first_text": blocks[0]["text"][:2000] if blocks else ""}
    if ext in (".html", ".htm", ".xml"):
        txt = extract_html_text(path)
        blocks = make_blocks([txt], source_id)
        return blocks, {"parse_route": "html-parser", "parse_status": "ok", "page_count": 1,
                        "warnings": warnings, "first_text": txt[:4000]}
    if ext in TEXT_EXT:
        txt = read_text(path)
        if ext == ".json":
            try:
                txt = json.dumps(json.loads(txt), ensure_ascii=False, indent=2)
            except Exception:
                pass
        blocks = make_blocks([txt], source_id)
        return blocks, {"parse_route": "text", "parse_status": "ok", "page_count": 1,
                        "warnings": warnings, "first_text": txt[:4000]}
    return [], {"parse_route": "unsupported", "parse_status": "failed", "warnings": ["unsupported extension"]}


def metadata_for(src, blocks):
    first = src.get("first_text") or ""
    if not first and blocks:
        first = blocks[0]["text"][:4000]
    first_lines = [ln.strip() for ln in first.splitlines() if ln.strip()]
    title = ""
    skip = {"abstract", "summary", "introduction", "摘要", "关键词", "keywords"}
    for ln in first_lines[:6]:
        low = ln.lower().rstrip(":")
        if low in skip or len(ln) < 8 or len(ln) > 300 or re.match(r"^(doi|http|www)", low):
            continue
        title = ln
        break
    if not title:
        title = Path(src["file"]).stem
    years = YEAR_RE.findall(first) if False else [m.group(0) for m in YEAR_RE.finditer(first)]
    year = None
    if years:
        try:
            year = max(int(y) for y in years)
        except Exception:
            year = None
    doi = None
    m = DOI_RE.search(first)
    if m:
        doi = m.group(0).rstrip(".,;)]}）")
    authors = guess_authors(first)
    venue = guess_venue(first)
    full_text = norm_text(" ".join(b["text"] for b in blocks))
    designs = detect_design(full_text)
    samples = []
    for m in SAMPLE_RE.finditer(full_text):
        val = m.group(1) or m.group(2)
        if val:
            samples.append({"hint": m.group(0).strip(), "value": int(val.replace(",", ""))})
        if len(samples) >= 10:
            break
    return {
        "title": title, "title_source": "first_page" if title != Path(src["file"]).stem else "filename",
        "authors": authors, "year": year, "doi": doi, "venue": venue,
        "study_design_hints": designs, "sample_size_hints": samples,
    }


def parse_references(blocks_by_src):
    out = {}
    for sid, bs in blocks_by_src.items():
        refs = []
        in_refs = False
        for b in bs:
            t = b["text"].strip()
            if REF_HEAD_RE.match(t) and len(t) < 40:
                in_refs = True
                continue
            if in_refs:
                if b.get("section") and b["section"] not in ("references", "bibliography", "参考文献") and \
                        len(t) < 60 and re.match(r"^(appendix|supplementary|acknowledg|funding|data availability)",
                                                 t, re.I):
                    in_refs = False
                    continue
                if t:
                    refs.append({"block": b["id"], "page": b.get("page"),
                                 "text": re.sub(r"\s+", " ", t)[:600]})
        out[sid] = refs[:300]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="/input")
    ap.add_argument("--work", default="/app/work")
    args = ap.parse_args()
    inp, work = Path(args.input), Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    files = sorted(p for p in inp.rglob("*") if p.is_file()) if inp.is_dir() else [inp]
    case_obj = read_json(inp / "case.json", {}) if inp.is_dir() else {}
    if case_obj:
        write_json(work / "case.pretty.json", case_obj)
        meta = {"case_id": str(case_obj.get("case_id") or ""),
                "case_source": case_obj.get("source"),
                "task_instruction": case_obj.get("task_instruction") or case_obj.get("instruction") or "",
                "output_contract": case_obj.get("output_contract") or {}}
        write_json(work / "source_meta.json", meta)
    sources, blocks = [], []
    sid = 0
    for p in files:
        low, ext = p.name.lower(), p.suffix.lower()
        if low in SKIP_NAMES or low.startswith(".") or ext in SKIP_EXT or ext in (".pptx", ".potx", ".ppt"):
            continue
        sid += 1
        source_id = f"S{sid:02d}"
        blks, info = extract_file(p, source_id)
        src = {"source_id": source_id, "file": str(p), "name": p.name, "bytes": p.stat().st_size,
               "sha256": sha256_file(p)[:16], **info}
        src.pop("first_text", None)
        if blks:
            src.update(metadata_for({**src, "first_text": info.get("first_text", "")}, blks))
        else:
            src.update({"title": p.stem, "authors": "", "year": None, "doi": None, "venue": "",
                        "study_design_hints": [], "sample_size_hints": []})
            src["parse_status"] = info.get("parse_status", "failed")
        sources.append(src)
        blocks.extend(blks)

    blocks_by_src = {}
    for b in blocks:
        blocks_by_src.setdefault(b["source_id"], []).append(b)
    refs_by_src = parse_references(blocks_by_src)
    for s in sources:
        s["references"] = refs_by_src.get(s["source_id"], [])
        s["reference_count"] = len(s["references"])
        bs = blocks_by_src.get(s["source_id"], [])
        s["blocks"] = len(bs)
        s["chars"] = sum(len(b["text"]) for b in bs)
        s["sections"] = list(dict.fromkeys(b.get("section") for b in bs if b.get("section")))
    write_json(work / "sources.json", sources)
    write_json(work / "blocks.json", blocks)
    (work / "materials.txt").write_text(
        "\n".join(f"[{b['id']}] ({b['source_id']}"
                  + (f" p.{b['page']}" if b.get("page") else "")
                  + (f" §{b['section']}" if b.get("section") else "") + f")\n{b['text']}\n" for b in blocks),
        encoding="utf-8")

    # inventory
    fig_re = re.compile(r"(?i)\b(?:fig(?:ure)?\.?\s*\d+[a-z]?|table\s*\d+[a-z]?)\b|图\s*\d+|表\s*\d+")
    num_re = re.compile(r"(?<!\w)\d+(?:\.\d+)?\s*(?:%|％|pp|ms|min|h|°C|mg|kg|mL|nm|mm|cm|km|Hz|kHz|MHz|GHz|eV|mV|mA|dB|fold|倍|例|人|天|周|月|年)?")
    inv = {"sources": [], "sections": [], "figure_table_mentions": [], "numeric_blocks": [], "reference_entries": []}
    for s in sources:
        inv["sources"].append({"source_id": s["source_id"], "file": s["name"], "title": s.get("title"),
                               "year": s.get("year"), "doi": s.get("doi"), "pages": s.get("page_count"),
                               "blocks": s["blocks"], "chars": s["chars"], "design_hints": s.get("study_design_hints"),
                               "samples": s.get("sample_size_hints"), "parse_status": s.get("parse_status")})
        for b in blocks_by_src.get(s["source_id"], []):
            t = norm_text(b["text"])
            for m in fig_re.finditer(t):
                inv["figure_table_mentions"].append({"label": re.sub(r"\s+", " ", m.group(0)),
                                                     "block": b["id"], "source_id": s["source_id"],
                                                     "page": b.get("page"), "text": truncate(t, 160)})
                if len(inv["figure_table_mentions"]) >= 150:
                    break
            if num_re.search(t) and len(t) > 20:
                inv["numeric_blocks"].append({"block": b["id"], "source_id": s["source_id"], "page": b.get("page"),
                                              "text": truncate(t, 200)})
        for r in s.get("references", []):
            inv["reference_entries"].append({"source_id": s["source_id"], **r})
        for sec in s.get("sections", []):
            inv["sections"].append({"source_id": s["source_id"], "section": sec})
    inv["numeric_blocks"] = inv["numeric_blocks"][:120]
    inv["reference_entries"] = inv["reference_entries"][:200]
    write_json(work / "inventory.json", inv)

    print("SOURCES:")
    for s in sources:
        print(f"  {s['source_id']} {s['name']} | route={s.get('parse_route')} status={s.get('parse_status')} "
              f"pages={s.get('page_count')} blocks={s['blocks']} | title={truncate(s.get('title'), 60)!r} "
              f"year={s.get('year')} doi={s.get('doi')} design={s.get('study_design_hints')[:3]}")
    print("BLOCKS:", len(blocks), "| MATERIALS:", work / "materials.txt")
    print("INVENTORY: fig/table mentions", len(inv["figure_table_mentions"]), "| numeric blocks",
          len(inv["numeric_blocks"]), "| reference entries", len(inv["reference_entries"]))
    if not blocks:
        print("WARNING: no source text extracted. Check PDF extractors (probe_env.py); do not invent evidence.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
