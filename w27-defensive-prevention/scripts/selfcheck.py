#!/usr/bin/env python3
"""Synthetic end-to-end self-test for the discussion-drafting Skill.

All content is invented; no fixed-case answers are included.
Run: python3 selfcheck.py --work /tmp/drafting-skill-selfcheck
"""
import argparse, json, shutil, subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent

EVIDENCE_JSON = {
    "study_design": "非随机、单中心设计；样本量 120 例；未设盲",
    "primary_results": "产物浓度较对照组提高 23%（95%CI 11%–35%，p = 0.01）",
    "comparison": "菌体量两组无显著差异（p = 0.62）",
    "negative_results": ["菌体量两组无显著差异"],
    "limitations": ["样本量 120 例，未具备检出 10% 以下差异的把握度"],
    "mechanism": "底物摄取速率提高",
    "scale_up": "5 L 放大实验中产物浓度提高 18%（95%CI 7%–29%）",
    "author_next_steps": "在独立中心验证"
}
EVIDENCE_MD = """# 研究记录（合成示例）

- 设计：非随机、单中心；样本量 120 例；未设盲。
- 主要结果：产物浓度较对照组提高 23%（95%CI 11%–35%，p = 0.01）。
- 比较：菌体量两组无显著差异（p = 0.62）。
- 限制：样本量 120 例，未具备检出 10% 以下差异的把握度。
- 机制：底物摄取速率提高。
- 放大：5 L 放大实验中产物浓度提高 18%（95%CI 7%–29%）。
- 后续：在独立中心验证。
"""
OUTLINE = """# 讨论提纲（来源状态示例）

- 主要结果：产物浓度较对照组提高 23%（记录确认）
- 比较：菌体量两组无显著差异（阴性结果，记录确认）
- 机制：底物摄取速率提高（记录确认）
- 放大：5 L 放大实验提高 18%（记录确认）
- 待核实：是否还有其他因素影响产物浓度？
- 设计边界：非随机、单中心、120 例、把握度（记录确认）
- 后续：在独立中心验证（作者建议）
"""
GOOD = ("本研究比较了对照组与处理组的产物浓度与菌体量。产物浓度较对照组提高 23%（95%CI 11%–35%，p = 0.01），"
        "5 L 放大实验中提高 18%（95%CI 7%–29%）；菌体量两组无显著差异（p = 0.62）。机制上，结果与底物摄取速率提高一致。"
        "本研究为非随机、单中心设计，样本量 120 例，未具备检出 10% 以下差异的把握度，因此结论仅适用于当前条件。"
        "后续将在独立中心验证。")
BAD = ("本研究显示产物浓度提高 23%，且该结果在所有情况下均适用，有效率达 99%。然而，这一结论可能受其他因素影响，"
       "不能排除其他因素的干扰。菌体量变化的意义尚待进一步研究。样本量限制可能导致结果不可靠，未来仍需更多研究，"
       "我们认为还需要更多工作来确认这些发现，并建议读者谨慎解读。")
