#!/usr/bin/env python3
"""Read the runtime case for Writing-14 (grant proposal draft) and normalise it.

Usage:
    python3 scripts/read_case.py --input /input --work /app/work [--case /input/case.json]

What it does
  1. locates /input/case.json (or --case) and the organizer work order (in case.json or
     organizer-workorder.json);
  2. writes <work>/case_brief.json with case_id, output_contract, the seven sections,
     draft length range, planning months/unit cap, minimum risk/confirmation counts and
     the scientific limits -- everything downstream scripts need;
  3. extracts text from every material file in /input (PDF via pdftotext/pymupdf/pypdf/
     pdfplumber/builtin fallback, DOCX via zip+xml, JSON flattened, CSV/TSV/MD/TEX/TXT
     as text) into <work>/materials/ and indexes it in <work>/materials_index.json;
  4. prints a short brief. It never fabricates content and never resolves scientific
     claims: the agent must still read the materials.

The hidden case schema varies; this script is defensive (unknown fields are kept under
`raw_workorder`) and everything can be overridden by editing case_brief.json.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from pdf_text import extract_pdf_text  # noqa: E402

DEFAULT_SECTIONS = [
    ("background", "立项依据"), ("question", "科学问题"), ("goals", "研究目标"),
    ("content", "研究内容"), ("innovation", "创新点"), ("route", "技术路线"),
    ("foundation", "研究基础与可行性"),
]
CONFIG_NAMES = {"case.json", "organizer-workorder.json", "organizer_workorder.json",
                "task.md", "output-contract.md", "capability_scope.json",
                "resources.yaml", "environment.json"}
TEXT_EXT = {".txt", ".md", ".tex", ".csv", ".tsv", ".json", ".jsonl", ".html", ".htm",
            ".xml", ".rtf", ".bib", ".r", ".py", ".yaml", ".yml"}
MAX_TEXT_BYTES = 4_000_000


def jload(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8", errors="replace"))
    except Exception:  # noqa: BLE001
        return None


def flatten_json(obj, prefix="", out=None):
    out = [] if out is None else out

    def walk(o, pre):
        if isinstance(o, dict):
            for k, v in o.items():
                walk(v, f"{pre}.{k}" if pre else str(k))
        elif isinstance(o, list):
            for i, v in enumerate(o):
                walk(v, f"{pre}[{i}]")
        else:
            s = "" if o is None else str(o)
            out.append(f"{pre}: {s}" if pre else s)

    walk(obj, prefix)
    return out


def html_to_text(s: str) -> str:
    s = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", s)
    s = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>|</h[1-6]>", "\n", s)
    s = re.sub(r"<[^>]+>", " ", s)
    import html as _html
    s = _html.unescape(s)
    return re.sub(r"[ \t]+", " ", s)


def docx_text(p: Path) -> str:
    with zipfile.ZipFile(p) as z:
        names = [n for n in z.namelist() if n == "word/document.xml"]
        if not names:
            return ""
        xml = z.read(names[0]).decode("utf-8", "replace")
    paras = re.split(r"</w:p>", xml)
    out = []
    for para in paras:
        txt = "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", para))
        import html as _html
        txt = _html.unescape(txt).strip()
        if txt:
            out.append(txt)
    return "\n\n".join(out)


def extract_text(p: Path) -> tuple[str, str]:
    ext = p.suffix.lower()
    try:
        if ext == ".pdf":
            return extract_pdf_text(p)
        if ext == ".docx":
            return docx_text(p), "docx-zip"
        if ext in (".json", ".jsonl"):
            d = jload(p)
            if d is not None:
                return "\n".join(flatten_json(d)), "json-flatten"
            return p.read_text(encoding="utf-8", errors="replace"), "text"
        if ext in (".html", ".htm"):
            return html_to_text(p.read_text(encoding="utf-8", errors="replace")), "html"
        if ext in TEXT_EXT:
            raw = p.read_bytes()[:MAX_TEXT_BYTES]
            for enc in ("utf-8", "utf-8-sig", "gb18030", "latin-1"):
                try:
                    return raw.decode(enc), "text"
                except UnicodeDecodeError:
                    continue
            return raw.decode("utf-8", "replace"), "text"
    except Exception as e:  # noqa: BLE001
        return "", f"error:{type(e).__name__}"
    return "", "unsupported"


def first_int(pattern, *texts, default=None):
    for t in texts:
        if not isinstance(t, str):
            continue
        m = re.search(pattern, t)
        if m:
            try:
                return int(m.group(1))
            except Exception:  # noqa: BLE001
                pass
    return default


def parse_range(text: str, default=(1600, 2600)):
    if isinstance(text, str):
        m = re.search(r"(\d{3,5})\s*(?:[–—~\-至到]|to)\s*(\d{3,5})", text)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            if 200 <= a <= b <= 20000:
                return [a, b]
    return list(default)


def build_brief(case: dict, workorder: dict | None, input_dir: Path) -> dict:
    wo = workorder or case.get("organizer_workorder") or case.get("organizer-workorder") \
        or case.get("workorder") or {}
    if not isinstance(wo, dict):
        wo = {}
    src = case.get("source") if isinstance(case.get("source"), dict) else {}
    task_text = case.get("task_instruction") or ""
    # sections
    sections = []
    raw_sections = wo.get("sections") or case.get("sections") or []
    if isinstance(raw_sections, dict):
        raw_sections = [{"id": k, "title": v if isinstance(v, str) else str(v)}
                        for k, v in raw_sections.items()]
    for i, s in enumerate(raw_sections):
        if isinstance(s, str):
            s = {"id": s, "title": s}
        if not isinstance(s, dict):
            continue
        sid = str(s.get("id") or s.get("key") or f"section_{i+1}")
        title = str(s.get("title") or s.get("name") or sid)
        sections.append({"id": sid, "title": title,
                         "minimum": str(s.get("minimum") or s.get("requirement") or "")})
    if not sections:
        sections = [{"id": i, "title": t, "minimum": ""} for i, t in DEFAULT_SECTIONS]
    # planning numbers
    months = wo.get("planning_months")
    try:
        months = int(months)
    except Exception:  # noqa: BLE001
        months = first_int(r"(\d+)\s*个?月", wo.get("consistency") or "", default=12)
    cap = wo.get("planning_unit_cap")
    try:
        cap = int(cap)
    except Exception:  # noqa: BLE001
        cap = first_int(r"(?:不超|不超过|≤|<=|上限)\s*(\d+)", wo.get("consistency") or "",
                        default=100)
    consistency = wo.get("consistency") or ""
    goals = first_int(r"提出\s*(\d+)\s*个", consistency, default=None)
    if goals is None:
        m = re.search(r"G1\s*/\s*G2\s*/\s*G3", consistency)
        goals = 3 if m else 3
    required = wo.get("required_supporting_files") or []
    req_text = " ".join(str(x) for x in required)
    risks_min = first_int(r"至少\s*(\d+)\s*项风险", req_text, wo.get("consistency") or "",
                          default=None) or 3
    confirm_min = first_int(r"至少\s*(\d+)\s*项人工确认", req_text,
                            wo.get("consistency") or "", default=None) or 2
    sb = wo.get("source_basis") if isinstance(wo.get("source_basis"), dict) else {}
    applicant_supplied = sb.get("applicant_owned_preliminary_results_supplied")
    if applicant_supplied is None:
        applicant_supplied = case.get("applicant_owned_preliminary_results_supplied")
    funder_notice = sb.get("actual_funder_notice_supplied")
    if funder_notice is None:
        funder_notice = case.get("actual_funder_notice_supplied")
    brief = {
        "case_id": str(case.get("case_id") or case.get("id") or "case"),
        "topic_title": case.get("topic_title") or case.get("title") or "",
        "difficulty": case.get("difficulty", ""),
        "domain": case.get("domain", ""),
        "material_version": case.get("material_version", ""),
        "task_instruction": task_text,
        "source": src,
        "source_paper": wo.get("source_basis", {}).get("published_paper") or src.get("paper_id") or "",
        "external_authors": sb.get("external_authors") or case.get("external_authors") or [],
        "applicant_owned_preliminary_results_supplied": applicant_supplied,
        "actual_funder_notice_supplied": funder_notice,
        "resource_availability_evidence_supplied": sb.get("resource_availability_evidence_supplied"),
        "workorder_id": wo.get("id") or "",
        "workorder_version": str(wo.get("version") or ""),
        "workorder_authority": wo.get("authority") or "",
        "workorder_task": wo.get("task") or "",
        "sections": sections,
        "draft_size_text": wo.get("draft_size") or case.get("draft_size") or "",
        "draft_char_range": parse_range(wo.get("draft_size") or case.get("draft_size") or ""),
        "planning_months": months or 12,
        "planning_unit_cap": cap or 100,
        "planning_unit_meaning": wo.get("planning_unit_meaning") or "",
        "consistency": consistency,
        "goals_count": goals,
        "required_supporting_files": [str(x) for x in required],
        "risks_min": risks_min,
        "confirmations_min": confirm_min,
        "scientific_limits": wo.get("scientific_limits") or case.get("scientific_limits") or [],
        "output_contract": case.get("output_contract") or {},
        "input_dir": str(input_dir),
        "raw_workorder": wo,
    }
    return brief


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="/input")
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--case", default="")
    a = ap.parse_args()
    inp = Path(a.input)
    work = Path(a.work)
    work.mkdir(parents=True, exist_ok=True)
    candidates = [Path(a.case)] if a.case else []
    candidates += [inp / "case.json", inp / "task.json", inp / "input" / "case.json"]
    case_path = next((p for p in candidates if p.is_file()), None)
    if case_path is None:
        print("ERROR: no case.json found. Candidates tried:", [str(p) for p in candidates])
        return 2
    case = jload(case_path) or {}
    workorder = None
    for nm in ("organizer-workorder.json", "organizer_workorder.json", "workorder.json"):
        p = inp / nm
        if p.is_file():
            workorder = jload(p)
            break
    if workorder is None and isinstance(case.get("organizer_workorder"), dict):
        workorder = case["organizer_workorder"]
    brief = build_brief(case, workorder, inp)
    (work / "case_brief.json").write_text(json.dumps(brief, ensure_ascii=False, indent=1),
                                         encoding="utf-8")
    (work / "case.json").write_text(json.dumps(case, ensure_ascii=False, indent=1),
                                    encoding="utf-8")

    # ---- materials ----
    mat_dir = work / "materials"
    mat_dir.mkdir(parents=True, exist_ok=True)
    index = []
    skip = set(CONFIG_NAMES)
    files = []
    for p in sorted(inp.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(inp)
        if p.name in skip and len(rel.parts) == 1:
            continue
        if any(part in ("__pycache__", ".git") for part in rel.parts):
            continue
        files.append(p)
    for i, p in enumerate(files):
        rel = p.relative_to(inp)
        safe = re.sub(r"[^A-Za-z0-9_.\-]+", "_", str(rel).replace("/", "__"))[:80]
        txt, backend = extract_text(p)
        out_name = f"{i:02d}_{safe}.txt"
        (mat_dir / out_name).write_text(txt, encoding="utf-8")
        index.append({
            "index": i,
            "source_path": str(rel),
            "kind": p.suffix.lower().lstrip(".") or "text",
            "bytes": p.stat().st_size,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
            "text_file": out_name,
            "chars": len(txt),
            "backend": backend,
            "ocr_warning": backend in ("none", "builtin-fallback") and p.suffix.lower() == ".pdf"
                            and len(txt) < 200,
        })
    (work / "materials_index.json").write_text(json.dumps(index, ensure_ascii=False, indent=1),
                                               encoding="utf-8")

    print("CASE", brief["case_id"], "|", brief["topic_title"], "|", brief["domain"])
    print("sections:", ", ".join(f"{s['id']}:{s['title']}" for s in brief["sections"]))
    print("draft chars:", brief["draft_char_range"], "| months:", brief["planning_months"],
          "| unit cap:", brief["planning_unit_cap"], "| goals:", brief["goals_count"],
          "| risks>=", brief["risks_min"], "| confirmations>=", brief["confirmations_min"])
    print("applicant_owned_preliminary_results_supplied:",
          brief["applicant_owned_preliminary_results_supplied"],
          "| funder_notice:", brief["actual_funder_notice_supplied"])
    print("output_contract keys:", ", ".join(brief["output_contract"].keys()) or "(none)")
    print("materials:")
    for r in index:
        print(f"  [{r['index']:02d}] {r['source_path']}  {r['bytes']}B -> {r['chars']} chars "
              f"({r['backend']}){'  OCR/EXTRACT-WARNING' if r['ocr_warning'] else ''}")
    print("wrote", work / "case_brief.json", "and", len(index), "materials")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
