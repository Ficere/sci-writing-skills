---
name: evidence-grounded-academic-writing
description: 文献证据驱动学术写作：从提供的论文/材料中逐字抽取证据（块定位 + 原文摘录），把写作任务拆成可判定的论断单元，为每条论断匹配来源、标注证据强度（确定性分级）与不确定性措辞，先产出 claims.json（论断清单）与编号参考文献，再写出带 [n] 引用的 draft.md，并交付论断—证据表、证据映射、数字事实映射、修改记录与含 case_id 和全部 output_contract 字段的 result.json。适用于「基于这些文献写一段讨论/引言/结果/摘要」「改写并给每句找依据」「核对引用是否支持原句」「评估证据强度、避免过度推断」「write/revise an evidence-grounded section with citations and an evidence table」等请求；输出 draft.md、claims.json、evidence_table.*、references.*、evidence_map.json、preserved_facts.json、change_log.json、run_report.md、result.json。
---

# 文献证据驱动写作：完成产物，也保留来源

写作的核心不是“多写”，而是**每一句有依据的话都能被指认依据在哪里、依据有多强**：
论断可切分（claims），来源可逐字回查（quote + block + locator），强度按统一规则分级并与措辞
相称，冲突与不确定不隐藏，参考文献由被引来源生成并可核验。

## 何时使用

- 「根据这几篇文献写 discussion/introduction/results/abstract」「写 250 字并给每句出处」
- 「把这段改写得有依据」「核对这句话引用是否真的支持」「标注证据强度、降低过度推断」
- 输入：`/input/case.json`（`case_id`、`task_instruction`、`output_contract`、source 信息）、
  `/input/task.md`（体裁、受众、字数、必须引用/覆盖内容）、源材料（PDF/DOCX/HTML/TXT/MD 等）、
  可选的数据/笔记文件。
- 不适合：格式化排版（相邻课题）、纯语言润色、不基于提供材料的开放写作、预置正式案例答案。

## 不可违反的规则

1. **只认源材料**：论断只能由提供来源支持；不引用不存在的文献、不造数字/样本/结论；
   数字（小数、百分比、带单位量、≥2 位整数）必须出现在所引来源中。
2. **逐字引文**：每条 `evidence[].quote` 必须逐字来自源材料的某一块（`block` = `blocks.json` 的
   `[bNNNN]`）；不改写、不拼接无关句子。`check_claims.py` 找不到会给相近 block 建议。
3. **强度确定性分级**：每条论断写全 `strength_rationale`（design_grade/replication/consistency/
   sample/limitations），`strength` 必须等于 `grade_evidence.py` 算出的等级。
4. **措辞与强度/设计相称**：weak/insufficient 不写 proves/demonstrates/causal；观察性设计不写因果；
   weak/insufficient 带 `caveat`；有冲突证据要承认并写 `conflicts[]`。
5. **状态与证据一致**：`supported` 需 `supports` 且无 `contradicts`；`unsupported` 必须有
   `evidence_gap`、`in_draft=false`、不进正文；缺证据的论断不能写进 draft。
6. **论断—草稿逐字映射**：每个进入正文的论断，其 `draft_sentence` 必须**原样**出现在 `draft.md`
   （含 `[n]` 标记）；数字句必须被映射；实质句映射率 ≥50%（目标 ≥80%）；纯过渡句列入
   `substantive_exemptions`。
7. **引用编号一致**：`[n]` 编号来自 `check_claims.py` 生成的 `reference_map.json`；论断句的标记
   集合 = 该论断证据来源集合（不漏引、不多引）；每条参考文献至少在正文被引用一次。
8. **不预置答案、不改校验器**：claims→references→draft→validate 顺序执行；失败就改
   `claims.json`/`draft.md` 后重跑；不伪造报告或分数。
9. **如实状态**：来源解析失败/低质量、文献元数据不完整（`needs_manual_check`）、冲突、unsupported
   论断都写进 `uncertainties.json` 与 `result.json`；`status` 只用 `ok|partial|failed`。

## 运行契约

