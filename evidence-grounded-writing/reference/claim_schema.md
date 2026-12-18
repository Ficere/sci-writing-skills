# claims.json — 论断清单与证据表（单一事实源）

`work/claims.json` 由 Agent 阅读真实源材料后填写；`check_claims.py` 校验它并生成编号参考文献
（`references.json` / `reference_map.json`）；`validate_draft.py` 用它校验 `draft.md`；
`assemble_outputs.py` 用它生成证据表、证据映射、事实映射与报告。模板见
`templates/claims.template.json`。

## 顶层

| 字段 | 必填 | 说明 |
|---|---|---|
| `schema` | 是 | `claims/v1` |
| `case_id` | 是 | 等于 `/input/case.json` 的 `case_id` |
| `writing_task` | 是 | `genre`（introduction/results/discussion/abstract/review…）、`audience`、`word_limit`（从 task.md/case.json 读；未给则留空并说明）、`language`、`deliverable_name`（默认 `draft.md`）、`required_sections[]`、`required_terms[]` |
| `claims[]` | 是 | ≥1 条（见下） |
| `conflicts[]` | 建议 | 来源冲突：`{topic, claim_ids, description, resolution, sources:[{source_id, block, quote}]}`；有 contradict 证据时必须记录 |
| `substantive_exemptions[]` | 可选 | 不含事实断言、允许不映射的过渡/总结句（**与 draft 逐字一致**） |
| `edits[]` | 可选 | 若任务要求修改既有文本：`{from, to, reason, claim_id}` |
| `change_log[]` | 建议 | 起草/改写/取舍决定与原因（进 `change_log.json`） |
| `limitations[]` / `uncertainties[]` | 建议 | 证据基础的真实局限与未决事项（进 `uncertainties.json` / `result.json`） |

## claims[] 每条

| 字段 | 必填 | 规则 |
|---|---|---|
| `id` | 是 | `C01`… 唯一、按顺序 |
| `text` | 是 | 论断一句话（证据表里用的表述） |
| `draft_sentence` | 是 | **会原样出现在 `draft.md` 的句子**（含 `[n]` 引用标记）；`validate_draft.py` 逐字校验 |
| `section` | 否 | 所在章节（Discussion/Results…） |
| `type` | 是 | `empirical|mechanistic|comparative|review|background|methodological|clinical` |
| `strength` | 是 | `strong|moderate|weak|insufficient`，**必须等于** `grade_evidence.py` 从 `strength_rationale` 算出的等级 |
| `status` | 是 | `supported|partially_supported|contradicted|unsupported`；须与 `evidence[].support_scope` 一致 |
| `in_draft` | 否 | 默认 true；`false` 的论断不进 draft（`unsupported` 必须 false） |
| `evidence_gap` | 条件 | `status=unsupported` 时必填（缺什么证据） |
| `strength_rationale` | 是 | `{design_grade, replication, consistency, sample, design_note, limitations[]}`；完整规则见 `evidence_grading.md` |
| `evidence[]` | 是* | 非 unsupported 至少 1 条：`{source_id, block, quote, support_scope, note, locator?}` |
| `caveat` | 建议 | 限定语/适用边界；weak/insufficient 应有（否则告警） |

`evidence[]` 规则：`source_id` 必须在 `sources.json`；`block` 必须是该源里的 `[bNNNN]`；
`quote` 必须**逐字**来自源材料（规范化空白/引号后子串匹配，`check_claims.py` 找不到会给相近 block）；
`support_scope` ∈ `supports|partially_supports|contradicts|context`；`note` 写清为什么支持（≥10 字）。
`locator` 留空时自动填 `S01 p.3 §Results [b0012]`。

## 状态 / 强度一致性（硬门禁）

- `supported`：≥1 条 `supports` 且没有 `contradicts`。
- `partially_supported`：≥1 条 `supports` 或 `partially_supports`（可同时有 `contradicts`）。
- `contradicted`：≥1 条 `contradicts`。
- `unsupported`：`evidence_gap` 必填、`in_draft=false`、不得出现在 draft。
- 强度必须等于 `grade_evidence.py` 的确定性等级（不匹配会报 `strength_mismatch` 并给建议值）。
- 措辞必须与强度/设计相称（`language_audit.py`：weak+强词=ERROR，strong+纯限定词=warning，
  非实验设计+因果词=ERROR/warning）。

## 数字溯源

`text` / `draft_sentence` 中的数字（小数、百分比、带单位量、≥2 位整数）必须出现在所引来源文本中，
否则 `number_ungrounded`。

## 引用编号（`references.json` / `reference_map.json`）

`check_claims.py` 为**被引用的来源**按 `source_id` 升序编号 1..N（`S01→1`、`S02→2`…），并生成：

- `references.json`：`ref_number/ref_id/source_id/file/sha256/title/authors/year/venue/doi/
  metadata_status/missing_fields/needs_manual_check/design_hints/citation`；
- `reference_map.json`：`{source_id_to_number: {...}}`。

**draft.md 里用 `[n]` 标记**（如 `[1]`、`[1,2]`、`[1–3]`），编号必须来自 `reference_map.json`。
每个论断句的标记集合必须**恰好等于**它的 `evidence[].source_id` 集合（不多引、不漏引）。
所有参考文献至少在正文被引用一次。

## 写 draft 前的检查顺序

```bash
python3 scripts/check_claims.py --work "$W"     # 生成 references.json / reference_map.json
# 再写 draft.md（draft_sentence 逐字 + [n] 标记）
python3 scripts/validate_draft.py --work "$W"
```
