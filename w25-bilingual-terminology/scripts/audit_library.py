#!/usr/bin/env python3
"""Step 5 (audit mode): check an existing table + evidence for problems.

Usage:
  python3 audit_library.py --library <dir> --out-json audit-report.json --out-md audit-report.md
Exit code 0 = no error-severity issues, 1 = errors found.
The report is deterministic; it never edits the input files.
"""
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import termlib as T

SEV_ORDER = {"error": 0, "warning": 1, "info": 2}


def render_md(report: dict) -> str:
    lines = ["# 术语表审计报告", "",
             f"- 库标识：`{report['library_id']}` · 版本：`{report['library_version']}`",
             f"- 审计对象：{report['library_dir']}",
             f"- 统计：error {report['counts']['error']} / warning {report['counts']['warning']} / info {report['counts']['info']}",
             "", "## 问题清单", ""]
    if not report["issues"]:
        lines.append("未发现规则可检出的问题。")
    for sev in ("error", "warning", "info"):
        group = [i for i in report["issues"] if i["severity"] == sev]
        if not group:
            continue
        lines += [f"### {sev}（{len(group)}）", "", "| code | target | message | suggestion |", "|---|---|---|---|"]
        for i in group:
            msg = str(i["message"]).replace("|", "\\|")
            sug = str(i["suggestion"]).replace("|", "\\|")
            lines.append(f"| {i['code']} | {i['target']} | {msg} | {sug} |")
        lines.append("")
    lines += ["## 判定", "",
              "- 审计只依据输入文件中的表、证据与来源卡做规则检查；各项修订须逐条给出依据并写入 changes.json。",
              "- 不能因为规则未报错就视为学术核验通过。", ""]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--library", required=True)
    ap.add_argument("--out-json", default="")
    ap.add_argument("--out-md", default="")
    a = ap.parse_args()
    docs = T.read_library(a.library)
    # audit only needs terms/pending/sources/evidence; changes/run-log are optional
    missing = [k for k in ("terms", "pending", "sources", "evidence") if docs.get(k) is None]
    if missing:
        print(json.dumps({"ok": False, "missing": missing}, ensure_ascii=False))
        return 2
    for k in ("changes", "runlog"):
        if docs.get(k) is None:
            docs[k] = {"changes": [], "runs": []}
    issues = T.audit_library(docs)
    issues.sort(key=lambda i: (SEV_ORDER.get(i["severity"], 9), i["code"], str(i["target"])))
    counts = {s: sum(1 for i in issues if i["severity"] == s) for s in SEV_ORDER}
    report = {"schema_version": "writing25-audit@1.0",
              "library_id": docs["terms"].get("library_id"),
              "library_version": docs["terms"].get("library_version"),
              "library_dir": str(Path(a.library).resolve()),
              "counts": counts, "issues": issues}
    if a.out_json:
        Path(a.out_json).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out_json).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if a.out_md:
        Path(a.out_md).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out_md).write_text(render_md(report), encoding="utf-8")
    print(json.dumps({"ok": counts["error"] == 0, "counts": counts,
                      "codes": sorted({i["code"] for i in issues})}, ensure_ascii=False))
    return 0 if counts["error"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
