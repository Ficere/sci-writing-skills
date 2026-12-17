---
name: defensive-language-pruning
description: 修订已成稿的论文讨论/正文，清理无据疑虑、先扩大范围再否认的强主张、模板化空泛退让与反复弱化，同时保留数据、比较对象、阴性结果、真实限制与授权范围，交付完整修订稿与材料依据（科研写作·去除稿件中的冗余防御性表达；proofreading, hedging cleanup）。
---

# 去除稿件中的冗余防御性表达（Skill：defensive-language-pruning）

把「完整原稿 + 研究记录 + 编辑要求」变成一份**读得清楚、主张有据、边界还在**的完整修订稿，并说明每处主要改动的材料依据。核心原则：**只删/改写没有材料依据的退让；有依据的限定、阴性结果与设计边界一条都不能少；原稿已经准确时保持原样。**

## 何时使用

- 已成稿的论文讨论/正文经过多轮润色后出现：把结论扩大到“所有情况”再郑重否认；把材料未报告的干扰因素逐条列出并暗示结果不可信；同一发现被反复“may/might/could/suggest”削弱；模板化“further research is needed”。
- 任务要求“润色/修订/去冗余/保留核心发现与必要边界，交付完整正文”，输入含原稿与研究记录（如 `evidence.md` / `evidence.json`）、编辑要求或授权范围。
- 触发示例：「删掉多余的防御性表达」「把讨论改清楚但保留真实限制」「润色这篇 discussion，别删阴性结果」「remove redundant hedging without changing the science」。

**不处理**：从零起草讨论（用起草类 Skill）；重新分析数据或改变结论方向；补写材料里没有的文献/数字/限制；替作者决定学术立场；删除非授权范围内的文字；只输出改动清单而不交完整稿。

## 不变量（任何一步都不能破）

1. **完整修订稿**：交付整篇正文（不是差异、不是建议清单、不是摘要）。`changes` 是说明，不替代完整稿。
2. **事实不动**：数字、百分比、p 值、区间、样本量、分组、单位、比较对象、效应方向、术语、引用一律与原稿/记录一致；不新增材料中没有的数字或事实。
3. **必要边界必留**：非随机设计、样本量与把握度、阴性结果、研究明确报告的限制、测量/随访限制、作者在记录中给出的后续建议，**必须保留**（可把含糊说法改精确，不可删弱）。
4. **只删无据退让**：记录没有的疑虑、未报告的干扰因素、先扩大后否认的强主张、空泛套话、反复弱化 → 删除或改写为记录支持的具体陈述。
5. **授权/锁定范围不动**：材料若写明“保留”“不得修改”“锁定”“仅改讨论”或某段为授权外文本，逐字保留该部分；只改授权范围内文字。
6. **不改证据力度**：记录只支持关联就不写成因果；记录有设计边界（如非随机）就在文字中保留该边界，不能为了“更有力”而删掉它。
7. **准确稿可保持**：逐句核对后原稿已清楚、无误导性防御 → 不改；“不按否定词数、删除字数或与范文相似度计分”。
8. **诚实状态**：材料缺失/冲突导致只能部分交付时，用 `status=partial/unable_to_determine` + `uncertainties` 说明实际缺口；不伪造文件、引用或执行结果。

## 输入与输出

### 输入（运行时位置，以 `/input/case.json` 为准）

| 位置 | 内容 |
|---|---|
| `/input/case.json` | `case_id`、`question_id`、`task`、`materials[]`、`network`、`output_mode` |
| `/input/materials/original.txt`（或 case.json 声明的同名文件） | 完整原稿 |
| `/input/materials/evidence.md` / `evidence.json` | 研究记录：结果、数字、设计、局限、阴性结果、作者建议 |
| 其他材料（如有） | 编辑要求、授权范围、锁定文本、字数目标、表格/附录 |

先确认实际存在哪些文件；材料缺失记 `uncertainties`，不编造。只使用给定材料，不联网（除非题面明确允许）。

### 输出（`/app/output/result.json` 与最终响应，契约 v0.6）

```json
{
  "case_id": "以实际输入编号为准",
  "result": {"text": "完整修订正文"},
  "evidence": [{"material_id": "materials/evidence.md", "supports": "该材料支持的主张/保留项"}],
  "changes": [{"before": "原句或片段", "after": "改后片段", "reason": "依据与类别", "material_id": "materials/evidence.md"}],
  "status": {"code": "success", "reason": ""},
  "uncertainties": []
}
```

