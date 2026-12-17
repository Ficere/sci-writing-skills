---
name: bilingual-terminology-library
description: 建设、审计和维护专业领域的中英术语库。适用于给定领域/子方向、来源卡与离线材料，产出可回查的 terms/pending/sources/evidence/changes/run-log；也支持对旧表做重复合并、中英对应纠错、孔宽/单位阈值核对与版本化维护（科研写作·专业领域术语库建设，build/audit/maintain）。
---

# 专业领域中英术语库建设（Skill：bilingual-terminology-library）

把「一批真实文献/标准的有限摘录」变成**中英对应准确、带原文证据、可回查、可维护**的术语库；证据不足的条目进入待补证表，绝不推测补齐。核心做法是：把来源固定为带 `source_id / excerpt_id / locator` 的原文短摘录，先建候选，再逐条核对，最后用确定性脚本做交叉引用校验与版本化修订。

## 何时使用

- 给定领域或子方向、概念范围、数量目标、来源索引（`sources.json` / 来源卡）与网络条件，要求建新表（`mode=build`）。
- 要求核对已有术语表：重复词形、中英错配、单位/边界错误、缺证据（`mode=audit`）。
- 要求执行公开变更请求：合并别名、合并来源入口、补证、转待补证、保留稳定 ID 与版本（`mode=maintain`）。
- 触发语示例：「给多孔材料的气体吸附方向建一个中英术语表」「核对这份术语表的孔宽边界」「把同一篇文献的两个入口合并」「术语库维护并输出 changes.json」。

**不处理**：不做领域综述、不推断新概念、不替作者下科学结论；不把关键词命中当作定义；不生成未在来源中出现的引文；不联网检索（`offline_materials_only` 时）；不交付二进制/图片/Office 文件。

## 不变量（任何一步都不能破）

1. **引文逐字**：`evidence.quote` 必须是 `sources[].excerpts[].quote` 的原文（校验器做精确相等检查）；转述写进 `concept_note` / `definition`，不写进 `quote`。
2. **定位可回查**：每条证据有 `source_id` + `excerpt_id` + `locator`（章节/条号/摘要句序），来源有稳定 `source_id` / `work_id` 与 `reading_scope`。
3. **证据分级**：`support_type ∈ {term_usage, definition, bilingual_mapping}`；只有关键词或使用语境、没有定义/中英对应的条目不得标 `collected` 并称“已核实”。
4. **诚实阅读范围**：`access ∈ {full_text, partial_text, abstract_only, metadata_only, unread}`；只读摘要就写摘要，未读就写 `unread`；访问失败写 `access_failed`，不能写成 `missing` 或编造内容。
5. **不凑数**：`target_term_count` 是范围控制；少于目标须在 `summary.md` 解释原因，不得编造术语、别名或引文；多出目标须确属范围内且各条有证据。
6. **稳定 ID 与留痕**：旧表 `term_id` 尽量保留；合并记录旧 ID 去向（`merged_from` + `changes.json`）；修正保存 `before`/`after`；原始输出存 `raw/`，人工修订标 `actor=human`。
7. **不重复计数**：同一论文的不同入口（DOI/出版社页/预印本）合并为一个 `source_id`，另一入口放 `alt_urls`；来源卡与 `sources.json` 是同一材料的阅读版与结构化版。
8. **状态分开**：`status=collected` 只表示整理者收录，不等于第三方/学术评审通过；`pending` 必须写 `status_reason`。

## 运行契约

### 输入（以 `input.json` 为准，路径相对 input.json 所在目录）

