# 输入契约与字段映射

运行时 `/input` 通常包含：

| 文件 | 说明 | 由谁读 |
|---|---|---|
| `case.json` | 案例主文件：`case_id`、`task_instruction`、`output_contract`、`source`、`organizer_workorder`（或 `organizer-workorder.json`） | `read_case.py` |
| `task.md` | 题面（写作要求、评分维度、提交约定）；也是数字允许集的一部分 | 人工通读 |
| `organizer-workorder.json` | 组织方补充写作要求（七要素、字数、规划期、单位上限、风险/确认/科学边界） | `read_case.py` |
| 论文 PDF/MD、前期材料、数据等 | 事实底稿；归外部作者的结果 | `read_case.py` → `evidence.py` |

## `case_brief.json`（由 `read_case.py` 归一，是后续脚本的唯一事实源）

| 字段 | 含义 | 若缺失/不符 |
|---|---|---|
| `case_id` | 原样保留，贯穿所有产物 | 用 `case.json#case_id` |
| `sections` | 七要素 `[{id,title,minimum}]`；标题用于匹配 `## 标题` | 默认 7 节（立项依据/科学问题/研究目标/研究内容/创新点/技术路线/研究基础与可行性） |
| `draft_char_range` | 正文汉字数区间（从 `draft_size` 解析） | 默认 `[1600, 2600]` |
| `planning_months` / `planning_unit_cap` | 规划期与规划单位上限 | 默认 12 / 100；可从 `consistency` 文本解析 |
| `goals_count` | 目标数 | 默认 3（解析 `G1/G2/G3` 或“提出 3 个”） |
| `risks_min` / `confirmations_min` | 风险/人工确认最少条数 | 默认 3 / 2（从 `required_supporting_files` 解析“至少 N 项”） |
| `applicant_owned_preliminary_results_supplied` | 是否提供申请人自有前期成果 | `source_basis` 或 case 顶层；缺省按未提供处理（更保守） |
| `actual_funder_notice_supplied` | 是否提供真实资助指南 | 同上 |
| `external_authors` | 源论文作者（用于归属提示） | `source_basis.external_authors` |
| `scientific_limits` | 科学边界清单 | 原样保留，写正文时逐条遵守 |
| `output_contract` | 结果字段映射；`result.json` 必须含每个键 | 若为空，`result.json` 仍含 5 个常规键（case_id/deliverable/preserved_facts/evidence_map/change_log） |
| `raw_workorder` | 原始工单，便于人工复核 | — |

**注意**：`read_case.py` 的解析是启发式的；如果隐藏 case 的字段名称或文本写法不同，先核对
`case_brief.json` 与 task.md，再**手工修正** `case_brief.json`（脚本只认它）。尤其确认：
`draft_char_range`、`goals_count`、`planning_months`、`planning_unit_cap`、`risks_min`、
`confirmations_min`、`applicant_owned_preliminary_results_supplied`、`actual_funder_notice_supplied`。

## 材料抽取

- PDF：`pdftotext -layout` → PyMuPDF → pypdf → pdfplumber → `pdf_text.py` 内置回退（FlateDecode 流、
  `Tj/TJ`、literal/hex 字符串；不是完整 PDF 阅读器，中文 CID 字体可能抽不出）。
- DOCX：解压 `word/document.xml` 按段抽取。
- JSON：扁平化为 `key.path: value` 行（便于引用里出现原始数字/条件）。
- HTML：去标签；MD/TEX/TXT/CSV/TSV 直接读。
- 结果：`work/materials/<序号>_<原路径>.txt` + `materials_index.json`（含 sha256、chars、backend、
  `ocr_warning`）。
- 抽取质量差时：用 harness 的 PDF/OCR 工具重新提取，放到 `work/materials_extra/<原文件名>.txt`，
  然后重跑 `evidence.py`；这些来源的卡 `manual_source: true`，引文仍逐字校验。

## 输出契约

`output_contract` 由 `assemble.py` 自动映射：

| 合同字段（常见名） | 值 |
|---|---|
| `case_id` | 原样 |
| `deliverable` / `draft` / `manuscript` / `output` | `grant_draft.md` |
| `preserved_facts` / `facts` | `preserved_facts.json` |
| `evidence_map` / `evidence` / `sources` | `evidence_map.json` |
| `change_log` / `changes` | `change_log.json` |
| 其它（consistency / risks / confirmations / gaps / planning_units / audit…） | 按名称推断；**未知字段** → `grant_draft_appendix.md`，可在 `work/attachments.json` 覆盖 |

`result.json` 同时包含：`status`、`summary`、`deliverables`、`files`、`output_contract`、
`contract_field_map`、`sources`、`uncertainty`、`validation`、`self_check`。
