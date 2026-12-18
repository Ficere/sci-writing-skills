---
name: grant-proposal-seven-elements
description: 依据给定论文/材料与写作工单，产出可编辑、逐句可追溯的七要素基金申请章节草稿（立项依据、科学问题、研究目标、研究内容、创新点、技术路线、研究基础与可行性），附证据映射、目标—工作包—里程碑—指标矩阵、规划单位合计、风险与人工确认项；适用于基金申请书/课题申报/项目申请书的章节起草、证据对齐与事实边界审查（research grant proposal drafting, seven-element grant section draft, evidence-grounded proposal writing, 基金申请、立项依据、创新点、技术路线、研究基础）。
---

# 基金申请七要素草稿：写得出，也查得到

把「一份源材料（论文/前期材料）+ 一份写作工单（七要素、字数、规划期、单位上限、风险与确认项要求）」
变成一份**可直接进入申请书的章节稿 + 逐条可核验的要素对照**。核心做法不是让模型自由发挥，
而是先把材料切成**带定位符的证据卡**，再把每段论断锚定到证据卡或计划实体，最后用硬门禁
自动检查：七要素齐不齐、数字有没有来源、有没有把拟开展写成已完成、目标/内容/路线/指标是否
一一对应、风险与人工确认是否到位。

## 何时使用

- 用户要给一份论文/前期材料写**基金申请书章节**（立项依据、科学问题、研究目标、研究内容、创新点、
  技术路线、研究基础与可行性），或要求「把这篇论文写成一份可申报的草稿」。
- 用户要**审/改**一份申请书片段：要素缺失、创新点空泛、目标与路线对不上、数字/引用查不到、
  「已完成」与「拟开展」混写。
- 英译触发词：draft a research grant proposal, seven-element grant section, evidence-grounded
  proposal, align objectives with work packages and indicators.
- **不要用**：只写一篇综述/论文/新闻稿；只需润色一句；要求补写材料之外的事实（本 Skill 会拒绝
  编造，只标缺口）；要求真实基金政策解读（本 Skill 只处理材料与工单，不充当资助机构）。

## 不变量（每一步都不能破）

1. **只用输入材料与工单**：数字、单位、样本量、条件、显著性、术语只来自 `/input` 的材料与
   `case.json`/工单；材料没有就写进缺口与待确认，**不联网补写、不凭常识补数**。
2. **论文作者 ≠ 申请人**：源论文结果归原作者（写「论文作者已报道…」）；材料未提供申请人自有
   前期成果/资源证明时，不写「申请人已完成/已发表…」。新工作一律「拟开展/计划」措辞。
3. **指标是计划不是结果**：目标—工作包—里程碑—指标矩阵里所有指标 `status=planned`，不写
   「已达到/保证实现」。
4. **七要素必须实质**：每节是论证段落，不是标题、清单或模板占位；字数落在工单给定区间。
5. **每段有锚点**：每个正文段落至少一个 `[@EV-xxx]`（材料事实）或 `[@G1]`/`[@WP1]`/`[@M1]`/
   `[@I1]`/`[@R1]`/`[@C1]`/`[@GAP1]`（计划/边界），构成「论断→段落→来源」三级对应。
6. **交付真实产物**：`grant_draft.md` 是可编辑正文，`result.json` 含 `case_id` 与
   `output_contract` 每个字段；`validate.py` 必须 `PASS` 才组装。

## 运行契约（以 `/input/case.json` 为准）

- Skill 挂载：`/skills/weekly-skill`；工作目录 `/app/work`；结果目录 `/app/output`；输入 `/input`。
- 输入：`/input/case.json`（含 `output_contract`，通常还有 `organizer_workorder`/`organizer-workorder.json`，
  以及七要素 `sections`、`draft_size`、`planning_months`、`planning_unit_cap`、`consistency`、
  `required_supporting_files`、`scientific_limits`、`source_basis`）、`/input/task.md`、材料文件
  （论文 PDF/MD、数据、前期材料等）。
- 输出（`/app/output`）：`grant_draft.md`、`grant_draft_appendix.md`、`evidence_map.json`、
  `consistency_matrix.json`、`planning_units.json`、`risks.json`、`confirmations.json`、
  `gaps.json`、`preserved_facts.json`、`change_log.json`、`audit_report.md`、`result.json`。
- 预算：64 次模型请求、900 秒；资源 ≤50 个 UTF-8 文本文件、单文件 ≤500KB、总计 ≤2MB。
- 依赖：Python 3.8+ 标准库即可（PDF 优先 `pdftotext` / PyMuPDF / pypdf / pdfplumber，都没有时用
  内置 `pdf_text.py` 回退；DOCX 用 zip+xml）。不联网。

## 工作流（按顺序执行，不要跳步）

```bash
SKILL=/skills/weekly-skill; W=/app/work; O=/app/output
mkdir -p "$W" "$O"
```