| 字段 | 含义 |
|---|---|
| `mode` | `build` / `audit` / `maintain` |
| `domain`, `subfield`, `scope` | 申报领域、子方向、概念范围（冻结后不得临时更换） |
| `target_term_count` | 数量目标（范围控制） |
| `network_policy` | 通常 `offline_materials_only`；不得声称已联网检索 |
| `source_index` | `sources.json`（含 `sources[].excerpts[].quote/locator`） |
| `existing_library`, `evidence_file` | 旧表（audit/maintain 用） |
| `change_requests` | 变更/修订计划（maintain 用）；`requests[].ops[]` 见下 |
| `output_directory` | 本案例输出目录 |
| `run_profile` | 步骤/时长预算、模型记录要求 |

用例材料可能只有 `input.json` 而材料文件缺失：按 `missing` 处理（不是 `unread`），输出 `pending`/说明并停止编造。判定优先级：`concept_mismatch`（概念确实不对应）> `access_failed`（访问失败）> `missing`（未提供）> `unread`（有但未读）。

### 输出（每个案例独立目录，不覆盖原始材料）

| 文件 | 必备字段 |
|---|---|
| `terms.json` | `library_version`、`terms[]`；每条 `term_id, zh, en, subfield, definition, usage_boundary, aliases[], evidence_ids[], status, status_reason` |
| `pending.json` | `terms[]`（字段同上，`status=pending`，写明缺什么证据/冲突） |
| `sources.json` | `sources[]`；`source_id, work_id, title, authors, year, venue, language, url, alt_urls[], source_type, access, reading_scope, excerpts[{excerpt_id, quote, locator}]` |
| `evidence.json` | `evidence[]`；`evidence_id, term_id, source_id, excerpt_id, quote, locator, support_type, concept_note, reading_scope` |
| `changes.json` | `changes[]`；`change_id, date, type, term_id, related_term_ids[], before, after, reason, evidence_ids[], actor` |
| `run-log.json` | `runs[]`；`run_id, case_id, mode, started_at, ended_at, model, tools, network, inputs, outputs, commands, human_revisions[], limitations[]` |
| `summary.md` | 完成情况、收录/待补证数量、关键修订、未完成部分 |

完整字段与示例见 `reference/output_contract.md`。CSV 等替代格式须保留同等字段和关联关系；不接受 xlsx/png/pdf 等二进制。

### 变更操作（`ops`，`fix-plan.json` / `change-requests.json` 共用）

`merge_term{from,into}`、`set_field{term_id,field,value}`、`add_alias{term_id,alias}`、`add_term{term}`、`add_evidence{evidence}`、`merge_source{from,into}`、`set_source_field{source_id,field,value}`、`to_pending{term_id,status_reason}`、`drop_term{term_id}`。每个 op 必须带 `reason`（脚本会加 `[请求ID]` 前缀）。**有依赖的操作按顺序排**（例如先 `add_term` 再给新 ID 加别名）。

## 工作流（按顺序执行，不要跳步）

```bash
SKILL=/skills/weekly-skill          # 本地开发时为 <outputs>；用脚本所在目录定位
W=${W:-/tmp/termlib-work}; mkdir -p "$W"
python3 "$SKILL/scripts/probe_env.py" --skill "$SKILL" --work "$W"
```

### Step 0 — 侦察环境（10 秒）
确认 Python ≥3.9（只用标准库）；记录 skill 文件数/大小（≤50 个文本文件、≤500KB、≤2MB）；没有第三方依赖。

### Step 1 — 读题、解析输入与冻结范围
```bash
python3 "$SKILL/scripts/read_case.py" --input <case>/input.json --work "$W" --render-cards
```
- 读完整 `input.json`（不只摘要）与运行材料；把 `mode / domain / subfield / scope / target_term_count / network_policy / output_directory` 抄进计划。
- 若运行时另有自己的 `input.json`（如 `/input/input.json` 或 `/app/input/input.json`），**以运行时材料为准**，不要用本包 `cases/` 里的冻结样例替换它。
- 材料缺失：在 `summary.md` 与 `run-log.json.limitations` 写明，待补证而非编造。
- 若 `existing_library` 存在，先读旧表全部条目与证据，列出待核对项。

