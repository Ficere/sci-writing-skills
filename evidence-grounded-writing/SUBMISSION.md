# SUBMISSION — 文献证据驱动写作：完成产物，也保留来源

## 好任务

**真实问题**：让模型“多写”不难，难的是**每一句有依据的话都能被指认依据在哪里、依据有多强**。
现有 Agent 写综述/讨论时的典型失败：只在摘要里找“像样”的句子当引文；引用挂着但原文只是相近
或更弱/更强的表述；相关性写成因果；单篇小样本写成领域共识；冲突证据被藏起来；数字和样本量
没有出处；参考文献是“看起来完整”的列表却无法回查；成稿没有论断清单/证据表，评审无法逐句核对。

**为什么值得做**：科研写作的可信度来自四件事——**找得到**（论断→原文段落，而非“有引用”）、
**对得上**（文献真实、元数据准确、原文真的支持该句）、**说得准**（强度/不确定性与设计相称）、
**复得现**（论断清单、证据表、原文摘录、判定理由可独立回查）。本题要求“论断清单—证据表—成稿”
三段交付，且平台用 3 个固定案例对比基础 Agent/加载 Skill 的结果；所以 Skill 必须把逐字证据、
强度分级、措辞审计、引用编号与数字溯源做成可运行的门禁，而不是提示词口号。

**边界**：不做论文排版格式（相邻课题）、纯语言润色、不基于提供材料的开放写作；不预置正式案例
答案；材料不足/未研究的问题写进 uncertainties 而不下结论。引用只支持数字标记 `[n]`。

## 好作品

**入口**：`SKILL.md`（合法 `name`/`description` frontmatter、触发条件、运行契约、Step 0–6、
异常与降级、限制）。

**文件清单**（约 38 个文本文件，约 0.5 MB，无二进制/符号链接）：

| 目录 | 内容 |
|---|---|
| `SKILL.md` | 主流程、规则、运行契约、异常表、限制 |
| `scripts/extract_sources.py` | 全部来源 → `blocks.json`/`sources.json`/`materials.txt`/`inventory.json`；标题/作者/年份/DOI/期刊、设计线索、样本量提示、原文参考文献表解析 |
| `scripts/grade_evidence.py` | 确定性强度分级：design_grade + replication + consistency + sample − limitations → strong/moderate/weak/insufficient |
| `scripts/language_audit.py` | 措辞审计 R1–R5：过度断言/欠断言/因果/缺 caveat/忽略冲突 + 替换建议 |
| `scripts/check_claims.py` | 论断校验（引文逐字+block、状态与 scope 一致、数字溯源、分级一致、措辞）+ 生成编号 `references.json`/`reference_map.json` |
| `scripts/validate_draft.py` | 草稿校验（draft_sentence 逐字映射、`[n]` 集合=证据来源、数字溯源、措辞、映射率、字数、必含项、参考文献全被引） |
| `scripts/assemble_outputs.py` | 证据表（json/csv/md）、参考文献、证据映射、数字事实映射、变更记录、运行报告、`result.json` |
| `scripts/selfcheck.py` | 合成写作案例端到端 + 14 类负例自检 |
| `scripts/probe_env.py` / `discover_input.py` / `skilllib.py` | 环境探测、输入/契约映射、PDF/DOCX/PPTX 抽取与块锚定 |
| `reference/claim_schema.md` | `claims.json` 字段、状态一致性、引用编号、draft 规则 |
| `reference/evidence_grading.md` | 强度分级公式、字段口径、示例 |
| `reference/precision_rules.md` | 措辞—强度—设计对应表、不确定性表达、数字/引用规则 |
| `reference/quality_checklist.md` | rubric 对照清单 |
| `templates/claims.template.json` / `draft.template.md` | 论断与草稿骨架 |
| `examples/` | 合成输入与示例输出（标注示例，非正式案例答案） |

**关键设计（逐条对照评分点）**：