| 项 | 约定 |
|---|---|
| Skill 目录 | `/skills/weekly-skill`（含 `SKILL.md`、`scripts/`、`reference/`、`templates/`、`examples/`） |
| 输入 | `/input/case.json`、`/input/task.md`、源材料（PDF/DOCX/HTML/TXT/MD/JSON…） |
| 工作目录 | `/app/work`；输出 `/app/output` |
| 预算 | 64 次模型请求、900 秒、每次 16384 token；先保存早期可交付版本再迭代 |
| 资源限制 | 文本资源 ≤50 文件、单文件 ≤500KB、总计 ≤2MB、无符号链接；脚本仅需 Python 3 标准库（PDF 优先 `pdftotext`/PyMuPDF 等，`probe_env.py` 探测） |
| 必交输出 | `draft.md`（或 `writing_task.deliverable_name`）+ `claims.json` + `evidence_table.json/.csv/.md` + `references.json/.md` + `evidence_map.json` + `preserved_facts.json` + `change_log.json` + `run_report.md` + `claims_validation.json` + `draft_validation.json` + `language_report.json` + `uncertainties.json` + `result.json` |
| result.json | **必含 `case_id` + `output_contract` 每个字段**，另含 `status`、`summary`、`artifacts`、`sources`、`coverage`、`mapped_ratio`、`strengths`、`partial_reasons`、`run` |
| 状态 | `ok`（claims 与 draft 双门禁通过，无未定位数字/引用元数据完整/无解析问题）｜`partial`（见 `partial_reasons`：引用元数据不全、来源解析异常、数字未定位）｜`failed`（校验未过，组装拒绝） |

## 工作流（按顺序执行，命令可直接复制）

```bash
SKILL=/skills/weekly-skill; W=/app/work; O=/app/output; I=/input
mkdir -p "$W" "$O"
```

### Step 0 — 环境与输入侦察

```bash
python3 "$SKILL/scripts/probe_env.py" --work "$W"
python3 "$SKILL/scripts/discover_input.py" --input "$I" --work "$W"
```

- 完整读 `$I/task.md` 与 `$I/case.json`：体裁、受众、字数上限、必须覆盖/引用、是否改写既有文本、
  `output_contract` 字段。`input_manifest.json.output_contract` 给字段→产物 kind。
- 若系统 `python3` 缺少 PDF 库且无 `pdftotext`，用 harness 的 PDF 读取工具读源；`probe_env.py`
  会给出 `pdf_route`。

### Step 1 — 抽取来源并通读

```bash
python3 "$SKILL/scripts/extract_sources.py" --input "$I" --work "$W"
```

输出：

- `sources.json`：每个来源的 `source_id`（`S01`…）、`title/authors/year/doi/venue`、
  `study_design_hints`、`sample_size_hints`、`references[]`（原文参考文献列表）、解析状态；
- `blocks.json`：`[bNNNN]` 块（`source_id/page/section/text`），引文定位的唯一依据；
- `materials.txt`：按块编号的可读全文——**读全文而非只读摘要**（摘要与正文可能不一致）；
- `inventory.json`：章节、图/表提及、数字块、文献条目。

记下每条要用的事实出自哪个 block（引文与 locator 都靠它）。解析失败/低质量时按“异常与降级”。

### Step 2 — 论断 + 证据表 + 强度分级 → `$W/claims.json`

按 `$SKILL/templates/claims.template.json` 与 `$SKILL/reference/claim_schema.md` 写：

- `writing_task`：`genre/audience/word_limit/language/deliverable_name/required_sections/required_terms`；
- `claims[]`：每条 `id/text/draft_sentence/section/type/strength/status/in_draft`；
  `strength_rationale{design_grade, replication, consistency, sample, design_note, limitations[]}`
  （分级口径见 `$SKILL/reference/evidence_grading.md`：high=RCT/meta、moderate=前瞻队列/对照实验、
  low=病例系列/小样本/预印本、unclear=未说明）；
- `evidence[]`：`{source_id, block, quote(逐字), support_scope(supports/partially_supports/contradicts/context), note}`；
- `caveat`（weak/insufficient 必写）、`evidence_gap` + `in_draft:false`（unsupported）；
- `conflicts[]`（来源冲突：topic + 双方 quote + resolution）、`substantive_exemptions[]`（纯过渡句）、
  `edits[]`（若改写既有文本）、`change_log[]`、`limitations[]`、`uncertainties[]`。

**写前先想清楚**：这个领域/体裁的核心论断是什么？每条论断的证据设计/样本/重复/一致性如何？
哪些是相关不是因果？哪些来源互相冲突？哪些问题文献没回答（写进 uncertainties，不写进正文结论）？

### Step 3 — 校验论断并生成编号参考文献

```bash
python3 "$SKILL/scripts/check_claims.py" --work "$W"
```

必须 `RESULT: PASS`。输出 `references.json`（被引来源按 `S01→1` 升序编号）与 `reference_map.json`。
常见 `ERROR` 与修法：