### Step 2 — 产出候选（只作线索）
```bash
python3 "$SKILL/scripts/mine_candidates.py" --sources <sources.json> --out "$W/candidates.json"
```
- `bilingual_pair`（中英对照行）、`definition_hint`（定义句）、`keyword_hint`（缩写/方法名）都只是线索；`keyword_hint` **永远不能**单独作为定义证据。
- 补充候选来自 Agent 阅读来源卡后的领域判断；候选 ID 不直接入表。

### Step 3 — 逐条核对：概念、中英对应、边界
对每个候选，回答四个问题：
1. **概念是否存在**：来源里是否确有其事（不是只出现词）？不是 → 不建条。
2. **规范中英表达**：优先国标术语条（`中文 English` 对照）与 IUPAC/ISO 原文；保留旧译/异形/缩写为 `aliases`，不重复建条；不同概念不强行合并（如“孔隙率”≠“孔容”）。
3. **使用边界**：适用对象、单位/端点、不可比条件、跨领域歧义、与相近概念的区分（写进 `usage_boundary`）。
4. **证据类型与阅读范围**：`definition` / `bilingual_mapping` / `term_usage`；按来源实际阅读范围填 `reading_scope`；未取得全文就只引摘要中确有的话。

**归并规则**：单复数、大小写、连字符、括号缩写、中英异译/旧译/缩写 → 同一概念的不同词形 → 合并为一条（别名）；英文限定词前缀（如 `BET specific surface area`）若只是方法限定 → 并入主条别名。词形相近但所指不同（`pore size` vs `pore size distribution`）**不合并**。

**待补证规则**：以下情形 `status=pending` 并写 `status_reason`（`missing_source` / `keyword_only` / `contrast_conflict` / `concept_mismatch` / `access_failed` / `unread_fulltext` / `ambiguous_boundary`）：只有关键词、只有二手描述、摘录不含定义或中英对应、来源未读、来源冲突、概念对应可疑。允许 `evidence_ids=[]`，不得用推测填 `definition`。

### Step 4 — 组装（build）
按 `reference/output_contract.md` 写 `sources.json`（每条 excerpt 含 `quote` 与 `locator`）→ `evidence.json`（逐条引用 excerpt，`quote` 与 excerpt 精确一致）→ `terms.json` / `pending.json`。术语 `definition` 是编者归纳，不是引文；引文只在 `evidence.quote`。建新表时 `changes.json` 可为空数组，`run-log.json` 记录实际模型、工具、网络、时间、命令与限制。

### Step 5 — 审计（audit）
```bash
python3 "$SKILL/scripts/audit_library.py" --library <old-library-dir> \
  --out-json "$W/audit-report.json" --out-md "$W/audit-report.md"
```
规则（确定性、只查机械可查项）：`duplicate_term`（精确/近似重复：中文包含、英文限定词前缀）、`duplicate_source`（同 work_id/标题）、`no_evidence`、`keyword_only`、`no_definition_evidence`、`mapping_suspect`（中文概念与英文词根不对应，如 孔径分布 ↔ *volume*）、`unit_suspect`（2/50 μm 之类阈值单位错误）、`missing_boundary`、`dangling_source`、`missing_excerpt`、`quote_mismatch`、`unread_source`、`metadata_only`、`missing_reading_scope`、`orphan_evidence`。报告只列问题与建议；**修订必须写成 `fix-plan.json` 的 ops**（每条有 reason + 证据 ID），保留 `before/after`。

### Step 6 — 应用修订（audit / maintain）
```bash
python3 "$SKILL/scripts/maintain_library.py" \
  --library <old-library-dir> --requests <fix-plan|change-requests>.json \
  --outdir <new-dir> --version 1.0.0 --case-id C01 --mode audit --date 2026-12-17
```
- 新版本输出到新目录；旧目录/旧文件不改；自动写入 `changes.json`、`run-log.json`、`summary.md`。
- `maintain` 时逐条执行 `requests[].ops`，逐项记录：合并去向、修改前后值、证据引用；无法执行的 op 写入 `run-result.json.failed` 并以非 0 退出，**不要静默跳过**。
- `--version`：建新表 1.0.0；维护后递增（如 1.1.0）。六份 JSON 的 `library_version` 保持一致。