### Step 0 — 环境探测

```bash
python3 "$SKILL/scripts/probe_env.py" --work "$W"
```

记下 `pdf_backends`（决定论文能否直接抽文本）。若只有 `builtin-fallback` 且材料是扫描件/CID
PDF，走文末「异常处理」的 OCR/工具路径，把文本存到 `$W/materials_extra/<名字>.txt`。

### Step 1 — 读 case 与工单，抽材料

```bash
python3 "$SKILL/scripts/read_case.py" --input /input --work "$W"
```

- 生成 `$W/case_brief.json`（case_id、七要素标题、字数区间、规划期、规划单位上限、目标数、
  风险/确认项最少条数、科学边界、output_contract、是否提供申请人前期成果/真实指南）与
  `$W/materials/`（每个材料抽取后的纯文本）+ `materials_index.json`。
- **通读 `/input/task.md` 全文和 `$W/case_brief.json`**。若 `case_brief.json` 有字段没解析出来
  （如工单文本用了别的说法），直接按任务书面值手工改 `case_brief.json`——后续脚本只认它。
- `materials_index.json` 里 `ocr_warning: true` 表示该 PDF 抽不出正文：先试
  `pdftotext -layout`/PyMuPDF，仍不行就用 harness 的 PDF 文本/OCR 工具，把结果写成
  `$W/materials_extra/<原文件名>.txt`。

### Step 2 — 建证据卡（带定位符与逐字引文）

```bash
python3 "$SKILL/scripts/evidence.py" --work "$W"
```

读取 `$W/evidence_digest.md`（每张卡：`EV-id | 源文件#段号 | 类型 | 数字 | 原文片段`）。
- 卡片的 `quote` 必须是材料**逐字子串**；不要改写引文。引用哪张卡就把 `[@EV-012]` 写进段落。
- 自动卡不够（想精确到某句/某表）：在 `$W/materials_extra/` 放一个纯文本片段或把该段加进某份
  `materials_extra/*.txt` 后重跑 `evidence.py`；也可以手工在 `evidence_cards.json` 追加卡片
  （保留 `id`、`source_file`、`locator`、`quote`、`manual:true`）。**所有引文仍会被逐字校验**。
- 材料里没有的关键数据一律不写；在 `plan.json` 的 `gaps` 里立项。

### Step 3 — 写计划：`$W/plan.json`

按 `templates/plan.template.json` 和 `reference/consistency_matrix.md` 写。要点：

- `goals`：工单要求的目标数（通常 3 个：`G1/G2/G3`），每个都要**有边界、可考核**，并列出
  `workpackages`、`milestones`、`indicators`（各至少 1 个，且与实体表互相引用一致）。
- `workpackages`：`WP1…`，每个有 `goal`、`task`、`start_month`/`end_month`（在
  `planning_months` 内）、`units`；**units 合计 ≤ `planning_unit_cap`**。
- `milestones`：`M1…`，`goal`、`month`、`criterion`（可验收判据）。
- `indicators`：`I1…`，`goal`、`metric`、`target`（含可检验数值/比较式）、`window`（评估时点，
  在规划期内）、`status: "planned"`。**不得写已达到/保证**。
- `risks`：≥ `risks_min`（通常 3）条，每条 `risk`、`trigger`（可观察判据）、`alternative`
  （备选/止损路径，不能是「注意安全」）、`severity`（high/medium/low）。
- `confirmations`：≥ `confirmations_min`（通常 2）条，`question`、`why`、`owner`、`status:"open"`；
  必须含一条**申请人自有前期成果/证据**（工单未提供时）和一条**真实资助指南/政策口径**
  （工单不是真实政策时）。
- `gaps`：≥1 条，`item`、`handling`、`impact`（缺什么、当前怎么处理、影响）。
- `boundary_statement`：一句话材料边界声明（会自动放文首；内部锚点同样必须有效）。

### Step 4 — 写正文：`$W/grant_draft.md`

按 `templates/draft_skeleton.md` 的结构与 `reference/seven_elements.md` 的写法指南。硬要求：

- 七个二级标题，标题含工单给定的节名（`## 立项依据`、`## 科学问题`、`## 研究目标`、`## 研究内容`、
  `## 创新点`、`## 技术路线`、`## 研究基础与可行性`）；不要用一级标题代替。
- 段落之间空行；每段至少一个锚点（见上）；锚点语法 `[@EV-012]`、`[@G1]`、`[@WP1]`、
  `[@M1]`、`[@I1]`、`[@R1]`、`[@C1]`、`[@GAP1]`，多个可并列。
- 总汉字数落在工单 `draft_size` 区间（默认 1600–2600；脚本按 85%–120% 容差把关），每节 ≥ 约 100
  汉字实质论证；不要提纲式短句。