- `evidence_quote_not_found` → 按建议的相近 block 逐字复制；`block` 要设引文起始块。
- `strength_mismatch` → 按提示的建议等级改 `strength`，或在 rationale 里补/改事实字段。
- `R1_OVERCLAIM` / `R3_CAUSAL` → 改措辞（见 `$SKILL/reference/precision_rules.md`）或提高证据等级。
- `status_scope` → 状态与 `support_scope` 对齐（有 contradicts 就改 partially_supported/contradicted）。
- `number_ungrounded` → 数字不在所引来源：换有该数字的来源或删掉数字。
- `evidence_source_unknown` / `reference_incomplete`（warning）→ 检查 source_id；元数据缺失写进
  `uncertainties` 并在回复中说明。
- `unsupported_in_draft` → unsupported 论断 `in_draft` 必须 false。
- 想单独看分级：`python3 "$SKILL/scripts/grade_evidence.py" --work "$W"`。

### Step 4 — 写 `$W/draft.md`（严格按论断映射）

- 正文用 `draft_sentence` **逐字**拼装（含 `[n]` 标记，编号看 `$SKILL` 同目录 `$W/reference_map.json`）；
  可以加标题（`## Discussion` 等）、列表、过渡句（过渡句列进 `substantive_exemptions`，逐字一致）。
- 每个有证据的论断句带 `[n]`：标记集合 = 该论断证据来源；每个数字句都必须映射；实质句映射率尽量 ≥80%。
- 字数落在 `word_limit` 的 80%–115%；`required_sections/required_terms` 覆盖。
- 不改写/删改已校验的 `draft_sentence`—若必须改，先改 `claims.json` 再重跑 Step 3。
- 不要在 draft 里放参考文献表（`references.md` 由组装生成）；不要写 TODO/[citation] 占位符。

### Step 5 — 草稿校验（门禁）

```bash
python3 "$SKILL/scripts/validate_draft.py" --work "$W"
```

必须 `RESULT: PASS`。常见 `ERROR` 与修法：

- `claim_sentence_missing` → draft 与 `draft_sentence` 不一致（空格/标点/[n] 位置）；按提示的最近句改。
- `missing_citation` → 有证据的论断句缺 `[n]`，按 `reference_map.json` 补上。
- `citation_mismatch` → 句中标记来源与证据表来源不一致（漏引/多引）。
- `unused_reference` → 某条参考文献正文没引用；补引或从证据表移除。
- `unmapped_numeric_sentence` → 带数字的句子没进 claims；补 claim + 逐字证据，或删掉数字。
- `word_count` → 调长度（保留最关键的论断）。
- `R1_OVERCLAIM` / `R3_CAUSAL` → 同 Step 3 修法。
- `unsupported_in_draft` → 正文出现 unsupported 论断，删掉或补证据重新分级。
- 单独看措辞审计：`python3 "$SKILL/scripts/language_audit.py" --work "$W"`。

### Step 6 — 组装交付

```bash
python3 "$SKILL/scripts/assemble_outputs.py" --input "$I" --work "$W" --output "$O"
```

必须 `RESULT: PASS status=ok|partial`（`partial` 时在回复中列出 `partial_reasons`）。检查：

```bash
ls -l "$O"
python3 -c "import json;d=json.load(open('$O/result.json'));print(d['status'], d['case_id'], d['coverage'], d['mapped_ratio'])"
```

- `result.json` 含 `case_id`、全部 `output_contract` 字段、`status`、`artifacts`、`sources`、`coverage`、
  `mapped_ratio`、`strengths`、`partial_reasons`；
- `draft.md`、`claims.json`、`evidence_table.json/.csv/.md`、`references.json/.md`、
  `evidence_map.json`、`preserved_facts.json`、`change_log.json`、`run_report.md`、
  `claims_validation.json`、`draft_validation.json`、`language_report.json`、`uncertainties.json` 齐全；
- `preserved_facts.json` 中每个数字都定位到 claim→source→block→quote（`grounded=true`）；
- `references.json` 每条有 `metadata_status` 与 `needs_manual_check`；缺失字段写进 `uncertainties`。

回复中说明：体裁判定、论断数/强度分布、证据条数、引用编号、映射率与字数、冲突与不确定、
`partial_reasons`、产物路径。**不提交、不填分数**。

## 异常与降级