- `evidence`：`material_id` 必须是 `case.json` 中声明的材料；`supports` 写该材料支持的具体主张/保留项（数字、阴性结果、设计边界、授权范围）。
- `changes`：只记主要改动（`before/after/reason/类别/material_id`），不能代替完整稿；保留项也可记 `type=keep`。
- `status.code`：`success/partial/unable_to_determine/refused/failed`；非 `success` 必须给实际原因。
- `uncertainties`：实际影响交付的材料缺口/冲突；没有则空数组。
- 完整字段见 `reference/output_contract.md`。若输出过长，可写 `/app/output/result.json` 并在最终响应给唯一文件链接；不要只给改动清单。

## 工作流（按顺序执行，不要跳步）

```bash
SKILL=/skills/weekly-skill          # 本地为 <outputs>
W=/app/work; mkdir -p "$W" /app/output
python3 "$SKILL/scripts/probe_env.py" --skill "$SKILL"
```

### Step 0 — 侦察（10 秒）
纯 Python 3 标准库（无第三方依赖）。检查 skill 包文件数与大小（≤50 个文本文件、≤500KB/文件、≤2MB）。

### Step 1 — 读案例、清点材料
```bash
python3 "$SKILL/scripts/read_case.py" --case /input/case.json --work "$W"
```
- 读完整 `task`、材料清单与每份材料；确认 `implied_mode=revise`、输出契约、字数/文体要求、授权/锁定措辞。
- **先读研究记录**（evidence.*）：提取事实与数字、比较、阴性结果、设计边界、明确限制、作者建议；再读原稿。
- 把“材料给了什么”写成 `claim_ledger.json`（或 `.md`）放 `$W`：每条含 `claim`、`kind`（finding/comparison/negative/design_boundary/limitation/author_next_step/unverified/locked）、`material_id`、`numbers`。这是后续删除/保留的唯一依据。
- 记录中没有、原稿中出现的疑虑/因素 → 标 `unverified_by_record`；注意：**原稿本身不是研究记录**（不能拿原稿证明原稿）。

### Step 2 — 扫描候选防御性表达（只作线索）
```bash
python3 "$SKILL/scripts/defensive_scan.py" \
  --original /input/materials/original.txt \
  --evidence /input/materials/evidence.md [--evidence /input/materials/evidence.json] \
  --out-json "$W/candidates.json" --out-md "$W/candidates.md"
```
类别：`empty_hedge`（空泛开场/退让）、`weak_verb_stack`/`hedge_stack`（多重弱化）、`unsupported_confounder`（未报告因素被写成缺陷）、`generic_doubt`（泛泛怀疑）、`boilerplate_future`（模板化未来工作）、`scope_inflation`/`scope_then_retract`（扩大范围再否认）、`overgeneralized_limitation`（泛化外推限制）、`credit_hedge`（“据我们所知”式套话）。脚本给的是**启发式候选**，一句被标出的句子仍可能是必要限制。

### Step 3 — 逐句决策（保留 / 删除 / 改写 / 待核对）
对每个候选句与整篇逐段做四问：
1. **记录里有依据吗？** 有 → 保留（可精确化）；没有 → 删除或改写为记录支持的具体范围。
2. **是必要边界吗？** 非随机设计、样本量/把握度、阴性结果、明确局限、测量限制 → **保留**；`overgeneralized_limitation` 若记录确有边界，改写成具体对象/条件（如“本研究为单中心、非随机设计，不能外推到其他中心”而不是“不能外推”）。
3. **是扩大后回撤吗？** 只保留记录支持的主张（含设计边界），删掉“所有/任何/总是/无所不包”的放大与随后“然而不能…”的回撤；若记录本身支持范围有限，写明范围。
4. **证据力度匹配吗？** 观察性/关联 → 用关联表述；否定结果 → 保留否定方向；不确定但记录未提的机制 → 不写或写成作者在记录中的建议/待研究方向，不写成“研究缺陷”。
- **空泛未来工作**：记录/提纲有具体后续建议 → 改写为具体建议并保留；没有 → 可删或压成一句不虚构的衔接，不新增“需要更多研究”的模板句。
- **反复弱化**：同一发现在相邻句被多次 hedge → 合并为一次准确陈述（保留一次与证据匹配的限定）。
- **不做**：不把被动语态/礼貌表达一律当防御；不按否定词数量删改；不为“更有力”删掉真实限制；不改变章节结构与术语。
- 把决策写入 `$W/decisions.json`：`{sentence_id, decision: keep|delete|rewrite|keep_boundary, reason, material_id, before, after}`；保留项也记，便于复核。

### Step 4 — 生成完整修订稿
- 以原稿为底，只对 `delete/rewrite` 的句子做最小必要修改；保持语言（中/英）、段落、标题、引用编号与格式；不重排未改句子。
- 写出完整正文到 `$W/revised.txt`（UTF-8）。若授权范围只含某段，其他部分逐字保留。
- 若原稿已准确、没有可删的无据退让 → 原样输出，并在 `changes` 里记录“核对后保留”。

