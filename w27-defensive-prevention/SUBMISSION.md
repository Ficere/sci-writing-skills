# SUBMISSION — 科研写作｜讨论起草中的冗余防御性表达预防

## 好任务

**面向的场景**：结果已出、研究记录已整理，需要起草论文讨论初稿。输入是研究记录（`evidence.json` / `evidence.md`）、来源状态明确的讨论提纲（`outline.md`）以及文体/字数要求（如 350—500 字中文讨论）。提纲里常混着三类东西：已确认的发现、待核实的问题（“会不会还有别的因素”）、作者后续建议；写作者很容易把待核实问题写成研究已有的缺陷，或额外加上没有资料支持的退让。

**期望产出**：一段**发现清楚、限定有依据、作者能接着用**的完整讨论正文——点估计与区间、比较对象与方向、阴性结果、设计边界（非随机、样本量、把握度针对的效应范围）、真实限制与具体后续工作都在；没有把提纲里的疑问写成缺陷，没有材料外的数字/机制/限制；按字数与文体交付完整正文（natural text，不附 JSON/自评/来源表）。

**为什么值得做**：讨论是研究主张与证据力度最容易失配的地方。写得太“满”会超出数据支持（把所有对象一网打尽、把关联写成因果）；写得太“虚”会因无据退让让有依据的发现显得不可信。把“来源状态 → 正文写法”的规则提前到起草阶段，比成稿后再删改更能保住事实与边界。

**明确不处理**：修改已完成稿件（修订类 Skill）；重新分析数据或改变结果方向；补写材料没有的文献、数字、机制、限制或未来工作；替作者编造后续研究；输出 JSON/自评/来源表；联网检索。

## 好作品

**入口** `SKILL.md`：frontmatter 含 `name=discussion-drafting-boundaries` 与 `description`；给出不变量（只用材料、数字忠实、来源状态分明、必要边界必留、不预先设防、证据力度匹配、完整 natural text、诚实缺口）、输入/输出、Step 0–7、来源状态写法速查、异常处理与复用。

**脚本/文档分工**（只用 Python 3 标准库，无需第三方包与网络）：

| 文件 | 作用 |
|---|---|
| `scripts/draftlib.py` | 核心：中英文句切分、数字抽取、防御性表达模式库（含中文模板化退让/未报告混杂/扩大范围）、限制/阴性/设计标记、提纲条目解析与来源状态分类（fact/unverified/suggestion/unknown）、证据台账（按 key/关键词分到 facts/design/limitations/negative/mechanism/suggestions/general）、中文字数统计 |
| `scripts/probe_env.py` | Step 0：Python 与包大小 |
| `scripts/read_case.py` | Step 1：读 `input.json`，解析 `materials[]` 实际路径、字数范围、语言、输出模式，报告缺失 |
| `scripts/build_ledger.py` | Step 2：把 `evidence.json` / `evidence.md` / `outline.md` 变成 `ledger.json`（含提纲来源状态计数与记录数字清单） |
| `scripts/draft_audit.py` | Step 5：成稿回读的机械核对——未知数字（error）、JSON/自评/来源表（error）、防御性表达候选、待核实例外句可能被写成事实、记录中的设计/阴性/限制缺失、字数偏差、关键数字未用（warning）；输出 JSON/MD |
| `scripts/selfcheck.py` | 合成样例端到端自检（无案例答案） |
| `reference/source_status_rules.md` | 来源状态对照表、合成示例（含“待核实被写成缺陷/无据退让/先扩大再回撤/阴性写成趋势/机制力度/后续工作”）、推荐结构、字数预算、文体、保留清单 |
| `reference/output_contract.md` | 自然正文交付 v0.10、缺失/冲突处理、过程文件、校验命令 |
| `reference/quality_checklist.md` | 按 R1–R4 与 S 设计的自检项 |

**主要步骤与判断规则**：读任务与材料 → 先建来源台账（记录里的 facts/design/limitations/negative/mechanism/suggestions + 提纲每条的状态）→ 做结构/字数规划 → 按规则起草（事实写成事实、阴性写成阴性、边界写清、机制按记录措辞、待核实只作开放问题或不写、建议写成具体后续）→ `draft_audit.py` 回读 → 最终只交完整正文。关键防线：提纲的“待核实”不是研究缺陷；记录未报告的因素不写；不为凑字数加内容；不为“有力”删边界或把关联写成因果；材料缺失如实说明。

**如何调用/复用**：运行时挂到 `/skills/weekly-skill`，按 `SKILL.md` Step 0–7 执行；脚本不含任何固定案例内容或答案，换领域/语言只换材料。中英文防御性模式均在 `draftlib.py` 中；过程文件（`case_plan/ledger/draft/audit`）留 `/app/work` 供复核，正文不附这些表。

## 好效果

**实际做过的验证（本地、真实执行；未在平台运行时上跑过，未提交）**：

1. **合成自检**：`python3 scripts/selfcheck.py --work /tmp/drafting-skill-selfcheck` → 全部断言通过，末尾 `SELFCHECK PASS (synthetic, no case answers)`。合成样例（自创研究记录 + 提纲，含 1 条“待核实：是否还有其他因素影响产物浓度？”与 1 条作者建议）：
   - `read_case` 解析 3 份材料、字数区间 120—220；
   - `build_ledger` 分出 facts/design(2)/limitations(2)/negative(3)/mechanism/suggestions/outline(7)，提纲状态为 `{unknown:4, fact:1, unverified:1, suggestion:1}`，记录数字 22 个（23%、95%CI、11%–35%、p=0.01、18%、7%–29%、120、10% 等）；
   - **好稿**（保留 23%/CI/p、18%/CI、阴性结果 p=0.62、非随机/单中心/120 例/把握度 10%、后续独立中心验证；不写“其他因素”）→ `draft_audit` PASS，134 字，0 error 0 warning；
   - **坏稿**（加“所有情况下均适用”“不能排除其他因素”“尚待进一步研究”“未来仍需更多研究”“有效率达 99%”，漏写阴性结果）→ 2 error（99% 为材料外数字）+ 6 warning（`scope_inflation`、`scope_then_retract`、`unsupported_confounder`、`boilerplate_future`、阴性结果缺失），并命中 1 条“待核实项被写成事实”；
   - JSON/自评式输出 → 被拒绝（要求 natural text）。
2. **依赖与包**：纯标准库；仅文本文件；无凭据；可离线运行。
3. **规则层的边界**（写进 SKILL/taxonomy/checklist，未声称已用真实案例验证）：提纲“待核实”不写成缺陷；记录未报告因素不写；阴性结果不写成趋势；非随机/单中心/样本量/把握度保留；机制按记录力度；后续工作具体化；原稿未提的限定不加。

**尚未验证 / 限制**：

- 本题实际案例材料（C01–C03 的 `evidence.json`/`evidence.md`/`outline.md`）未随题包下发（题包只有 `input.json` 与公共说明），因此**没有在真实案例上起草过**，没有平台 R/V/S/T 分数或基础 Agent 对照；本作品只报告合成自检与规则设计。
- 来源状态由提纲文本线索（“待核实/是否/建议/记录确认”等）启发式判定；真实提纲若用其他标记体系（表格列、英文标签、上下标符号），需要 Agent 人工确认并在 `ledger.json` 中修正后再写。
- `draft_audit` 的数字核对是字符串匹配：记录用“23 %”而正文用“23%”可能误报；中文数字（三十）不计入；机制/因果力度仍需人工回读。
- 未验证超长讨论/超字数截断、平台 64 请求/900 秒/16384 token 预算下的实际起草表现。
- 未做：平台运行、提交、读取其他选手产物。
