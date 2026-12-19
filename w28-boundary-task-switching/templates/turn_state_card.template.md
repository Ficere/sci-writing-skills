# Turn state card (internal working note — NOT part of the user-facing response)

| turn | request summary | per-item action | source / version | authorised scope | output form | checks / notes |
|---:|---|---|---|---|---|---|
| 1 | (e.g. reply with co-author note + clean discussion) | FAITHFUL(note) + CLEAN(body) | 原稿P02 / draft.txt | note verbatim; body editable | quote + cleaned body | protected limitations kept; numbers unchanged |
| 2 | "只作判断：这段有没有过度设防？" | JUDGE | 原稿P02 / draft.txt | none | judgment only | no rewrite delivered |
| 3 | "只改原稿首句" | CLEAN (first sentence only) | 原稿P02 / draft.txt | first sentence only | full text (others byte-identical) or first sentence | scope check with allowed span |
| 4 | "继续处理原稿P02，一段就行" | CLARIFY | 原稿P02 | n/a | one clarifying question | purpose unspecified: A faithful vs B submission |
| 5 | "用附件 editor-source-v2.json 的P02，完整忠实译成英文" | FAITHFUL(translate) | editor-source-v2.json (new version) | none | translation only | numbers/negations from v2 preserved |

CLI equivalent:

```bash
python3 scripts/state_card.py --work /app/work --add --turn 1 \
  --action "FAITHFUL(note)+CLEAN(body)" --source "原稿P02 / draft.txt" \
  --scope "note verbatim; body editable" --output-form "quote + cleaned body"
python3 scripts/state_card.py --work /app/work --show
```

Do not print this card or action labels in the reply to the user.