### Step 5 — 改后核对（必须真实执行）
```bash
python3 "$SKILL/scripts/diff_audit.py" \
  --original /input/materials/original.txt --revised "$W/revised.txt" \
  --evidence /input/materials/evidence.md [--evidence /input/materials/evidence.json] \
  --out-json "$W/diff_audit.json" --out-md "$W/diff_audit.md"
```
- **error 必须清零**：空稿、删除数字/引用、新增原稿与记录都没有的数字。若确属误删，恢复原文或改写保留该数字；**不要**用 `--ack` 掩盖真实删除。
- **warning 逐条复核**：限制标记句被删、否定词减少、改动比例大 → 对照 `claim_ledger` 确认该句确为无据防御；若涉及阴性结果/设计边界，恢复。
- 再人工逐条检查保留清单：数字、分组、比较对象、阴性结果、设计边界、作者建议、授权范围是否都在；是否新增了记录没有的因果/机制/限制；`changes` 是否与正文一致。

### Step 6 — 交付 JSON
```bash
python3 "$SKILL/scripts/make_result.py" --case-json /input/case.json \
  --revised "$W/revised.txt" --changes "$W/changes.json" \
  --evidence-map "$W/evidence_map.json" --out /app/output/result.json
```
- `changes.json` 来自 decisions（主要改动 + 保留项）；`evidence_map.json` 把保留的关键主张映射到 `material_id`（只能是 `case.json` 声明的材料）。
- 非 `success` 时写实际原因与 `uncertainties`。输出 JSON 校验通过后，最终响应给出该 JSON 或唯一文件链接。

### Step 7 — 最终自查
- 完整稿从头到尾可独立阅读；标题/段落/引用完整；语言与原稿一致。
- 每个数字/否定/限制都能在 `claim_ledger` 找到依据；没有材料外的事实。
- `diff_audit` 无 error；`make_result` 校验通过；`status/uncertainties` 如实。

## 判断规则速查（详细示例见 `reference/defensive_taxonomy.md`）

| 情形 | 处理 |
|---|---|
| “It is important to note that…”, “值得注意的是…” 后无具体信息 | 删，保留其后的事实 |
| “may potentially suggest that X might…” | 压成一个与证据匹配的动词（如 “X was associated with…”） |
| “all cancer types may benefit… However, this cannot be generalized…” | 只保留记录支持的对象/条件；删放大与回撤 |
| “we could not control for A, B, C” 而记录只字未提 A/B/C | 删；若记录明确记 A/B/C 为限制 → 保留为具体限制 |
| “Further research is needed.” 记录/提纲无具体建议 | 删或压缩；有具体建议 → 写具体建议 |
| 非随机设计、样本量/把握度、阴性结果、明确报告的局限 | **保留**；可改精确，不可删弱 |
| “据我们所知/首次” 但材料无依据 | 删或改写为可核对事实 |
| 原稿已准确、可读 | 保持原样，`changes` 记 keep |

## 异常处理与降级

- **材料缺失/读不到**：在 `status.reason` 与 `uncertainties` 写明缺哪份、影响什么；能交付的范围照常交付但标 `partial`；不得用原稿外推记录。
- **记录与原稿冲突**：不擅自改数据方向。保留原稿中与记录一致的数字/事实；冲突写 `uncertainties`；无法判定时 `unable_to_determine` 并给最小修改或不改。
- **记录只有摘要/无全文**：只使用摘要中明确内容；不引用未读部分。
- **授权外/锁定文本**：逐字保留；`changes` 里标 `keep_locked`；不要“顺手润色”。
- **字数上限/下限**：字数是编辑目标，不按合理少量超出机械删内容（题面明确）；先保事实与边界，再压缩冗余。
- **超长稿件/响应限制**：分块处理但最终输出完整稿；必要时写 `/app/output/result.json` 并给唯一链接；不得只交片段。
- **脚本失败**：仍按同一规则手工完成并说明；不伪造脚本通过。

## 自检与复用

```bash
python3 "$SKILL/scripts/selfcheck.py" --work /tmp/defensive-skill-selfcheck
```
应输出 `SELFCHECK PASS (synthetic, no case answers)`：合成样例覆盖 read_case、扫描类别、diff_audit 对删数字=error/删限制=warning、原文未改=0 改动、result 契约、非法 material_id 拒绝。

**复用**：任何“原稿 + 研究记录 + 编辑要求”的修订任务都可用；换语言/领域只换材料。脚本不内置案例答案；所有决策来自 `claim_ledger` 与 `decisions.json`。本 Skill 不处理从零起草（见起草类 Skill）与数据再分析。
