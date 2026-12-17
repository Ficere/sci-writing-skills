# SUBMISSION — 科研写作｜去除稿件中的冗余防御性表达

## 好任务

**面向的场景**：论文讨论已经写完，经过多轮润色后出现大量“谨慎”表达需要清理——把结论扩大到“所有情况”再郑重否认；把材料没有报告的干扰因素逐条列出，又提示读者对结果继续存疑；同一发现被反复弱化；结尾接一句模板化的“还需进一步研究”。同时，真正需要保留的限定夹在其中：非随机设计、样本量/把握度、阴性结果、研究明确报告的限制、作者的具体后续建议，以及授权范围内/锁定的文本。

**典型输入与期望产出**：每个案例给研究记录（`evidence.md` / `evidence.json`）、完整原稿（`original.txt`）与编辑要求；期望产出是**完整修订稿**（不是改动清单），加上主要改动说明与材料依据（按运行输出契约交付 JSON：`case_id`、`result.text`、`evidence`、`changes`、`status`、`uncertainties`）。

**为什么值得做**：无据的退让会掩盖有依据的发现，也会让审稿人误以为研究自认存在未报告的缺陷；反过来，为了“写得有力”而删掉真实限制（尤其阴性结果、非随机设计、把握度）则是事实性错误。把“哪些该删、哪些必须留、证据力度怎么匹配”固化成可复核的流程，比逐句凭语感润色更可靠。

**明确不处理**：从零起草讨论（由起草类 Skill 处理）；重新分析数据或改变结论方向；补写材料里没有的文献、数字、限制或机制；替作者决定学术立场；删除授权外/锁定文本；只交改动清单；不联网检索。

## 好作品

**入口** `SKILL.md`：frontmatter 含 `name=defensive-language-pruning` 与 `description`；正文给出不变量、输入/输出契约、Step 0–7 工作流、判断规则速查、异常处理与自检。核心原则是“以研究记录为唯一依据”：必要限定保留、无据退让清理、证据力度匹配、原稿准确可保持。

**脚本/文档分工**（仅 Python 3 标准库，无需第三方包与网络）：

| 文件 | 作用 |
|---|---|
| `scripts/editlib.py` | 共享核心：句子切分（保护缩写/小数点）、数字与引用抽取、防御性表达模式库、限制标记、否定词、证据字面重合、句级 diff、中英文词数 |
| `scripts/probe_env.py` | Step 0：Python 与技能包大小探测 |
| `scripts/read_case.py` | Step 1：读 `case.json`，解析 `materials[]` 实际路径，报告缺失、字数目标、授权/锁定措辞、隐含模式（revise/draft） |
| `scripts/defensive_scan.py` | Step 2：只**标候选**（不自动改）：8 类防御性表达（含跨句“扩大范围→回撤”配对、证据字面重合度），输出 JSON/MD |
| `scripts/diff_audit.py` | Step 5：改后保留项核对：删数字/引用=error、新增无据数字=error、删限制标记句/否定词减少=warning、改动句与词数比；不通过则非 0 退出 |
| `scripts/make_result.py` | Step 6：组装并校验 v0.6 输出 JSON（case_id/result.text/evidence/material_id 合法/status 规则/数组齐全） |
| `scripts/selfcheck.py` | 合成样例端到端自检（无案例答案） |
| `reference/defensive_taxonomy.md` | 分类、中英示例、改写规则、保留清单、常见误区（R1–R3 的领域内容） |
| `reference/output_contract.md` | 输出 JSON 契约、中间文件与交付方式 |
| `reference/quality_checklist.md` | 按 R1–R4 与 S 设计的自检项 |

**主要步骤与判断规则**：读案例 → 先从研究记录建 `claim_ledger`（finding / comparison / negative / design_boundary / limitation / author_next_step / unverified / locked，逐条带 `material_id` 与数字）→ 扫描候选 → 逐句四问（记录有依据吗？是必要边界吗？是扩大后回撤吗？证据力度匹配吗？）→ 删除/改写为最小必要修改并写 `decisions.json` → 生成完整修订稿 → `diff_audit` 核对数字/引用/限制/否定 → 组装契约 JSON → 最终自查。关键规则：未报告的因素不等于缺陷；必要限制一条不删；相关性不写成因果；原稿准确处保持；授权外文本逐字保留；改动必须有材料依据。

**如何调用/复用**：运行时把本目录放到 `/skills/weekly-skill`，按 `SKILL.md` 的 Step 0–7 执行即可；脚本不含任何案例文本或答案，换任何“原稿 + 研究记录 + 编辑要求”的修订任务都适用。换语言（中/英）无需改脚本；换领域只需换材料。

## 好效果

**实际做过的验证（本地、真实执行；未在平台运行时上跑过，未提交）**：

1. **合成自检**：`python3 scripts/selfcheck.py --work /tmp/defensive-skill-selfcheck` → 全部断言通过，末尾 `SELFCHECK PASS (synthetic, no case answers)`。合成样例（自创的 4 句原稿 + 研究记录）验证：
   - `read_case` 解析 3 份材料、无缺失；
   - `defensive_scan` 检出 `empty_hedge`、`weak_verb_stack`、`hedge_stack`、`scope_inflation`、`scope_then_retract`、`unsupported_confounder`、`boilerplate_future` 共 3 个候选句；
   - 忠实改写（删套话与扩大/回撤、保留 42%、p=0.003、15% 与“diet not recorded”）→ `diff_audit` PASS（0 error）；
   - 删掉 42% → `diff_audit` 报 error；删掉“diet was not recorded” → 报 warning；原稿原样 → 0 句改动且 PASS；
   - `make_result` 生成并校验契约 JSON（case_id/result/evidence/changes/status/uncertainties）；把 `material_id` 改成未声明文件 → 被拒绝。
2. **文件与依赖**：脚本均为 Python 3 标准库；`probe_env.py` 可报告包大小；包内只含文本文件；无凭据。
3. **判断规则的边界**（写进 taxonomy 与 checklist，未声称已用真实案例验证）：未报告因素不写成缺陷；提纲“待核实”不写成研究缺陷；阴性结果、非随机设计、把握度、明确限制保留；授权外文本逐字保留；不改证据力度；原稿准确可保持。

**尚未验证 / 限制**：

- 本题的实际评测材料（C01–C03 的 `materials/evidence.md`、`original.txt`）未随题包下发（题包只有 `case.json` 与 `output-contract.md`），因此**没有在真实案例上跑过**，也没有平台 R/V/S/T 分数或基础 Agent 对照；本作品只报告合成自检与规则设计。
- 扫描器是启发式：`may/might` 等弱化词在合法的假设句、机制讨论中也会被标出，需按 `claim_ledger` 人工判断；它不会自动删除。
- `diff_audit` 用数字/引用/限制标记做机械核对，无法判断“保留的句子是否被改得失去原意”，也无法识别所有阴性结果表述（需人工逐条核对保留清单）。
- 未验证超长稿件/输出截断分支；未验证中英混排的极端格式（脚本支持中英文规则，但合成自检以英文为例）。
- 未验证平台 64 次请求/900 秒/16384 token 预算内的实际运行表现；SKILL 已写明超时先保存可用完整稿并如实标状态的降级策略。