- **找得到**：论断拆成 `claims[]`；每条证据必须有 `source_id` + `block`（`[bNNNN]` 块锚定） +
  逐字 `quote` + `locator`（自动补成 `S01 p.2 §Results [b0012]`）+ `note`（为什么支持）。
  `check_claims.py` 逐条做规范化子串校验，找不到给出相近 block 建议。
- **对得上**：引文必须在该 `block` 所在来源中逐字存在；`support_scope` 区分 supports/partial/
  contradicts/context；状态与 scope 一致性硬门禁；参考文献只从被引来源生成（按 `S01→1` 编号），
  元数据由原文首页/DOI 抽取并标 `metadata_status/missing_fields/needs_manual_check`；草稿 `[n]`
  标记集合必须**等于**论断的证据来源集合，所有参考文献必须被引用。
- **说得准**：`strength_rationale` 五字段 → 确定性分数 → 等级；`strength` 必须等于算出等级
  （不匹配报 `strength_mismatch` 并给建议）；`language_audit.py` 检查过度断言（weak+proves 等）、
  欠断言（strong 只用 may）、因果（观察性设计+leads to）、weak 缺 caveat、冲突未承认；
  每个论断有 `caveat`（弱证据）、`status`、`evidence_gap`（unsupported）。
- **复得现**：`draft.md` 中每条论断句逐字对应 `claims.json.draft_sentence`；数字句必须被映射；
  证据映射 `evidence_map.json`（claim→sentence→block→quote）、数字事实映射 `preserved_facts.json`
  （每个数字→claim→source→block→quote，`grounded` 标志）、`evidence_table.csv/md`、
  `references.md`、`run_report.md`、`change_log.json`；任何人可按 block id 回原文复核。
- **冲突与不确定性**：`conflicts[]`（双方 quote + resolution）必须记录有 contradict 证据的冲突；
  unsupported 论断必须 `evidence_gap` 且 `in_draft=false`（不得进正文）；`uncertainties.json`
  汇总冲突、未进正文论断、引用元数据缺失、来源解析问题、措辞告警、未映射句、未定位数字。
- **可靠降级**：PDF 多路线抽取（pdftotext/PyMuPDF/pdfplumber/pypdf/mutool/内置回退）；仅有摘要、
  摘要与全文矛盾、材料不足、字数/必含项冲突、引用元数据缺失均有明确处理与 `partial_reasons`；
  组装在 claims/draft 未过时拒绝并写 `status=failed`。
- **生态**：无案例硬编码；`claims.json` 结构通用；脚本仅标准库；`selfcheck.py` 正例 + 14 类负例；
  公开 GitHub 目录。

**最小调用示例**（合成，非正式案例）：

```bash
SKILL=/skills/weekly-skill; W=/app/work; O=/app/output; I=/input
mkdir -p "$W" "$O"
python3 "$SKILL/scripts/probe_env.py" --work "$W"
python3 "$SKILL/scripts/discover_input.py" --input "$I" --work "$W"
python3 "$SKILL/scripts/extract_sources.py" --input "$I" --work "$W"
# 读 materials.txt / inventory.json / task.md → 写 work/claims.json
python3 "$SKILL/scripts/check_claims.py" --work "$W"     # → references.json / reference_map.json
# 按 draft_sentence 逐字写 work/draft.md（含 [n] 标记）
python3 "$SKILL/scripts/validate_draft.py" --work "$W"
python3 "$SKILL/scripts/assemble_outputs.py" --input "$I" --work "$W" --output "$O"
```

复现：`python3 scripts/selfcheck.py --work /tmp/write-selfcheck`。

## 好效果

**本地真实执行证据（合成自备文献，不涉及任何隐藏/正式案例）**：

