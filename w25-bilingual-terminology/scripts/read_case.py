#!/usr/bin/env python3
"""Step 1: read a writing25 input.json, resolve every material path, report gaps.

Usage:
  python3 read_case.py --input cases/C02/input.json --work /tmp/work --render-cards
Writes <work>/case_plan.json and, with --render-cards, a readable source-cards.md
next to sources.json (the structured and readable versions are not double counted).
"""
import argparse, json, sys
from pathlib import Path


def resolve(base: Path, rel):
    if rel in (None, ""):
        return None
    p = (base / rel).resolve()
    return p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--work", default="")
    ap.add_argument("--render-cards", action="store_true")
    a = ap.parse_args()
    inp_path = Path(a.input).resolve()
    inp = json.loads(inp_path.read_text(encoding="utf-8"))
    base = inp_path.parent

    plan = {"input": str(inp_path), "mode": inp.get("mode"), "domain": inp.get("domain"),
            "subfield": inp.get("subfield"), "scope": inp.get("scope"),
            "target_term_count": inp.get("target_term_count"),
            "network_policy": inp.get("network_policy"),
            "output_directory": str(resolve(base, inp.get("output_directory"))),
            "paths": {}, "missing": [], "warnings": []}

    for key in ("source_index", "existing_library", "evidence_file", "change_requests",
                "instructions", "output_requirements"):
        p = resolve(base, inp.get(key))
        if p is None:
            continue
        plan["paths"][key] = str(p)
        if not p.exists():
            plan["missing"].append({"key": key, "path": str(p)})
        elif key == "source_index":
            try:
                src = json.loads(p.read_text(encoding="utf-8"))
                sources = src.get("sources") or []
                plan["sources"] = len(sources)
                plan["excerpts"] = sum(len(s.get("excerpts") or []) for s in sources)
                plan["languages"] = sorted({s.get("language") for s in sources if s.get("language")})
                plan["access"] = sorted({s.get("access") for s in sources if s.get("access")})
                if a.render_cards:
                    cards = p.parent / "source-cards.md"
                    lines = ["# 来源卡（source-cards）", "",
                             "本文件是 `sources.json` 的可读版，内容一一对应，不重复计数。", ""]
                    for s in sources:
                        lines += [f"## {s.get('source_id')} — {s.get('title')}", "",
                                  f"- work_id: `{s.get('work_id')}`",
                                  f"- 作者: {', '.join(s.get('authors') or [])}",
                                  f"- 年份/出处: {s.get('year')} · {s.get('venue')}",
                                  f"- 语言: {s.get('language')} · 类型: {s.get('source_type')}",
                                  f"- 链接: {s.get('url')}",
                                  f"- 实际阅读范围: {s.get('reading_scope')}",
                                  f"- 访问说明: {s.get('access_note', '')}", ""]
                        for e in s.get("excerpts") or []:
                            lines += [f"**{e.get('excerpt_id')}**（locator: {e.get('locator')}）", "",
                                      "> " + (e.get("quote") or ""), ""]
                    cards.write_text("\n".join(lines) + "\n", encoding="utf-8")
                    plan["source_cards"] = str(cards)
            except Exception as exc:  # noqa: BLE001
                plan["warnings"].append(f"source_index not parseable: {exc}")

    for key in ("existing_library", "evidence_file", "change_requests"):
        p = Path(plan["paths"][key]) if key in plan["paths"] else None
        if p and p.exists():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                if key == "existing_library":
                    plan["existing_terms"] = len(data.get("terms") or [])
                if key == "change_requests":
                    plan["change_requests"] = len(data.get("requests") or [])
            except Exception as exc:  # noqa: BLE001
                plan["warnings"].append(f"{key} not parseable: {exc}")

    if plan["missing"]:
        plan["warnings"].append("some material paths are missing; treat them as missing (not unread) and never invent content")
    if plan.get("sources") is not None and plan.get("target_term_count"):
        if plan["sources"] == 0:
            plan["warnings"].append("no sources found; build must produce pending-only and explain why")

    if a.work:
        w = Path(a.work); w.mkdir(parents=True, exist_ok=True)
        (w / "case_plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(plan, ensure_ascii=False, indent=2))
    return 0 if not plan["missing"] else 2


if __name__ == "__main__":
    sys.exit(main())
