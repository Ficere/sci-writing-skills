# SUBMISSION — 科研写作｜专业领域中英术语库建设

## 好任务

**面向的场景**：科研写作/翻译/编辑需要一套可靠、可回查的中英专业术语表，并希望能持续补充、核验和维护。典型输入是：申报的领域与子方向、概念范围、数量目标、来源索引（真实文献/标准的有限摘录与来源卡）、网络条件；维护任务另给旧表和变更请求。期望产出是：稳定 ID 的中英术语表、待补证表、逐条原文证据（文献标识 + 逐字短引文 + 具体位置 + 实际阅读范围）、来源清单、版本变化记录与运行日志。

**为什么值得做**：术语错误（把“孔径分布”写成 pore volume distribution、把 2–50 nm 写成 μm、把“孔容”当孔隙率）会直接传播到论文和翻译里；而“只有关键词、没有定义原文”的条目最容易被写成看似确定的结论。本 Skill 把“候选 → 原文证据 → 中英对应与边界 → 待补证/收录 → 合并与版本留痕”固化成可重复、可校验的流程，让 Agent 每次都能交付可回查的术语表，而不是凭记忆列词。

**明确不处理**：不做领域综述或机理推断；不联网检索（离线任务）；不把关键词命中当定义；不为了达到数量目标编造术语或引文；不交付 xlsx/png/pdf 等二进制；`status=collected` 只表示整理者收录，不代替第三方学术评审。

**本作品冻结的申报领域**：材料科学 · 多孔材料的气体吸附与孔结构表征（范围：孔尺度与孔径分布、孔容与表面积、吸附表征曲线）。公开建表任务见 `cases/C02/`；最终积累成果见 `library/`。

## 好作品

**入口** `SKILL.md`（frontmatter 含 `name`/`description`）：写明不变量、输入/输出契约、变更 ops、Step 0–7 工作流、运行/降级与常见坑；照做即可复跑。配套 `reference/output_contract.md`（字段级契约与示例）、`reference/quality_checklist.md`（按评分维度的自检项）。

**脚本与资源的分工**（只用 Python 3 标准库，离线可跑）：

| 文件 | 作用 |
|---|---|
| `scripts/termlib.py` | 共享核心：读写、规范化、交叉引用校验、审计规则、变更引擎（before/after 留痕）、summary 生成 |
| `scripts/probe_env.py` | Step 0：Python/文件数/包大小/依赖探测 |
| `scripts/read_case.py` | Step 1：解析 `input.json` 与相对路径、列出材料缺口、生成来源卡阅读版 |
| `scripts/mine_candidates.py` | Step 2：从来源摘录挖候选（中英对照行/定义句/关键词线索），只作线索 |
| `scripts/audit_library.py` | Step 5：规则审计（重复、错配、单位、缺证据、重复来源、引文校验），产出 JSON/MD 报告 |
| `scripts/maintain_library.py` | Step 6：执行 `fix-plan.json` / `change-requests.json` 的 ops，写新版本与 `changes.json`/`run-log.json` |
| `scripts/finalize.py` | Step 7：六份文件门禁校验，PASS/FAIL，生成 `summary.md` |
| `scripts/selfcheck.py` | 合成自检（无案例答案）：build→校验→篡改检出→审计→变更引擎→确定性→summary |

**主要步骤/判断规则**：来源固定为 `source_id / excerpt_id / locator` 的逐字短摘录 → 候选只作线索 → 逐条核对概念/中英/边界/证据类型（`definition`/`bilingual_mapping`/`term_usage`）→ 同义异形（BET 限定词、旧译、缩写、单复数）合并为别名、相近但不同所指不合并 → 只有关键词/未读/冲突的条目进 `pending` 并写原因 → 审计只列问题，修订写成带 reason 的 ops → 新版本目录输出、旧版本保留、旧 ID 去向写入 `merged_from` 与 `changes.json` → 门禁 PASS 才交付。证据逐字一致由校验器强制；阅读范围（摘要/条款/未读）如实记录。

**复用**：脚本与领域内容完全分离；换领域/子方向只替换 `input.json`（`domain/subfield/scope/target`）、`sources.json` 与来源卡，重做 Step 1–4。公开任务、来源卡、旧表审计、六项维护请求都在 `cases/` 中留档；`library/` 含最终表、全量 `changes.json`（34 条）与 `raw/` 原始快照（旧表 v0.9.0 备份、候选挖掘结果）。