1. `python3 scripts/selfcheck.py --work /tmp/write-selfcheck` → **`RESULT: PASS (55 checks)`**：
   - 抽取：2 篇伪文献（RCT + 前瞻队列/嵌套病例系列）解析 `status=ok`；标题/作者/年份/DOI/期刊
     全部抽出，`study_design_hints` 识别出 `randomized controlled trial` 与 `cohort`；原文参考文献表
     各 1 条；`materials.txt` 按 `[bNNNN]` 成块；
   - 论断：5 条（strong 1 / moderate 1 / weak 2 / insufficient 1；supported 3 / partially 1 /
     unsupported 1）；4 条进正文 + 1 条 unsupported 不进正文；2 条来源文献按 `S01→1, S02→2` 编号，
     元数据均 complete；冲突登记 1 条（RCT/队列 vs 18 例病例系列）；
   - 确定性分级与建议一致：C01 strong、C02 moderate、C03 weak、C04 weak、C05 insufficient；
   - 草稿：132 词（word_limit=132，80%–115% 内）；4/4 实质论断句映射（含 2 条过渡句豁免后
     mapped 4/5=80%）；标记 `[1,2]` 与证据来源逐一相等；7 个数字事实全部定位到 quote（missing 0）；
   - 证据表：4 行，每行有逐字 quote、locator（`S01 p.X §Section [bNNNN]`）、scope、note；
   - 输出 17 个文件，`result.json` 含 `case_id=SYNTH-WRITE-01` 与全部契约字段
     （deliverable/preserved_facts/evidence_map/change_log）；unsupported C05 记入
     `uncertainties.json.claims_not_in_draft`、`evidence_map` 标 `in_draft=false`；
   - 负例（全部被拒并给出原因）：非逐字引文、强度与 rationale 不符、weak 证据写成 proves
     （R1_OVERCLAIM）、`supported` 但只有 `partially_supports`、未知 source_id、数字 55% 无源、
     unsupported 进正文、草稿句缺失、缺 `[n]`、`[n]` 引用错源、未映射数字句、超字数、
     未引用参考文献、校验失败时组装拒绝并写 `result.json.status=failed`。
2. **期间修复的真实问题**（已纳入自检断言）：块切分把“标题行 + 首段”并成一块导致参考文献表
   解析为 0 → 块切分在标题行处断开；`due to` 被当作因果词误报（“due to size”不是因果断言）→
   因果词表收窄；`unsupported` 论断在 `in_draft=false` 分支被提前跳过，草稿里出现也检测不到 →
   先检查 unsupported 句再跳过；自检本身把 draft 用 `write_json` 写成带引号的 JSON 字符串
   （positive 校验 139 词/4-of-6）→ 改为 `write_text`。
3. **确定性**：同输入重复运行结果一致（时间戳除外）；分级/措辞/引用校验均无随机成分。
4. **人工检查**：`run_report.md` 汇总了体裁/受众/字数/论断/强度/引用/冲突/不确定；`evidence_table.md`
   与 `references.md` 可读；`preserved_facts.json` 可逐数字回查。

**尚未验证 / 限制（如实说明）**：

- 未在平台 3 个固定隐藏案例上运行，**没有平台分数**；本报告不含任何 benchmark 分数；
- 未做本地“基础 Agent vs Skill Agent”对照实验——该对照由平台在固定案例 × 3 次重复上产生；
- 强度分级是基于结构化 `strength_rationale` 字段的启发式（design/replication/consistency/sample/
  limitations），不是临床/方法学证据分级金标准；rationale 字段写错会传导到等级与措辞判定；
- 引用只支持数字 `[n]`；作者—年份等样式不参与校验（可写在正文但不做一致性检查）；
- 参考文献元数据来自源文本/DOI 启发式抽取，可能不全（`needs_manual_check`）；synth 自检中两篇
  文献元数据完整（complete），真实隐藏案例可能出现 `partial` 并需人工核对；
- 本地只测了文本源（.md）抽取与内置 PDF 回退；真实环境优先 `pdftotext`/PyMuPDF 等；
- 隐藏案例输入 schema 未知（契约字段/材料形态可能不同），由 Agent 读真实 `task.md`/`case.json`/
  来源后写 `claims.json` 与 `draft.md`；脚本负责逐字/分级/引用/映射校验与组装。
