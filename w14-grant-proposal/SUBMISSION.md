# SUBMISSION — 基金申请书七要素草稿 Skill（Writing 14 / challenge-d403dce6）

作品：**grant-proposal-seven-elements**（`SKILL.md` + `scripts/` + `reference/` + `templates/` + `examples/`）
公开链接：https://github.com/Ficere/sci-writing-skills/tree/main/w14-grant-proposal

## 好任务

**面向什么任务**：给定一篇源论文/前期材料与一份组织方写作工单（七要素、正文字数区间、规划期 12 个月、
规划单位上限 100、必须含"至少 3 项风险及备选""至少 2 项人工确认（申请人证据 + 真实资助要求）"），
产出一份**可直接放进申请书的七要素章节稿**，同时交清三件事：每个论断的来源、目标—内容—路线—指标
的逐条对应、以及材料没有提供的内容（申请人自有前期成果、真实资助指南、资源证明）被明确标为缺口。

**典型输入**：`/input/case.json`（含 `output_contract` 与 `organizer_workorder`）、`/input/task.md`、
材料（论文 PDF/MD、数据等）。
**期望产出**：`grant_draft.md`（可编辑七要素正文）+ 证据映射 + 一致性矩阵/规划单位/风险/确认/缺口 +
`result.json`（含 `case_id` 与合同字段）。
**明确不处理**：不联网补写或引用真实基金政策（只按 `organizer-workorder` 口径）；不替申请人编造前期
成果、设备、伦理审批；不写成综述/论文；不做没有材料依据的"首创""国际领先"式断言；不做真实资助决定。

**为什么值得做**：基金申请初稿最常被评审挑的四类毛病恰好是 AI 最容易犯的——立项依据写成口号、
创新点靠无法核验的修饰、目标三个而路线两条指标另说一套、引用的数字和前期成果查不到。本作品把这
四条变成硬门禁（七要素、证据锚点、矩阵一致性、数字溯源），并且把"没有提供的内容"编成程序一等公民
（gaps + confirmations + 文首边界说明），因此产出的是可送审/可继续编辑的初稿，不是写作建议。

## 好作品

**分工**：
- `SKILL.md`：触发条件、5 条不变量、运行契约、Step 0–7 可复制命令、错误码修法表、异常处理表。
- `scripts/`：`probe_env.py`（环境/PDF 后端）、`read_case.py`（契约归一 + 材料抽取 + 多后端 PDF）、
  `pdf_text.py`（无依赖 PDF 回退）、`evidence.py`（逐字引文证据卡 + 定位符 + 数字索引 + digest）、
  `validate.py`（硬门禁 + `evidence_map.json` + `audit_report.md`）、`assemble.py`（12 个交付物 +
  `result.json` + 组装门禁）、`selfcheck.py`（合成样例全流程 + 13 个负例）。全部 Python 标准库。
- `reference/`：七要素写法指南、一致性矩阵规则、证据与三级对应、质量自检清单、输入契约。
- `templates/`：`draft_skeleton.md`、`plan.template.json`、`result.template.json`。
- `examples/synthetic_case/`：自造论文（果胶隔膜涂层，明确标注 synthetic），含 7 节草稿模板与
  `plan.json`；`examples/example_output/` 为自检产物并标明是示例。

**主要步骤与判断规则**：读 case/工单 → 抽材料 → 建证据卡（`EV-001…`，逐字引文 + `文件#段号`）→
Agent 写 `plan.json`（3 目标各绑 WP/M/I、units 合计 90/100、风险 4、确认 3、缺口 3）与
`grant_draft.md`（每段锚 `[@EV-xxx]` / `[@G1]` / `[@WP1]` / `[@R1]` / `[@C1]` / `[@GAP1]`）→
`validate.py` 到 PASS → `assemble.py`。关键判断规则：非引号内禁用"首次/国际领先/填补空白"等绝对化
修饰；工单未提供申请人前期成果时，任何"申请人/本团队/我们已完成/已发表…"直接报
`E_APPLICANT_OWNERSHIP`；所有指标必须 `status=planned` 且 `target` 含数值/比较式；风险必须有
可观察 `trigger` 与 `alternative`；引文必须逐字是材料子串（`E_QUOTE_NOT_IN_SOURCE`）。

**如何调用与复用**：对新案例只需 `/input` 换材料，Step 0–6 命令原样执行；若隐藏 case 的字段名不同，
`case_brief.json` 是唯一事实源，按其值手工修正即可；`evidence.py` 支持 `materials_extra/*.txt`
接入 harness PDF/OCR 工具的文本。脚本无案例硬编码、无预置答案；`output_contract` 字段自动映射，
未知字段可在 `work/attachments.json` 覆盖。

## 好效果

**实际做过的验证（全部可复跑）**：`python3 scripts/selfcheck.py --work <work>` → `RESULT: PASS (48/48 checks)`。
在自造合成案例（不是隐藏/正式案例）上真实跑了 `probe_env → read_case → evidence → validate → assemble`：

- 七节正文 2176 汉字（工单 1600–2600），7/7 段落有锚点，引用 5 张 EV 卡，27 条句级 claims；
- 证据卡 8 张全部逐字回查材料通过；数字检查 0 个无来源；`plan.json` 3 目标 / 3 WP / 3 里程碑 /
  3 指标 / 4 风险 / 3 确认 / 3 缺口，units 合计 90 ≤ 100；
- 12 个交付物非空；`result.json` 含 `case_id` 与其余 4 个合同字段（合同共 5 键）；`evidence_map.json` 的
  paragraphs 与 claims 对齐；`preserved_facts.json` 3 组数字事实 + 29 个术语；
- **13 个负例**逐个确认报出预期错误码：编造数字 99.9→`E_UNSOURCED_NUMBER`、缺节、国际领先→
  `E_OVERCLAIM`、无锚点段、未定义锚点、units 超上限、引文被改→`E_QUOTE_NOT_IN_SOURCE`、
  删掉申请人确认项→`E_CONF_APPLICANT`、"申请人已完成…"→`E_APPLICANT_OWNERSHIP`、删缺口、
  指标 `achieved`、风险删备选、目标少一个；
- 确定性：同输入重跑 `evidence_cards.json` 与 `validation.json` 完全一致；`assemble.py` 拒绝
  验证后被改动的草稿（stale validation）。
- 内置 PDF 回退用最小 FlateDecode PDF 实测可抽出文本（`backend=builtin-fallback`）。

**仍会失败/有限制**：隐藏 3 个正式案例的字段名、材料形态、工单措辞未见过，解析靠 `read_case.py`
容错 + 人工核对 `case_brief.json`；科学正确性不由数字检查保证（只保证数字在材料/计划里出现且
引文逐字可回溯）；中文 CID PDF 的内置回退可能抽不出，需要 harness PDF/OCR 工具。
**没有做过的验证**：未在平台隐藏案例上运行，未做基础 Agent vs Skill Agent 的对照打分——这部分由
平台在固定案例 × 3 次重复上产生。本文件不含任何平台分数；`examples/example_output/` 是合成示例，
不是预置答案。