**成果规模**：最终 v1.1.0：收录 8 条、待补证 2 条、来源 7 个（20 条原文摘录）、证据 18 条（definition 3 / bilingual_mapping 4 / term_usage 11）、变更 34 条、运行记录 3 条。

## 好效果

**实际做过的验证（本地、真实执行；未提交平台、未在隐藏案例上运行）**：

1. **合成自检**：`python3 scripts/selfcheck.py --work /tmp/termlib-selfcheck` → 全部断言通过，末尾输出
   `SELFCHECK PASS (synthetic, no case answers)`。覆盖：候选挖掘（2 条中英对照）、build 契约校验（2 收录 + 1 待补证）、改一个词的引文被拒绝、审计标出 `duplicate_term / mapping_suspect / unit_suspect`、4 个变更 op（合并术语、改字段、加别名、合并来源入口）后 evidence 正确重指、连续运行结果一致（确定性）、`finalize.py` 输出 `PASS`。
2. **C02 建表（冻结公开任务）**：材料为 7 个真实文献/标准的 20 条摘要/条款短摘录（IUPAC 2015、ISO 9277、Zelenka 等综述、GB/T 19587-2017、GB/T 21650.1/.2/.3）。产出 6 条收录（比表面积、总孔容、孔径分布、吸附等温线、介孔、微孔）+ 2 条待补证（等量吸附热、BJH 法），`changes.json` 为空；实跑 `finalize.py --target 6 --version 1.0.0` → `PASS`（6/6，无校验错误/告警）。
3. **C01 旧表审计**：对自备旧表 v0.9.0（7 行，情景模拟材料，不作为最终成果）运行 `audit_library.py`：报告 **6 error / 5 warning / 3 info**，检出重复词形 `BET比表面积`、孔径分布英文错配、`2–50 μm` 单位错误、两条无证据、`keyword_only` 与重复来源入口；按 `fix-plan.json` 的 7 组请求（18 个 op）修订为 v1.0.0，复审 **0 error**（剩余 4 warning：同论文双入口的 S-01/S-01B 各报 1 条、2 个 pending 无使用边界；3 条 info：3 条术语仅有 term_usage 证据，留待后续补定义性原文）。
4. **C03 维护**：在 v1.0.0 上执行 6 项公开变更请求（孔容对应、重复词形、同论文双入口、孔宽边界、尝试新增“回滞环”、未取得全文的影响），输出 v1.1.0：8 收录 + 2 待补证、34 条变更；`S-01B` 并入 `S-01`、证据重指；`回滞环` 比对后并入 `吸附滞后环` 别名而非独立建条；“未取得全文”写进对应 `access_note` 与 `run-log.limitations`。`finalize.py --target 7 --version 1.1.0` → `PASS`。
5. **证据完整性**：校验器对每条 evidence 的 `quote` 与来源 `excerpt` 做逐字相等检查；`read_case.py --render-cards` 生成与 `sources.json` 一一对应的来源卡；bundle 内只含文本文件。

**尚未验证 / 限制**：

- 未在平台运行时（官方 DSH + 平台隐藏/公开复跑）实际执行；未得到任何平台分数；没有基础 Agent 的同输入对照，因此**不声称质量/效率增益**，只报告上述实际检查。
- 来源全文未取得：IUPAC 2015、ISO 9277、Zelenka 2023 只读摘要；GB/T 19587 只读第 1、3 章预览；GB/T 21650.2 只读引言与 13.1；GB/T 21650.3 只读标准简介。未引用未读的正文条款；`definition` 是编者归纳而非引文。
- 域内只覆盖多孔材料气体吸附/孔结构表征；未做联网检索与外部数据库查重；未运行“随机生成文字逐字相同”的对比（本任务只要求结构与证据可复查）。
- 审计规则为机械启发式：可发现重复/错配/单位/缺证据，但不能替代领域专家对概念边界的核验。
- 未包含 50 条以上的领域词表扩展；本作品以公开任务目标范围为准（6→8 条收录，2 条待补证）。