### Step 7 — 交付门禁
```bash
python3 "$SKILL/scripts/finalize.py" --library <new-dir> --target <N> --version <v> \
  --write-summary --case-id C0X --mode <build|audit|maintain>
```
只有输出 `"result": "PASS"` 才交付。门禁检查：六份文件存在、字段齐全、ID 唯一、引用不断链、引文与 excerpt 逐字一致、待补证有原因、版本一致、`changes` 引用有效、`run-log` 有必填字段。规则通过 ≠ 学术核验通过；`summary.md` 必须如实写未完成/限制。

## 运行与降级

- **依赖**：Python ≥3.9 标准库（`json/re/pathlib/argparse/copy`），无需网络、无需第三方包。脚本均可用 `python3` 直接运行；路径含空格时加引号。
- **无网络**：不尝试联网；把联网核验写为后续任务/限制（`unread_fulltext` / `access_failed` 原因），不要伪造访问。
- **PDF 不能解析**：只用已提供的摘录与来源卡；不把“扫描件无法解析”写成“已读全文”；在 `run-log.limitations` 记录。
- **平台复跑**：运行时只给 `input.json` 与材料目录时，按 Step 1 解析相对路径；输出写到 `input.output_directory`（或 `/app/output`）。输入中的案例 ID 写在 `summary.md` 与 `run-log.json`，不复用旧案例答案。
- **预算**：参考配置为每案例 ≤40 Agent 步骤、≤20 分钟；超时先交付当前可校验结果，并在 `summary.md` 写清未完成项与已读范围。
- **自检（不依赖案例答案）**：`python3 "$SKILL/scripts/selfcheck.py" --work /tmp/termlib-selfcheck` 应输出 `SELFCHECK PASS (synthetic, no case answers)`。

## 常见坑

1. 把 `keyword_hint`（如 BJH、NLDFT）当定义 → 必须 `pending` 或补定义性原文。
2. 把 “pore volume distribution” 当中文“孔径分布”的英文 → 概念错配；用 `pore size distribution`。
3. 把孔宽阈值写成 μm → 标准值是 2 nm / 50 nm（大孔 >50 nm）；用 `unit_suspect` 自检。
4. 把“孔容”与“孔隙率”混同 → 前者是单位质量孔体积，后者是体积分数。
5. 同一论文 DOI 与出版社页建成两条来源 → 合并为一条 `source_id`，另一入口进 `alt_urls`，证据不重复计数。
6. 摘要写成结论、转述写进 `quote` → 只把原文短摘录写进 `quote`；`locator` 精确到章节/句序。
7. 合并时删掉旧 ID 不留痕 → 保留 `merged_from` 与 `changes.json` 的 `before/after`。
8. 为达数量目标补空条 → 允许少于目标并在 summary 说明。

## 申报领域与复用

本包冻结的公开任务：**材料科学 · 多孔材料的气体吸附与孔结构表征**（范围：孔尺度与孔径分布、孔容与表面积、吸附表征曲线）。冻结任务输入与材料见 `cases/C02/`；实际积累成果见 `library/`（含 `changes.json` 全量修订记录与 `raw/` 原始快照）；C01 旧表审计材料见 `cases/C01/`；C03 六项变更请求见 `cases/C03/`。

换领域/子方向时：只替换 `input.json`、`domain/subfield/scope`、`sources.json` 与来源卡，重做 Step 1–4；脚本、规则与输出契约不变。通用型作品应按每个已验证领域分别提供公开任务，不临时加入未申报领域。
