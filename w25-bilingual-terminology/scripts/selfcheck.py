#!/usr/bin/env python3
"""Synthetic end-to-end self-test (no case answers; content is invented).

Covers: build contract -> validation -> tamper detection -> audit rules ->
change engine (merge/modify/alias/source merge) -> determinism -> summary.
Run: python3 selfcheck.py --work /tmp/termlib-selfcheck
"""
import argparse, copy, json, shutil, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import termlib as T

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent


def synth_sources():
    return {
        "schema_version": "writing25-sources@1.0", "library_id": "synthetic-demo",
        "domain": "合成示例领域", "subfield": "演示子方向", "frozen_at": "2026-01-01",
        "sources": [
            {"source_id": "S-01", "work_id": "doi:10.0000/demo1", "title": "A demo paper on widget porosity",
             "authors": ["A. Author"], "year": 2020, "venue": "Demo Journal 1, 1-10", "language": "en",
             "url": "https://example.org/demo1", "alt_urls": ["https://example.org/demo1-publisher"],
             "source_type": "journal_article", "access": "abstract_only",
             "reading_scope": "Abstract only", "access_note": "synthetic",
             "excerpts": [
                 {"excerpt_id": "EX-01", "quote": "Widget porosity is the fraction of void volume in a widget.", "locator": "Abstract, sentence 1"},
                 {"excerpt_id": "EX-02", "quote": "The adsorption isotherm records uptake versus relative pressure at constant temperature.", "locator": "Abstract, sentence 2"}]},
            {"source_id": "S-02", "work_id": "std:demo-2", "title": "演示标准 第1部分：术语",
             "authors": ["演示委员会"], "year": 2021, "venue": "演示国家标准", "language": "zh",
             "url": "https://example.org/demo-zh", "alt_urls": [],
             "source_type": "standard", "access": "partial_text",
             "reading_scope": "第3章 术语和定义", "access_note": "synthetic",
             "excerpts": [
                 {"excerpt_id": "EX-03", "quote": "3.1 孔容 pore volume 单位质量样品中孔道的体积。", "locator": "第3章 术语和定义 3.1"},
                 {"excerpt_id": "EX-04", "quote": "3.2 孔径 pore size 孔宽，比如圆柱形孔的直径或狭缝孔两壁间的距离。", "locator": "第3章 术语和定义 3.2"}]}
        ]
    }


