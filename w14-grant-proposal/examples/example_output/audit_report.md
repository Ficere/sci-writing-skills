# Audit report — SYN-W14-01

- status: **PASS** (violations 0, warnings 3)
- 七节正文: 2176 汉字 (目标 [1600, 2600])
- 段落 7，有锚点 7；claims 27；EV 卡 5/8
- 目标 3 / 工作包 3 / 里程碑 3 / 指标 3 / 风险 4 / 确认项 3 / 缺口 3
- 规划单位合计 90 / 上限 100；规划期 12 月

## 1. 七要素覆盖 (paragraph→element→evidence)

| section | title | CJK | paragraphs | anchored |
|---|---|---:|---:|---:|
| background | 立项依据 | 305 | 1 | 1 |
| question | 科学问题 | 286 | 1 | 1 |
| goals | 研究目标 | 256 | 1 | 1 |
| content | 研究内容 | 306 | 1 | 1 |
| innovation | 创新点 | 291 | 1 | 1 |
| route | 技术路线 | 342 | 1 | 1 |
| foundation | 研究基础与可行性 | 390 | 1 | 1 |

## 2. 目标—工作包—里程碑—指标矩阵 (from plan.json)

| Goal | Work package | months | units | Milestone | Indicator |
|---|---|---|---:|---|---|
| G1: 复核论文作者在 25 °C、2 A g−1 下果胶涂覆隔膜的关键结果，建立可复现 | WP1 (1–4月, 30u) | | | M1@M4 | I1: 基线复核的 120 圈容量保持率差值（涂层−对照） ≥ 20 个百分点（论文作者报告 87.3% 对 61.2%） (第 4 个月) |
| G2: 测量 0 °C 与 45 °C 下涂层隔膜与对照隔膜的保持率与阻抗差异，给出温度 | WP2 (4–8月, 40u) | | | M2@M8 | I2: 0 °C 与 45 °C 下涂层减对照的 120 圈保持率差值及电荷转移电阻差值 两个温度下保持率差值 > 0 且每组有效电池 n = 5 (第 8 个月) |
| G3: 将循环延长至 300 圈，检验形貌与阻抗优势是否维持，并形成边界结论。 | WP3 (8–12月, 20u) | | | M3@M12 | I3: 300 圈后涂层与对照的保持率比值及锌沉积形貌评分 保持率比值 ≥ 1.2 且形貌评分优于对照 (第 12 个月) |

## 3. 规划单位与时间

| WP | goal | months | units | task |
|---|---|---|---:|---|
| WP1 | G1 | 1–4 | 30 | 制备果胶涂覆隔膜（18 μm）与未涂覆对照，组装扣式电池，在 25 °C、2 A g−1 下循环 1 |
| WP2 | G2 | 4–8 | 40 | 在 0 °C 与 45 °C 下各设涂层与对照两组、每组 n=5，循环 120 圈并测电荷转移电阻， |
| WP3 | G3 | 8–12 | 20 | 将循环延长至 300 圈，采集锌负极形貌与阻抗，核对形貌优势是否维持。 |
| **合计** | | ≤12月 | **90/100** | |

## 4. 风险 / 人工确认 / 材料缺口

| type | id | content | trigger/why | alternative/owner | severity/status |
|---|---|---|---|---|---|
| risk | R1 | 基线复核的保持率差值方向与论文作者相反 | WP1 的涂层减对照保持率差值 < 0 | 暂停 WP2，核查隔膜批次、浆料配比与电解液配制记录后重做一批 | high |
| risk | R2 | 0 °C 或 45 °C 下有效电池数不足 | 任一温度点有效电池数 < n = 5 | 先补样至 n = 5 再继续该温度点，必要时把 WP2 延长 1 个月 | medium |
| risk | R3 | 循环测试设备排队导致关键节点延期 | 任一工作包关键节点延期超过 1 个月 | 压缩 WP3 的形貌表征批次，优先保证循环与阻抗数据 | medium |
| risk | R4 | 电池拆解时电解液暴露或样品污染 | 拆解样品出现异常变色或污染 | 按实验室 SOP 隔离该批次并重做拆解，必要时请安全负责人确认 | high |
| confirm | C1 | 申请人是否拥有自有的前期实验数据以及扣式电池制备与循环测试条件（本 case 未 | 工单声明未提供申请人自有前期成果与资源证明；若没有，研究基础 | 申请人/项目负责人 | open |
| confirm | C2 | 本次申报所依据的真实资助机构指南、经费口径与评审要求是什么？ | 工单明确 organizer-workorder 不是真实资 | 科研处/资助机构 | open |
| confirm | C3 | 电池拆解与电解液操作是否需要额外的安全审批或专家确认？ | 涉及电解液暴露与样品污染风险，须按所在单位安全制度确认后再执 | 实验室安全负责人 | open |
| gap | GAP1 | 申请人自有前期成果、设备与资源可用性证明缺失（未随 case 提供） | 正文以拟开展措辞描述，研究基础仅引用论文作者已公开结果并明确 | | |
| gap | GAP2 | 真实资助机构指南与政策口径缺失（organizer-workorder 不是真实 | 预算与考核口径待确认项 C2 确认后再映射；正文不使用具体资 | | |
| gap | GAP3 | 论文作者未报告 120 圈以上长循环、0 °C 与 45 °C 数据及循环后涂层 | 作为科学问题与研究目标 G2、G3 的拟开展工作，不预测结果 | | |

## 5. 检查项

| check | ok | detail |
|---|---|---|
| C01_seven_sections_present | PASS | found 7/7 sections |
| C08_no_banned_overclaim | PASS | 0 hits |
| C09_applicant_ownership_guard | PASS | 0 hits |
| C02_draft_length | PASS | 2176 CJK chars, target 1600-2600 |
| C03_numbers_traceable | PASS | 0 unsourced numbers |
| C04_quotes_verbatim | PASS | 0 bad / 5 used cards |

## 7. Warnings (quality hints)

- **W_NUMBER_NOT_IN_CITED** @ draft: 3 个数字在材料中出现但不在所引 EV 卡里: content¶P1 ['142', '68'] ev=['EV-004']; innovation¶P1 ['90'] ev=['EV-008', 'EV-007']
- **W_BOUNDARY_ABSENT** @ plan.boundary_statement: boundary_statement 未出现在草稿中；assemble.py 会自动把它作为文首材料边界说明加入。
- **W_PLAN_ENTITIES_UNREFERENCED** @ draft: 以下计划实体未在正文被锚点引用（建议在对应节写 [@id]）: M3

## 8. 统计

```json
{
 "total_cjk": 2176,
 "draft_char_range": [
  1600,
  2600
 ],
 "paragraphs": 7,
 "anchored_paragraphs": 7,
 "claims": 27,
 "evidence_cards_used": 5,
 "evidence_cards_total": 8,
 "goals": 3,
 "workpackages": 3,
 "milestones": 3,
 "indicators": 3,
 "risks": 4,
 "confirmations": 3,
 "gaps": 3,
 "units_sum": 90.0,
 "units_cap": 100,
 "planning_months": 12
}
```