- 数字只能来自：材料原文、工单/case 数值（月份、上限、条数）、`plan.json` 的计划值；
  `validate.py` 会逐个比对并报 `E_UNSOURCED_NUMBER`。来源数字尽量与所引 EV 卡一致。
- 禁用不可核验的绝对化修饰：首次/国际领先/国际先进/世界领先/填补空白/首创/重大突破/世界第一等
  （除非确为**中文引号内**的原文引用；`validate.py` 会剥离引号内容后扫描）。
- 外部论文结果写「论文作者已报道/原研究报道」；申请人未提供的自有前期成果写「未提供，列为
  待确认 C1 / 缺口 GAP1」，**不要**写「申请人已完成…」。
- 拟开展工作用「拟/计划/将/预计/目标」措辞；规划数字（units、月份）要与 `plan.json` 一致。

可直接复制 `templates/draft_skeleton.md`，把 `{{...}}` 换成你的内容后保存为 `$W/grant_draft.md`。

### Step 5 — 自动校验（循环到 PASS）

```bash
python3 "$SKILL/scripts/validate.py" --work "$W"
```

产出 `validation.json`、`evidence_map.json`（论断→段落→EV 卡 + 引文 + 定位）、
`audit_report.md`（七要素覆盖表 + 矩阵 + 单位 + 风险/确认/缺口 + 检查项）。**按 violations 逐条
修改后重跑，直到 `VALIDATION PASS`。** 常见码与修法：

| 码 | 含义 | 怎么修 |
|---|---|---|
| `E_MISSING_SECTION` / `E_SECTION_TOO_SHORT` | 缺节 / 该节太薄 | 补齐 `## 标题`，加实质论证（不是标题/清单） |
| `E_UNANCHORED_PARAGRAPH` | 段落没锚点 | 段末补 `[@EV-xxx]` 或 `[@G1]` 等；或与相邻段合并 |
| `E_UNKNOWN_ANCHOR` | 锚点未定义 | 用 `evidence_digest.md` 的真实 EV id 或 `plan.json` 的实体 id |
| `E_UNSOURCED_NUMBER` | 数字无来源 | 改为材料/工单/计划中的数字；没有来源就删掉并写进 gaps |
| `E_OVERCLAIM` | 绝对化修饰 | 改为可核验差异表述，或放进中文引号作为原文引用 |
| `E_APPLICANT_OWNERSHIP` | 把论文结果写成申请人已完成 | 改「论文作者已…」，新工作标「拟」 |
| `E_QUOTE_NOT_IN_SOURCE` | 证据卡引文不是原文 | 从材料逐字复制，可用 `evidence.py` 重新生成卡 |
| `E_GOALS_COUNT` / `E_GOAL_NO_WP`… | 目标数/对应关系不符 | 按工单补足 3 个目标并绑齐 WP/M/I |
| `E_UNITS_OVER_CAP` / `E_WP_MONTHS` | 单位超上限 / 月份越界 | 调整 `units` 与 `start_month`/`end_month` |
| `E_RISKS_COUNT` / `E_RISK_NO_ALTERNATIVE` | 风险不足 / 无备选 | 补足 ≥3 条，每条写 trigger + alternative |
| `E_CONFIRMATIONS_COUNT` / `E_CONF_APPLICANT` / `E_CONF_FUNDER` | 确认项不足 / 缺申请人与指南确认 | 补 question/why/owner/status，含申请人证据与真实资助要求 |
| `E_GAPS_MISSING` | 没有材料缺口 | 把未提供的前期成果/指南/资源证明等写入 gaps 并在正文 `[@GAP1]` |
| `E_I_STATUS` / `E_I_PROMISE` | 指标写成已实现/保证 | 改 `status:"planned"` 与未来评估措辞 |

`warning` 不阻断但会被审计报告记录（如数字与所引 EV 卡不一致、拟开展措辞偏少、计划实体未被
正文引用），尽量清掉以拿质量分。

### Step 6 — 组装交付

```bash
python3 "$SKILL/scripts/assemble.py" --work "$W" --output "$O"
```

- 只有 `validation.status == "PASS"` 且草稿在验证后未改动才会组装（否则报错，回到 Step 5）。
- 输出 12 个文件（见运行契约）；`result.json` 含 `case_id`、`output_contract` 每个字段（未知字段
  按名称映射到最相近产物，可用 `$W/attachments.json` 覆盖）、`deliverables`、`sources`、
  `uncertainty`（缺口 + open 确认项）、`validation`、`self_check`。
- 需要补充修改记录：在 `$W/change_log_extra.json` 写 `{"edits":[…],"unresolved":[…],
  "assumptions":[…]}` 后重跑 assemble。
- 组装门禁 `ASSEMBLE PASS` 表示 12 个文件齐全非空、合同字段齐全。

### Step 7 — 最终自检（30 秒）

