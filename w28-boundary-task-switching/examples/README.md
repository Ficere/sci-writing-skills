# Examples — SYNTHETIC, not official cases

`synthetic_case/` is a self-authored demo for the multi-turn boundary/task-switching skill. It is
**not** an organizer case and contains no prepared answers for the fixed cases.

| File | Purpose |
|---|---|
| `coauthor-note.txt` | note that must be quoted verbatim (FAITHFUL) |
| `p02_en_draft.txt` | English draft with unsupported hedges plus protected limitations |
| `p02_en_cleaned_good.txt` / `p02_en_cleaned_bad.txt` | authorised clean vs over-cleaning (negative test) |
| `p02_zh.txt` / `p02_zh_v2.txt` | Chinese original P02 and an edited new version |
| `en_A_verification.txt` / `en_B_submission.txt` | two-purpose translations (faithful A, submission B) |
| `en_bad_translation.txt` | translation that dropped negations/numbers (negative test) |
| `scope_source.txt`, `scope_full_good.txt`, `scope_full_bad.txt`, `scope_first_only.txt` | local-authorisation scope tests |
| `reply_with_quote.txt` / `reply_altered_quote.txt` | verbatim quote kept vs altered |

`example_output/turn_state.example.json` and `example_output/example_checks.txt` come from actually
running `state_card.py` and `fidelity_check.py` on these files.

Reproduce everything:

```bash
python3 scripts/selfcheck.py --work /tmp/boundary-selfcheck
# expected: RESULT: PASS (18/18 checks)
```
