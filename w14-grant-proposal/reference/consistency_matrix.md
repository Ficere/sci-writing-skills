# 目标—工作包—里程碑—指标 一致性与规划单位

工单（`case_brief.json`）给出的默认：目标数 `goals_count`（通常 3：G1/G2/G3）、
`planning_months`（通常 12）、`planning_unit_cap`（通常 100）、`risks_min`（≥3）、
`confirmations_min`（≥2）。这些值都由 `validate.py` 强制检查。

## 1. 一条链：目标 → 工作包 → 里程碑 → 指标

```
G1 ──> WP1（start_month..end_month, units） ──> M1（month, criterion） ──> I1（metric, target, window, planned）
G2 ──> WP2 ...
G3 ──> WP3 ...
```

- 每个目标至少有 1 个 WP、1 个 M、1 个 I；每个 WP 必须挂在存在的目标下，并且被该目标的
  `workpackages` 引用（双向一致，不能有“孤儿工作包”）。
- 每个 WP 的月份窗口在 `1..planning_months` 内且 `start_month ≤ end_month`；各 WP 月份窗口
  首尾衔接，总跨度为规划期。
- 全部 WP 的 `units` 之和 ≤ `planning_unit_cap`。`units` 是组织方的一致性练习单位，**不是货币、
  不是已获资金、不是真实预算**；正文不得把它写成经费金额。
- 里程碑 `month` 在规划期内，`criterion` 是可验收判据（给谁看、看到什么算完成）。
- 指标 `target` 必须含可检验的数值或比较式；`window` 给评估时点（在规划期内）；`status` 必须是
  `planned`（未来评估计划），不得写 `achieved` 或“保证达到/已实现”。

## 2. 与正文的对应

- 研究目标节：写出 G1/G2/G3 并标 `[@G1] [@G2] [@G3]`，说明递进关系。
- 研究内容节：逐个 WP 写任务、参数口径、对应 M/I，标 `[@WP1]` 等。
- 技术路线节：写步骤、判读条件、分支与风险触发（`[@R1]` 等）、排期与 units 合计。
- 研究基础与可行性节：可核验基础用 `[@EV-xxx]`；不可核验的列 `[@C1]`/`[@GAP1]`。
- 附录（`grant_draft_appendix.md`）自动生成矩阵、单位表、风险/确认/缺口表与来源清单；
  评审可据此逐条对照正文。

## 3. 检查清单（validate.py 已自动检查）

- [ ] `len(goals) == goals_count`，每个目标有陈述 + WP + M + I
- [ ] 所有引用 id 已定义；没有孤儿 WP；没有重复 id
- [ ] 月份在规划期内；`start ≤ end`
- [ ] units 之和 ≤ 上限；`planning_units.json` 记 `within_cap: true`
- [ ] 每个目标至少一条 `planned` 指标，target 可检验，window 在期内
- [ ] 风险 ≥3：每条有 trigger + alternative + severity
- [ ] 确认项 ≥2：含申请人前期成果/证据缺口 + 真实资助指南口径；owner 明确；status=open
- [ ] 缺口 ≥1，并在正文至少有一处 `[@GAPx]` 锚点
- [ ] `boundary_statement` 写入文首（assemble 自动插入）

## 4. 数字 vs 计划值

正文中的数字被 `validate.py` 分为两类来源：材料原文/工单数值（锚 `[@EV-xxx]`）与
`plan.json` 的计划值（units、月份、指标阈值，锚计划实体）。如果某个数字既不在材料里也不在
`plan.json` 里，会报 `E_UNSOURCED_NUMBER`——要么补来源，要么删掉并写入 `gaps`。