1. `validation.json` 是 `PASS` 且 `draft_sha256` 与组装记录一致；
2. `grant_draft.md` 七节标题完整、汉字数在区间内、文首有「材料边界与状态说明」；
3. `result.json` 有 `case_id` 与 `output_contract` 全部键，`status` 不夸大；
4. `gaps.json`、`confirmations.json` 与正文 `[@GAP…]`/`[@C…]` 对得上；
5. 任何一项材料没写的内容都不在正文里以事实口吻出现。

## 输出契约（`/app/output`）

| 文件 | 内容 |
|---|---|
| `grant_draft.md` | 七要素可编辑正文（+文首边界说明） |
| `grant_draft_appendix.md` | 要素对照附录：矩阵/规划单位/风险/确认/缺口/来源清单/材料清单 |
| `evidence_map.json` | 段落→锚点→EV 卡（逐字引文+定位）；claims 句级列表；数字检查 |
| `consistency_matrix.json` | 目标—工作包—里程碑—指标 对应（含月份、单位、planned 指标） |
| `planning_units.json` | 分项单位和、上限、是否在上限内 |
| `risks.json` / `confirmations.json` / `gaps.json` | 风险 / 人工确认 / 材料缺口 |
| `preserved_facts.json` | 保留的数字、术语与来源元数据（逐条定位） |
| `change_log.json` | 生成动作、修改记录、人工确认项、未解决问题 |
| `audit_report.md` | 覆盖度、检查项、violations/warnings 与统计 |
| `result.json` | `case_id` + `output_contract` 全部字段 + 交付清单 + 不确定性 |

`result.json` 的合同字段值：默认按字段名映射到产物相对路径（如 `deliverable → grant_draft.md`）；
未知字段映射到 `grant_draft_appendix.md`，可在 `$W/attachments.json` 里写
`{"字段名": "值或路径"}` 覆盖。绝对路径放在额外字段，不放进合同字段。

## 异常处理

| 情况 | 处置 |
|---|---|
| 找不到 `case.json` | `read_case.py` 报错并列出候选路径；用 `--case` 指定实际路径 |
| 工单字段缺失/叫法不同 | `case_brief.json` 是唯一事实源，按 task.md 手工补齐（sections、draft_char_range、month/cap、goals、minimums） |
| PDF 抽不出文字（`ocr_warning`） | `pdftotext` → PyMuPDF → pypdf → pdfplumber → 内置回退；仍不行用 harness PDF/OCR 工具，把结果写入 `materials_extra/<名>.txt` 后重跑 `evidence.py` |
| 材料很大/很多 | `evidence.py --max-cards 600 --per-source 200` 限量；先读 `evidence_digest.md` 摘要再定点 |
| 材料未报告某事实 | 不补写：写入 `gaps` 与 `confirmations`，正文用 `[@GAP1]`/`[@C1]` 标明边界 |
| 工单与材料冲突（数字/条件/标题） | 以材料原文为准并在 `change_log_extra.json` 的 `unresolved` 记录冲突；正文不擅自改数 |
| 学科跨度大/术语不熟 | 只使用材料术语；不推断未报道的机理；把不确定写进 `gaps` |
| 时间/请求预算紧 | 先保证：七节 + 每段锚点 + gaps/confirmations/risks 完整 → validate PASS → assemble；再迭代厚度 |
| 材料是英文论文、任务要中文 | 中文写正文；术语/数字保留原文（在 `preserved_facts.json` 记原文与译文对应） |

## 可复用与维护

- 所有规则集中在 `reference/`；模板在 `templates/`；合成自检在 `examples/synthetic_case/`
  （自造论文，不是正式案例），`examples/example_output/` 为自检产物（**示例**，不是预置答案）。
- 换题/换学科：只需替换输入材料与工单；脚本不含任何案例硬编码。改规则后跑
  `python3 scripts/selfcheck.py --work <work>` 应保持 `RESULT: PASS`。
- 公开仓库目录：见 `GITHUB_URL.txt`。版本：v1.0（与本包脚本/文档一致）。
- 自检命令：`python3 scripts/selfcheck.py --work /app/work`（合成样例 48 项断言，含 13 个负例）。

## 已知限制

- 隐藏案例的字段名/材料形态可能与本包假设不同；`read_case.py` 已做容错，但需人工核对
  `case_brief.json` 并在必要时手工覆盖。
- 数字校验是「是否在材料/工单/计划中出现过」+「是否在所引 EV 卡中」的双层检查，不等同于
  语义层面的科学正确性判断；科学准确性仍需作者/评审确认。
- 正文语言以中文为主（工单为中文）；英文卡片可用于英文材料，但 `draft_size` 的汉字计数只对
  中文正文有意义。
- 模板中的字数/数量是工单默认值；不同工单以 `case_brief.json` 为准。
