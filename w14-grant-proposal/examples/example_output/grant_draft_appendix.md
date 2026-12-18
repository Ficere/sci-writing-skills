# 附录 — 要素对照与来源（SYN-W14-01）

> 本附录由 Skill 脚本从 `plan.json` 与 `evidence_map.json` 确定性生成，与正文章节一一对应；正文字段中的 `[@EV-xxx]` / `[@G1]` 等锚点即指向本附录与 `evidence_map.json`。

## A. 目标—工作包—里程碑—指标矩阵

| 目标 | 有边界的目标陈述 | 工作包 | 里程碑（判据） | 可检验指标（评估时点；planned） |
|---|---|---|---|---|
| G1 | 复核论文作者在 25 °C、2 A g−1 下果胶涂覆隔膜的关键结果，建立可复现基线。 | WP1 | M1 (第4月: 基线复核完成：涂层与对照保持率差值方向与论文作者一致，原始数据与批次记录归档。) | I1: 基线复核的 120 圈容量保持率差值（涂层−对照） ≥ 20 个百分点（论文作者报告 87.3% 对 61.2%） [第 4 个月，状态: planned] |
| G2 | 测量 0 °C 与 45 °C 下涂层隔膜与对照隔膜的保持率与阻抗差异，给出温度稳定性边界。 | WP2 | M2 (第8月: 完成 0 °C 与 45 °C 两组对照测试，温度边界表与阻抗数据可复核。) | I2: 0 °C 与 45 °C 下涂层减对照的 120 圈保持率差值及电荷转移电阻差值 两个温度下保持率差值 > 0 且每组有效电池 n = 5 [第 8 个月，状态: planned] |
| G3 | 将循环延长至 300 圈，检验形貌与阻抗优势是否维持，并形成边界结论。 | WP3 | M3 (第12月: 完成 300 圈循环与形貌、阻抗对照，交付数据表与边界结论。) | I3: 300 圈后涂层与对照的保持率比值及锌沉积形貌评分 保持率比值 ≥ 1.2 且形貌评分优于对照 [第 12 个月，状态: planned] |

## B. 规划单位分项与合计（非货币，纯一致性练习）

| 工作包 | 目标 | 月份窗口 | 规划单位 | 任务 |
|---|---|---|---|---|
| WP1 | G1 | 1–4 | 30 | 制备果胶涂覆隔膜（18 μm）与未涂覆对照，组装扣式电池，在 25 °C、2 A g−1 下循环 120 圈并记录保持率与阻抗。 |
| WP2 | G2 | 4–8 | 40 | 在 0 °C 与 45 °C 下各设涂层与对照两组、每组 n=5，循环 120 圈并测电荷转移电阻，形成温度边界表。 |
| WP3 | G3 | 8–12 | 20 | 将循环延长至 300 圈，采集锌负极形貌与阻抗，核对形貌优势是否维持。 |
| **合计** |  | ≤12 月 | **90 / 上限 100** |  |

规划单位口径：纯组织方方案一致性练习用的规划单位，非货币、非已获资金、非真实申报预算。

## C. 风险与备选方案

| ID | 风险 | 触发判据 | 备选/止损路径 | 等级 |
|---|---|---|---|---|
| R1 | 基线复核的保持率差值方向与论文作者相反 | WP1 的涂层减对照保持率差值 < 0 | 暂停 WP2，核查隔膜批次、浆料配比与电解液配制记录后重做一批 | high |
| R2 | 0 °C 或 45 °C 下有效电池数不足 | 任一温度点有效电池数 < n = 5 | 先补样至 n = 5 再继续该温度点，必要时把 WP2 延长 1 个月 | medium |
| R3 | 循环测试设备排队导致关键节点延期 | 任一工作包关键节点延期超过 1 个月 | 压缩 WP3 的形貌表征批次，优先保证循环与阻抗数据 | medium |
| R4 | 电池拆解时电解液暴露或样品污染 | 拆解样品出现异常变色或污染 | 按实验室 SOP 隔离该批次并重做拆解，必要时请安全负责人确认 | high |

## D. 人工确认项（未经确认前不作事实使用）

| ID | 要确认什么 | 为什么/不确认的影响 | 谁确认 | 状态 |
|---|---|---|---|---|
| C1 | 申请人是否拥有自有的前期实验数据以及扣式电池制备与循环测试条件（本 case 未提供任何证明）？ | 工单声明未提供申请人自有前期成果与资源证明；若没有，研究基础一节不能引用为已完成工作。 | 申请人/项目负责人 | open |
| C2 | 本次申报所依据的真实资助机构指南、经费口径与评审要求是什么？ | 工单明确 organizer-workorder 不是真实资助政策；预算与考核口径须按真实指南复核。 | 科研处/资助机构 | open |
| C3 | 电池拆解与电解液操作是否需要额外的安全审批或专家确认？ | 涉及电解液暴露与样品污染风险，须按所在单位安全制度确认后再执行。 | 实验室安全负责人 | open |

## E. 材料缺口与边界

| ID | 缺口 | 当前处理 | 影响 |
|---|---|---|---|
| GAP1 | 申请人自有前期成果、设备与资源可用性证明缺失（未随 case 提供） | 正文以拟开展措辞描述，研究基础仅引用论文作者已公开结果并明确归属；相关表述列入确认项 C1。 | 若 C1 确认无前期基础，研究基础一节需改写为纯可行性论证。 |
| GAP2 | 真实资助机构指南与政策口径缺失（organizer-workorder 不是真实政策） | 预算与考核口径待确认项 C2 确认后再映射；正文不使用具体资助金额或政策条款。 | 规划单位仅作一致性练习，不等于真实申报预算。 |
| GAP3 | 论文作者未报告 120 圈以上长循环、0 °C 与 45 °C 数据及循环后涂层化学组成 | 作为科学问题与研究目标 G2、G3 的拟开展工作，不预测结果；正文不写未报道的数据。 | 若后续文献已有报道，需在立项依据中补充并更新边界。 |

## F. 来源清单（正文引用的 EV 证据卡；quote 为材料原文片段）

| EV | 来源文件 | 定位 | 原文引文 |
|---|---|---|---|
| EV-004 | paper_excerpt.md | paper_excerpt.md#p3 | In this work we coated a commercial glass-fiber separator with a pectin-derived layer with a nominal thickness of 18 μm and assembled CR2032 coin cells with zin… |
| EV-005 | paper_excerpt.md | paper_excerpt.md#p4 | Cells using the pectin-coated separator retained 87.3% of their initial capacity after 120 cycles, compared with 61.2% for the uncoated control (n = 5, p < 0.01… |
| EV-006 | paper_excerpt.md | paper_excerpt.md#p5 | Post-mortem SEM images showed a denser and more uniform zinc deposit on the anode cycled with the coated separator. By contrast, the control anode exhibited iso… |
| EV-007 | paper_excerpt.md | paper_excerpt.md#p6 | The coating was tested only at 25 °C and at a current density of 2 A g−1. Long-term cycling beyond 120 cycles and behavior at 0 °C or 45 °C were not evaluated i… |
| EV-008 | paper_excerpt.md | paper_excerpt.md#p7 | These results suggest that pectin-derived coatings are a low-cost route to more stable zinc anodes. However, the underlying mechanism connecting the pectin laye… |

## G. 材料清单（输入）

| 文件 | 类型 | 字节 | 抽取字符 | 后端 |
|---|---|---|---|---|
| paper_excerpt.md | md | 2402 | 2389 | text |