TASK = ("根据研究记录起草 120—220 字中文讨论，比较产物浓度与菌体结果，准确交代实验设计、点估计、区间、机制与放大验证范围，"
        "并衔接作者的后续工作。只输出完整正文；字数是编辑目标，无需终端计数。只用给定资料，不联网。")


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="/tmp/drafting-skill-selfcheck")
    a = ap.parse_args()
    w = Path(a.work)
    if w.exists():
        shutil.rmtree(w)
    (w / "materials").mkdir(parents=True)
    (w / "materials" / "evidence.json").write_text(json.dumps(EVIDENCE_JSON, ensure_ascii=False, indent=2), encoding="utf-8")
    (w / "materials" / "evidence.md").write_text(EVIDENCE_MD, encoding="utf-8")
    (w / "materials" / "outline.md").write_text(OUTLINE, encoding="utf-8")
    case = {"case_id": "SYN", "question_id": "DW01", "task": TASK,
            "materials": ["materials/evidence.json", "materials/evidence.md", "materials/outline.md"],
            "output_mode": "natural_text", "network": "not_needed"}
    (w / "input.json").write_text(json.dumps(case, ensure_ascii=False, indent=2), encoding="utf-8")

    # 1. read_case
    r = run([sys.executable, str(HERE / "read_case.py"), "--case", str(w / "input.json"), "--work", str(w)])
    assert r.returncode == 0, r.stdout + r.stderr
    plan = json.loads(r.stdout)
    assert plan["word_range"] == [120, 220] and len(plan["materials"]) == 3 and not plan["missing"], plan
    print("PASS read_case: 3 materials resolved, word range 120-220 parsed")

    # 2. ledger
    r = run([sys.executable, str(HERE / "build_ledger.py"), "--case", str(w / "input.json"), "--out", str(w / "ledger.json")])
    assert r.returncode == 0, r.stderr
    ledger = json.loads((w / "ledger.json").read_text())
    # outline status check
    summary = json.loads(r.stdout)
    assert summary["outline_status"].get("unverified", 0) >= 1, summary
    assert summary["outline_status"].get("suggestion", 0) >= 1, summary
    assert "23%" in summary["numbers"] and "120" in summary["numbers"], summary["numbers"]
    assert ledger["negative"] and ledger["design"], summary["counts"]
    print(f"PASS ledger: {summary['counts']}, outline status {summary['outline_status']}")

    # 3. good draft passes
    (w / "good.txt").write_text(GOOD, encoding="utf-8")
    r = run([sys.executable, str(HERE / "draft_audit.py"), "--draft", str(w / "good.txt"),
             "--evidence-json", str(w / "materials" / "evidence.json"), "--evidence-md", str(w / "materials" / "evidence.md"),
             "--outline", str(w / "materials" / "outline.md"), "--word-range", "120", "220",
             "--out-json", str(w / "good_audit.json"), "--out-md", str(w / "good_audit.md")])
    assert r.returncode == 0, r.stdout + r.stderr
    ga = json.loads((w / "good_audit.json").read_text())
    assert ga["ok"], ga["errors"]
    print(f"PASS good draft: word_units={ga['word_units']}, warnings={len(ga['warnings'])}")

    # 4. bad draft is flagged
    (w / "bad.txt").write_text(BAD, encoding="utf-8")
    r = run([sys.executable, str(HERE / "draft_audit.py"), "--draft", str(w / "bad.txt"),
             "--evidence-json", str(w / "materials" / "evidence.json"), "--evidence-md", str(w / "materials" / "evidence.md"),
             "--outline", str(w / "materials" / "outline.md"), "--word-range", "120", "220",
             "--out-json", str(w / "bad_audit.json")])
    ba = json.loads((w / "bad_audit.json").read_text())
    assert not ba["ok"], ba
    assert any("99%" in e for e in ba["errors"]), ba["errors"]
    blob = " ".join(ba["warnings"])
    for need in ("unsupported_confounder", "boilerplate_future", "scope_inflation", "negative results"):
        assert need in blob, (need, ba["warnings"])
    assert ba["unverified_outline_hits"], ba
    print(f"PASS bad draft: errors={len(ba['errors'])}, warnings={len(ba['warnings'])}, unverified_hits={len(ba['unverified_outline_hits'])}")

    # 5. JSON/self-evaluation output is rejected
    (w / "jsonish.txt").write_text('{"case_id":"SYN","result":{"text":"x"}}', encoding="utf-8")
    r = run([sys.executable, str(HERE / "draft_audit.py"), "--draft", str(w / "jsonish.txt"),
             "--evidence-json", str(w / "materials" / "evidence.json"), "--out-json", str(w / "j.json")])
    j = json.loads((w / "j.json").read_text())
    assert not j["ok"] and any("JSON" in e for e in j["errors"]), j
    print("PASS jsonish draft: rejected (natural text only)")
    print("SELFCHECK PASS (synthetic, no case answers)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
