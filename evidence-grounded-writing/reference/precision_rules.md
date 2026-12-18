# 精确表达与不确定性规则

## 1. 措辞强度 ↔ 证据强度（`language_audit.py` 自动检查）

| 规则 | 触发 | 级别 | 修法 |
|---|---|---|---|
| R1 OVERCLAIM | strength `weak/insufficient` + 强词（proves/demonstrates/establishes/causal/always/证明/必然/确凿…） | ERROR | 换成 `suggests / is consistent with / may`；或补足证据提高等级 |
| R2 UNDERCLAIM | strength `strong` + 只有限定词（may/might/suggests/可能/提示…）且无强词 | warning | 直接陈述发现：`shows / demonstrates` |
| R3 CAUSAL | 因果词（causes/leads to/results in/drives/induces/导致/引起…）但非 strong+高设计，或观察性设计 | ERROR（weak/insufficient）或 warning（moderate） | 改 `is associated with / is consistent with` 或明确写成假设 |
| R4 SCOPE | weak/insufficient 但无 `caveat` | warning | 写清样本/设计/人群/重复性限制 |
| R5 CONTRADICTION | evidence 含 `contradicts` 但句子/caveat 不提冲突 | warning | 在句子里承认冲突并加 `conflicts[]` 条目 |

## 2. 不确定性表达

- 相关性不写因果：观察性研究用 `associated with / correlated with / linked to`；机制未验证写
  `remains unclear / was not tested`。
- 单篇/小样本不写共识：`a single trial / a small case series`；不写 `studies consistently show`（除非多来源一致）。
- 冲突要显式：`however, a small case series reported no benefit`；`conflicts[]` 记录来源与处理。
- 不隐藏阴性结果：`no significant difference / no benefit` 照实写。
- 限定语要与强度匹配：weak 用 `may/preliminary/underpowered`；strong 不要过度 hedge。
- 中文同样适用：`提示/可能/相关` vs `证明/证实/必然/导致`。

## 3. 数字与条件

- 数字、单位、时间窗（12 weeks）、剂量、样本量、置信区间/显著性：逐字来自源材料；
  `check_claims.py` 与 `validate_draft.py` 会检查数字是否出现在所引来源。
- 不写“约/可能”来掩盖来源没有的数值；不给来源没有的因果/适用人群。
- 人类/动物/体外研究限定人群与场景（如 “in older adults”）。

## 4. 引用

- 每个有证据的论断句都必须带 `[n]`（编号见 `reference_map.json`）；标记集合=该论断的证据来源集合。
- 引用要挂在真正支持该句的来源上（`check_claims.py` 逐字校验 quote 在 `block` 中）。
- 不能引用未提供的文献；不能把二级引用当原始证据。
- 参考文献由 `references.json` 生成；缺失字段标 `needs_manual_check` 并在 `uncertainties` 写明。