| 情况 | 处置 |
|---|---|
| 文献不可得/PDF 解析失败 | `probe_env.py` 选路线（pdftotext/PyMuPDF/pdfplumber/pypdf/mutool/内置回退）；仍不行用 harness 的 PDF 工具读，或只基于可得文本写，并在 `uncertainties` 写明缺失；不编引文 |
| 仅有摘要 | 只用摘要能支持的论断；在 `strength_rationale.limitations` 与 `uncertainties` 写明“仅读摘要，未核对全文” |
| 原文与摘要矛盾 | 以全文为准；在 `conflicts[]` 或 `uncertainties` 记录差异，draft 用全文表述 |
| 证据相互冲突 | 记录 `conflicts[]`（双方 quote + resolution）；论断 status 用 `partially_supported/contradicted`；正文承认冲突 |
| 材料不足/问题未被研究 | 论断 `status=unsupported`、`evidence_gap`、`in_draft=false`；draft 只写“证据不足/未研究”，不下结论 |
| 文献元数据不全 | `check_claims` 报 `reference_incomplete` warning；`references.json` 标 `needs_manual_check`；`status=partial` 并在回复说明 |
| 任务要求改写既有文本 | 用 `claims.edits[]` 记录 from/to/reason；draft 体现修改；`change_log.json` 留痕 |
| 字数/必须内容冲突 | 先保论断与证据；字数在 80%–115% 内取舍，删冗余过渡而非删证据；`required_sections/terms` 必须覆盖 |
| 无源材料 | `extract_sources` 无块；无法通过 claims 校验 → `assemble` 写 `result.json.status=failed`；不要编造证据 |
| 输出契约字段未知 | `assemble_outputs` 生成 `contract_<field>.md` 并在 `result.json` 填该字段 |

## 文件分工

| 路径 | 作用 |
|---|---|
| `scripts/probe_env.py` | 探测 Python、PDF 路线、工具 |
| `scripts/discover_input.py` | `case_id`、`output_contract` 字段→kind、文件角色、task 线索 |
| `scripts/extract_sources.py` | 全部来源 → `blocks.json`/`sources.json`/`materials.txt`/`inventory.json`；元数据与文献表解析 |
| `scripts/grade_evidence.py` | 确定性证据强度分级（rationale 字段 → score → strong/moderate/weak/insufficient） |
| `scripts/language_audit.py` | 措辞审计（过度断言/欠断言/因果/范围/冲突忽略）与替换建议 |
| `scripts/check_claims.py` | 论断校验 + 生成 `references.json`/`reference_map.json`/`evidence_grades.json`/`language_report.json` |
| `scripts/validate_draft.py` | 草稿校验（逐字映射、[n] 引用一致、数字溯源、措辞、映射率、字数、必含项） |
| `scripts/assemble_outputs.py` | 生成证据表/参考文献/证据映射/数字事实映射/变更记录/运行报告/`result.json` |
| `scripts/skilllib.py` | 文本规范化、PDF/DOCX/PPTX 抽取、块锚定、逐字引文查找、JSON IO |
| `scripts/selfcheck.py` | 合成写作案例端到端 + 14 类负例自检 |
| `reference/claim_schema.md` | `claims.json` 字段与规则、引用编号、状态一致性 |
| `reference/evidence_grading.md` | 强度分级规则、字段口径、例子 |
| `reference/precision_rules.md` | 措辞—强度—设计对应、不确定性表达、数字与引用规则 |
| `reference/quality_checklist.md` | rubric 对照清单 |
| `templates/claims.template.json` / `templates/draft.template.md` | 计划/草稿骨架 |
| `examples/` | 合成输入与示例输出（标注示例，非正式案例答案） |

## 本地自检

```bash
python3 "$SKILL/scripts/selfcheck.py" --work /tmp/write-selfcheck
```

合成案例：2 篇伪文献（RCT + 前瞻队列/嵌套病例系列），5 条论断（strong/moderate/weak×2/insufficient），
4 条进正文 + 1 条 unsupported 不进正文，含冲突、允许的过渡句豁免；跑通 抽取→claims→编号文献→
draft→校验→组装，并测负例（非逐字引文、强度不符、过度断言、状态/范围不符、未知来源、数字无源、
unsupported 进正文、草稿句缺失、缺引用、引用错源、未映射数字句、超字数、未用文献、组装拒绝）。
预期 `RESULT: PASS (55 checks)`。

## 限制

- 论断切分、类型/证据分级事实与 caveat 由 Agent 阅读真实材料完成；脚本负责逐字校验、编号、
  分级算术、措辞审计、映射检查与组装——不替你判断领域内容。
- 强度分级是**基于结构化事实字段的启发式**（见 `evidence_grading.md`），不是临床证据分级金标准；
  rationale 字段写错会传导到等级与措辞检查。
- 引用编号只支持数字形式 `[n]`（`[1,2]`、`[1–3]`）；作者—年份等其它样式不支持（可写在文本中但不参与校验）。
- 参考文献元数据来自源文本首页/DOI 抽取，可能不全（`needs_manual_check`），缺失时如实 `partial`。
- PDF 抽取质量取决于源文件；扫描件需 OCR/harness 工具；本地只测了文本源与内置回退。
- 3 个固定案例、基础 Agent 对照与评分由平台产生；本包只在合成案例上本地自检。