def synth_library(sources):
    docs = T.empty_library("synthetic-demo", "合成示例领域", "演示子方向", "0.9.0")
    docs["terms"]["scope"] = ["演示子方向"]
    docs["sources"] = sources
    docs["sources"].update({"library_version": "0.9.0"})
    docs["evidence"]["evidence"] = [
        {"evidence_id": "EV-001", "term_id": "T-001", "source_id": "S-01", "excerpt_id": "EX-01",
         "quote": "Widget porosity is the fraction of void volume in a widget.", "locator": "Abstract, sentence 1",
         "support_type": "definition", "concept_note": "synthetic definition", "reading_scope": "abstract_only"},
        {"evidence_id": "EV-002", "term_id": "T-002", "source_id": "S-02", "excerpt_id": "EX-03",
         "quote": "3.1 孔容 pore volume 单位质量样品中孔道的体积。", "locator": "第3章 术语和定义 3.1",
         "support_type": "bilingual_mapping", "concept_note": "synthetic bilingual entry", "reading_scope": "partial_text"},
        {"evidence_id": "EV-003", "term_id": "T-002", "source_id": "S-02", "excerpt_id": "EX-04",
         "quote": "3.2 孔径 pore size 孔宽，比如圆柱形孔的直径或狭缝孔两壁间的距离。", "locator": "第3章 术语和定义 3.2",
         "support_type": "term_usage", "concept_note": "synthetic usage", "reading_scope": "partial_text"},
    ]
    docs["terms"]["terms"] = [
        {"term_id": "T-001", "zh": "孔隙率", "en": "widget porosity", "subfield": "演示子方向",
         "definition": "合成示例定义：widget 中空隙所占比例。", "usage_boundary": "仅用于合成示例；与孔容（体积）不同。",
         "aliases": [], "evidence_ids": ["EV-001"], "status": "collected", "status_reason": "",
         "first_seen_version": "0.9.0", "last_updated_version": "0.9.0"},
        {"term_id": "T-002", "zh": "孔容", "en": "pore volume", "subfield": "演示子方向",
         "definition": "合成示例定义：单位质量样品中孔道的体积。", "usage_boundary": "仅在合成示例中使用。",
         "aliases": ["孔体积"], "evidence_ids": ["EV-002", "EV-003"], "status": "collected", "status_reason": "",
         "first_seen_version": "0.9.0", "last_updated_version": "0.9.0"},
    ]
    docs["pending"]["terms"] = [
        {"term_id": "P-001", "zh": "等量吸附热", "en": "isosteric heat", "subfield": "演示子方向",
         "definition": "", "usage_boundary": "", "aliases": [], "evidence_ids": [],
         "status": "pending", "status_reason": "missing_source: 合成示例中没有定义性原文。"}
    ]
    return docs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="/tmp/termlib-selfcheck")
    a = ap.parse_args()
    work = Path(a.work)
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)

    # 1. build
    sources = synth_sources()
    T.save_json(work / "sources.json", sources)
    out = subprocess.run([sys.executable, str(HERE / "mine_candidates.py"), "--sources", str(work / "sources.json"),
                          "--out", str(work / "candidates.json")], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    cand = json.loads((work / "candidates.json").read_text())
    pairs = [c for c in cand["candidates"] if c["kind"] == "bilingual_pair"]
    assert any(c["zh"] == "孔容" and "pore volume" in c["en"] for c in pairs), pairs
    print(f"PASS mining: {cand['count']} candidates, {len(pairs)} bilingual pairs")

    docs = synth_library(sources)
    res = T.validate_library(docs)
    assert res["ok"], res
    print(f"PASS build validation: collected={res['stats']['collected']} pending={res['stats']['pending']}")

    # 2. tamper detection: quote must match source excerpt verbatim
    bad = copy.deepcopy(docs)
    bad["evidence"]["evidence"][0]["quote"] = "Widget porosity is the proportion of void volume in a widget."
    assert not T.validate_library(bad)["ok"]
    print("PASS tamper detection: altered quote rejected")

    # 3. audit rules: duplicate, wrong unit, wrong mapping
    broken = copy.deepcopy(docs)
    broken["terms"]["terms"].append(dict(broken["terms"]["terms"][0], term_id="T-000", zh="孔隙率", en="widget porosity"))
    broken["terms"]["terms"].append({"term_id": "T-009", "zh": "介孔", "en": "mesopore", "subfield": "演示子方向",
                                     "definition": "孔径介于 2 和 50 μm 的孔。", "usage_boundary": "合成示例",
                                     "aliases": [], "evidence_ids": ["EV-002"], "status": "collected", "status_reason": ""})
    broken["terms"]["terms"].append({"term_id": "T-010", "zh": "孔径分布", "en": "pore volume distribution", "subfield": "演示子方向",
                                     "definition": "合成示例", "usage_boundary": "合成示例",
                                     "aliases": [], "evidence_ids": ["EV-002"], "status": "collected", "status_reason": ""})
    codes = {i["code"] for i in T.audit_library(broken)}
    for need in ("duplicate_term", "unit_suspect", "mapping_suspect"):
        assert need in codes, (need, codes)
    print(f"PASS audit: flagged {sorted(codes)}")

    # 4. change engine: merge duplicate, fix boundary, alias, merge source entry
    req = {"requests": [
        {"request_id": "R-1", "title": "合并重复词形", "ops": [{"op": "merge_term", "from": "T-000", "into": "T-001", "reason": "same term"}]},
        {"request_id": "R-2", "title": "修正单位", "ops": [{"op": "set_field", "term_id": "T-002", "field": "usage_boundary", "value": "单位 cm3/g，不等同于孔隙率。", "reason": "unit fix"}]},
        {"request_id": "R-3", "title": "补充别名", "ops": [{"op": "add_alias", "term_id": "T-002", "alias": "总孔容", "reason": "standard alias"}]},
        {"request_id": "R-4", "title": "同源入口合并", "ops": [{"op": "merge_source", "from": "S-02", "into": "S-01", "reason": "same work, two entry points"}]},
    ]}
    T.save_json(work / "requests.json", req)
    lib = synth_library(sources)
    lib["terms"]["terms"].append(dict(lib["terms"]["terms"][0], term_id="T-000"))  # stale duplicate
    T.write_library(work / "lib", lib)
    results = []
    for i in (1, 2):
        d = work / f"v{i}"
        r = subprocess.run([sys.executable, str(HERE / "maintain_library.py"), "--library", str(work / "lib"),
                            "--requests", str(work / "requests.json"), "--outdir", str(d), "--version", "1.0.0",
                            "--case-id", "SYN", "--mode", "maintain", "--date", "2026-01-01"],
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
        results.append((json.loads((d / "terms.json").read_text()), json.loads((d / "changes.json").read_text())))
    assert results[0] == results[1], "change engine not deterministic"
    terms, changes = results[0]
    ids = {t["term_id"] for t in terms["terms"]}
    assert "T-000" not in ids and "T-001" in ids
    assert any(c["type"] == "merge" and c["related_term_ids"] == ["T-000"] for c in changes["changes"])
    assert any(c["type"] == "source_merge" for c in changes["changes"])
    srcs = json.loads((work / "v1" / "sources.json").read_text())["sources"]
    assert [s["source_id"] for s in srcs] == ["S-01"]
    ev = json.loads((work / "v1" / "evidence.json").read_text())["evidence"]
    assert all(e["source_id"] == "S-01" for e in ev), "evidence not re-pointed"
    print(f"PASS change engine: {len(changes['changes'])} changes, deterministic, evidence re-pointed")

    # 5. finalize gate
    fin = subprocess.run([sys.executable, str(HERE / "finalize.py"), "--library", str(work / "v1"),
                          "--target", "2", "--version", "1.0.0"], capture_output=True, text=True)
    assert fin.returncode == 0, fin.stdout + fin.stderr
    assert json.loads(fin.stdout)["result"] == "PASS"
    print("PASS finalize: result=PASS")

    # 6. summary
    summary = T.build_summary(results[0][0] and T.read_library(work / "v1"), case_id="SYN", mode="maintain")
    assert "待补证" in summary and "关键修订" in summary
    print("PASS summary: generated")
    print("SELFCHECK PASS (synthetic, no case answers)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
