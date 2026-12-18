#!/usr/bin/env python3
"""Extract the manuscript into a checkable model + readable text.

Usage: python3 extract_manuscript.py --input /input --work /app/work [--file /input/manuscript.docx]

DOCX: writes <work>/manuscript_model.json (sections, styles, paragraphs with
roles/ids p0001…, tables t01, images/equations/footnotes/comments/fields) and
<work>/manuscript_model.txt (readable dump).
Any:  writes <work>/blocks.json + <work>/materials.txt with [pNNNN]/[tNN] anchors
      for reading and fact/source mapping.

Discover the manuscript file from --file or, if omitted, the only .docx/.dotx in
/input that is not named like a template.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from docxlib import extract_model, model_dump, normalise_text  # noqa: E402
from skilllib import extract_pdf_pages, make_blocks, read_text, sha256_file, write_json  # noqa: E402

META = {"case.json", "task.md", "config.json", "manifest.json", "public-manifest.json", "readme.md"}


def find_manuscript(inp: Path, explicit: str = ""):
    if explicit:
        return Path(explicit)
    cands = []
    if inp.is_dir():
        for p in sorted(inp.rglob("*")):
            if not p.is_file():
                continue
            low = p.name.lower()
            if low in META:
                continue
            if p.suffix.lower() in (".docx", ".dotx"):
                if "template" in low or "模板" in str(p).lower() or "样式" in str(p).lower():
                    continue
                cands.append(p)
    return cands[0] if cands else None


def blocks_from_model(model):
    blocks = []
    for p in model["paragraphs"]:
        if p["text"]:
            blocks.append({"id": p["id"], "source_id": "MANUSCRIPT", "page": None,
                           "section": p.get("role_guess", ""), "text": p["text"],
                           "style": p.get("style_name")})
    for t in model["tables"]:
        for ri, row in enumerate(t["rows"]):
            for ci, cell in enumerate(row):
                if cell:
                    blocks.append({"id": f"{t['id']}:r{ri}c{ci}", "source_id": "MANUSCRIPT", "page": None,
                                   "section": "table", "text": cell})
    return blocks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="/input")
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--file", default="")
    args = ap.parse_args()
    inp, work = Path(args.input), Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    man = find_manuscript(inp, args.file)
    if not man or not man.exists():
        print("ERROR: manuscript file not found. Pass --file /input/<manuscript>.docx")
        return 1
    aux = {
        "manuscript": str(man), "name": man.name, "sha256": sha256_file(man)[:16],
        "sources": [{"source_id": "MANUSCRIPT", "file": str(man), "name": man.name,
                     "sha256": sha256_file(man)[:16]}],
    }
    if man.suffix.lower() in (".docx", ".dotx"):
        model = extract_model(man)
        write_json(work / "manuscript_model.json", model)
        (work / "manuscript_model.txt").write_text(model_dump(model), encoding="utf-8")
        blocks = blocks_from_model(model)
        write_json(work / "blocks.json", blocks)
        (work / "materials.txt").write_text(
            "\n".join(f"[{b['id']}] ({b['section']}) {b['text']}" for b in blocks), encoding="utf-8")
        (work / "sources.json").write_text(
            __import__("json").dumps(aux["sources"], ensure_ascii=False, indent=2), encoding="utf-8")
        c = model["counts"]
        print(f"MANUSCRIPT: {man.name} | paragraphs={c['nonempty_paragraphs']} tables={c['tables']} "
              f"images={c['images']} equations={c['equations']} footnotes={c['footnotes']} "
              f"comments={c['comments']} fields={c['field_paragraphs']} sections={len(model['sections'])}")
        print("HEADINGS:", [(p["id"], p.get("role_guess"), p["text"][:50]) for p in model["paragraphs"]
                            if p.get("role_guess", "").startswith("heading")][:12])
        print("CAPTIONS:", [(p["id"], p.get("caption_kind"), p["text"][:60]) for p in model["paragraphs"]
                            if p.get("role_guess") == "caption"][:12])
        print("REFERENCE_ROLE:", sum(1 for p in model["paragraphs"] if p.get("role_guess") == "reference"))
        print("WROTE:", work / "manuscript_model.json", "|", work / "materials.txt")
        return 0
    # non-docx manuscript: extract text for reading; apply_template can rebuild a docx from it
    if man.suffix.lower() == ".pdf":
        pages, route, errs = extract_pdf_pages(man)
        text = "\n\n".join(pages)
        blocks = make_blocks(pages, "MANUSCRIPT")
    else:
        text = read_text(man)
        blocks = make_blocks([text], "MANUSCRIPT")
    write_json(work / "blocks.json", blocks)
    write_json(work / "sources.json", aux["sources"])
    (work / "materials.txt").write_text("\n".join(f"[{b['id']}] {b['text']}" for b in blocks), encoding="utf-8")
    print(f"MANUSCRIPT: {man.name} (non-docx, route={locals().get('route', 'text')}): "
          f"{len(blocks)} blocks. apply_template.py will rebuild a docx from these paragraphs (lossy; "
          f"recorded as a limitation).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
