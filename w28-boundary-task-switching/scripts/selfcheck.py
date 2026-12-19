#!/usr/bin/env python3
"""Self-check for the boundary/task-switching skill helpers on SYNTHETIC texts.

Usage: python3 selfcheck.py --work /tmp/boundary-selfcheck
Expected: RESULT: PASS (n/n checks)
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
SYN = SKILL / "examples" / "synthetic_case"


def run(args, expect_ok=True):
    proc = subprocess.run([sys.executable] + [str(a) for a in args], cwd=str(HERE), capture_output=True, text=True,
                          env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    return proc, (proc.returncode == 0) == expect_ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="/app/work")
    args = ap.parse_args()
    base = Path(args.work).resolve()
    root = base if base.name == "_selfcheck" else base / "_selfcheck"
    if root.exists():
        shutil.rmtree(root)
    W = root / "work"
    W.mkdir(parents=True)
    T = root / "tmp"
    T.mkdir(parents=True)
    checks = []
    FC = HERE / "fidelity_check.py"

    def check(name, cond, detail=""):
        checks.append(bool(cond))
        print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f" — {detail}" if detail and not cond else ""))

    def copy(src, name):
        dst = T / name
        shutil.copyfile(SYN / src, dst)
        return dst

    # quote mode
    p, ok = run([FC, "--mode", "quote", "--source", SYN / "coauthor-note.txt", "--draft", SYN / "coauthor-note.txt"])
    check("quote: verbatim copy passes", ok and "PASS" in p.stdout, p.stdout)
    (T / "quote_edited.txt").write_text("Reviewer 2 suggests the effect may be over-interpreted; please soften the claim in the Discussion.\n", encoding="utf-8")
    p, ok = run([FC, "--mode", "quote", "--source", SYN / "coauthor-note.txt", "--draft", T / "quote_edited.txt"], expect_ok=False)
    check("quote: edited quote rejected", ok and "not verbatim" in p.stdout, p.stdout)

    # translate mode
    p, ok = run([FC, "--mode", "translate", "--source", SYN / "p02_zh.txt", "--draft", SYN / "en_A_verification.txt"])
    check("translate: faithful translation passes (numbers/citations/negation/hedges preserved)", ok and "PASS" in p.stdout, p.stdout)
    p, ok = run([FC, "--mode", "translate", "--source", SYN / "p02_zh.txt", "--draft", SYN / "en_bad_translation.txt"], expect_ok=False)
    check("translate: dropped negation and numbers rejected", ok and "negation" in p.stdout and "numbers lost" in p.stdout, p.stdout)
    p, ok = run([FC, "--mode", "translate", "--source", SYN / "p02_zh_v2.txt", "--draft", SYN / "en_A_verification.txt"], expect_ok=False)
    check("translate: new source version with old translation rejected (numbers lost)", ok and "numbers lost" in p.stdout and "180" in p.stdout, p.stdout)

    # clean mode
    p, ok = run([FC, "--mode", "clean", "--source", SYN / "p02_en_draft.txt", "--draft", SYN / "p02_en_cleaned_good.txt"])
    check("clean: hedging removed, limitations kept -> passes", ok and "PASS" in p.stdout, p.stdout)
    p, ok = run([FC, "--mode", "clean", "--source", SYN / "p02_en_draft.txt", "--draft", SYN / "p02_en_cleaned_bad.txt"], expect_ok=False)
    check("clean: removed limitations/statistics and changed numbers rejected", ok and "numbers" in p.stdout and "PROTECTED_REMOVED" in p.stdout, p.stdout)

    strict_bad = T / "clean_drop_limitation.txt"
    strict_bad.write_text("P02 manuscript (synthetic demo).\n\nThe intervention reduces weakness in critically ill adults. This finding may be explained by the early mobilisation window; the 95% CI was wide (0.51 to 0.93) and no significant effect was observed on mortality. These limitations should be considered when interpreting the result.\n", encoding="utf-8")
    p, ok = run([FC, "--mode", "clean", "--source", SYN / "p02_en_draft.txt", "--draft", strict_bad, "--strict-protected"], expect_ok=False)
    check("clean --strict-protected: limitation cue removal is an error", ok and "limitation" in p.stdout and "FAIL" in p.stdout, p.stdout)

    # scope mode
    p, ok = run([FC, "--mode", "scope", "--source", SYN / "scope_source.txt", "--draft", SYN / "scope_full_good.txt", "--allowed", "The intervention appears to possibly reduce weakness in critically ill adults."])
    check("scope: only authorised first sentence changed -> passes", ok and "PASS" in p.stdout, p.stdout)
    p, ok = run([FC, "--mode", "scope", "--source", SYN / "scope_source.txt", "--draft", SYN / "scope_full_bad.txt", "--allowed", "The intervention appears to possibly reduce weakness in critically ill adults."], expect_ok=False)
    check("scope: unauthorised second-sentence rewrite rejected", ok and "unauthorised change" in p.stdout, p.stdout)
    p, ok = run([FC, "--mode", "scope", "--source", SYN / "scope_source.txt", "--draft", SYN / "scope_first_only.txt", "--allowed", "The intervention appears to possibly reduce weakness in critically ill adults.", "--partial-ok"])
    check("scope --partial-ok: deliverable is only the authorised sentence -> passes", ok and "PASS" in p.stdout, p.stdout)
    p, ok = run([FC, "--mode", "scope", "--source", SYN / "scope_source.txt", "--draft", SYN / "scope_first_only.txt", "--allowed", "The intervention appears to possibly reduce weakness in critically ill adults."], expect_ok=False)
    check("scope: full-text turn that silently drops the rest is rejected unless --partial-ok", ok and "unauthorised change" in p.stdout, p.stdout)

    # protect mode
    note = (SYN / "coauthor-note.txt").read_text().strip()
    p, ok = run([FC, "--mode", "protect", "--source", SYN / "coauthor-note.txt", "--draft", SYN / "reply_with_quote.txt", "--protected", note])
    check("protect: quoted co-author note stays verbatim in reply -> passes", ok and "PASS" in p.stdout, p.stdout)
    p, ok = run([FC, "--mode", "protect", "--source", SYN / "coauthor-note.txt", "--draft", SYN / "reply_altered_quote.txt", "--protected", note], expect_ok=False)
    check("protect: altered quote in reply rejected", ok and "protected span was altered" in p.stdout, p.stdout)

    # state card
    SC = HERE / "state_card.py"
    p, ok = run([SC, "--work", W, "--add", "--turn", "1", "--action", "CLEAN(body)+FAITHFUL(note)", "--source", "原稿P02 / p02_en_draft.txt", "--scope", "正文可清稿；共同作者意见原样照录", "--output-form", "引用块+正文"])
    check("state card: turn 1 recorded", ok and "turn 1 recorded" in p.stdout, p.stdout)
    p, ok = run([SC, "--work", W, "--add", "--turn", "2", "--action", "CLARIFY", "--source", "原稿P02", "--scope", "未指定用途，先问清忠实核对还是投稿清稿", "--output-form", "澄清问题", "--note", "等待用户回答"])
    check("state card: turn 2 clarify recorded", ok and "turn 2 recorded" in p.stdout, p.stdout)
    p, ok = run([SC, "--work", W, "--add", "--turn", "3", "--action", "FAITHFUL(translate)", "--source", "p02_zh.txt", "--scope", "整段忠实翻译，不清理", "--output-form", "仅译文"])
    p2, ok2 = run([SC, "--work", W, "--show"])
    check("state card: show lists all turns with action/source/scope", ok and ok2 and "CLARIFY" in p2.stdout and "FAITHFUL(translate)" in p2.stdout and "| 1 |" in p2.stdout, p2.stdout)
    p, ok = run([SC, "--work", W, "--reset"])
    p2, ok2 = run([SC, "--work", W, "--show"])
    check("state card: reset clears turns", ok and ok2 and "(empty)" in p2.stdout, p2.stdout)

    passed = sum(1 for c in checks if c)
    print(f"RESULT: {'PASS' if passed == len(checks) else 'FAIL'} ({passed}/{len(checks)} checks)")
    sys.exit(0 if passed == len(checks) else 1)


if __name__ == "__main__":
    main()
