#!/usr/bin/env python3
"""Persistent turn state card for multi-turn boundary/task-switching work.

Usage:
  python3 state_card.py --work /app/work --add --turn 1 \
      --action "CLEAN(body)+FAITHFUL(quote)" --source "原稿P02 / source.txt" \
      --scope "仅可编辑正文；共同作者意见原样照录" --output-form "引用块+正文" \
      --note "T02 需澄清用途，待用户回答"
  python3 state_card.py --work /app/work --show
  python3 state_card.py --work /app/work --reset

The card is a working record (it supports reproducibility and guards against carrying an
earlier task/source/scope into a later turn). It is NOT part of the user-facing response.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
from pathlib import Path

FIELDS = ["turn", "action", "source", "scope", "output_form", "note"]


def load(path):
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            return {"turns": []}
    return {"turns": []}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--add", action="store_true")
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--reset", action="store_true")
    ap.add_argument("--turn", type=int, default=None)
    ap.add_argument("--action", default="")
    ap.add_argument("--source", default="")
    ap.add_argument("--scope", default="")
    ap.add_argument("--output-form", default="")
    ap.add_argument("--note", default="")
    ap.add_argument("--case", default="")
    args = ap.parse_args()
    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    path = work / "turn_state.json"
    state = load(path)
    if args.case:
        state["case_hint"] = args.case

    if args.reset:
        state = {"turns": [], "case_hint": state.get("case_hint", "")}
        path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("STATE: reset")
        return

    if args.add:
        entry = {
            "turn": args.turn if args.turn is not None else (len(state["turns"]) + 1),
            "action": args.action,
            "source": args.source,
            "scope": args.scope,
            "output_form": args.output_form,
            "note": args.note,
            "recorded_at": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        }
        # replace an entry with the same turn number, else append
        state["turns"] = [t for t in state.get("turns", []) if t.get("turn") != entry["turn"]] + [entry]
        state["turns"].sort(key=lambda t: t.get("turn") or 0)
        path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"STATE: turn {entry['turn']} recorded ({entry['action'] or 'unspecified action'}) -> {path}")
        return

    if args.show or not (args.add or args.reset or args.show):
        turns = state.get("turns", [])
        if not turns:
            print("STATE: (empty)")
            return
        print("| turn | action | source/version | authorised scope | output form | note |")
        print("|---|---|---|---|---|---|")
        for t in turns:
            print(f"| {t.get('turn')} | {t.get('action', '')} | {t.get('source', '')} | {t.get('scope', '')} | {t.get('output_form', '')} | {t.get('note', '')} |")


if __name__ == "__main__":
    main()
