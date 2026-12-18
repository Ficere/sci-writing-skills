# 证据强度分级（确定性规则）

`grade_evidence.py` 用 `strength_rationale` 的事实字段算分，**不靠模型自由判断**；`claims.json`
的 `strength` 必须与算出的等级一致（不一致报 `strength_mismatch`，并给建议值）。评分规则：

```
score = design(high=3, moderate=2, low=1, unclear=0)
      + replication(replicated=2, partial=1, single=0, unknown=0)
      + consistency(consistent=2, mostly_consistent=1, mixed=0, unknown=0)
      + sample(adequate=1, small=0, unknown=0)
      - (1 if limitations 条数 >= 2 else 0)        # 最低 0 分

strong: score >= 6 ; moderate: 3..5 ; weak: 1..2 ; insufficient: 0
```

## 字段口径

| 字段 | 取值 | 含义 |
|---|---|---|
| `design_grade` | `high` | 随机对照试验（RCT）、系统综述/meta 分析 |
| | `moderate` | 前瞻性队列、对照实验室研究、设计良好的观察性研究 |
| | `low` | 病例报告/系列、横断面调查、小样本无对照、仅预印本 |
| | `unclear` | 未说明设计或无法判断 |
| `replication` | `replicated` | 独立重复/多中心/多研究一致 |
| | `partial` | 部分重复或不同人群/指标上重复 |
| | `single` | 单个研究/单次分析 |
| | `unknown` | 未说明 |
| `consistency` | `consistent` / `mostly_consistent` / `mixed` / `unknown` | 与该论断相关的证据是否一致（含与其它来源的冲突） |
| `sample` | `adequate` / `small` / `unknown` | 相对于论断的样本是否充分 |
| `design_note` | 字符串 | 具体设计/样本/来源事实（给复核者看） |
| `limitations` | 字符串数组 | ≥1 条具体局限（≥8 字符）；≥2 条扣 1 分；泛泛而谈会被判太短 |

## 例子

| 论断 | design | replication | consistency | sample | limitations | 分数 | 等级 |
|---|---|---|---|---|---|---|---|
| RCT 主要终点，120 人，3 中心 | high | single | consistent | adequate | 1 条 | 6 | strong |
| 前瞻队列 2,400 人，观察性关联 | moderate | single | consistent | adequate | 1 条 | 5 | moderate |
| 亚组分析，3% 非显著，underpowered | moderate | single | mixed | small | 2 条 | 1 | weak |
| 18 例病例系列，单中心 | low | single | mixed | small | 1 条 | 1 | weak |
| 无任何来源支持（儿童/死亡率） | unclear | unknown | unknown | unknown | 1 条 | 0 | insufficient |

## 与措辞对应（见 `precision_rules.md`）

- **strong**：`shows / demonstrates / reduced / increased`（有对照与统计）；避免 `may/might`。
- **moderate**：`suggests / indicates / is associated with / consistent with`；观察性设计不写因果。
- **weak**：`preliminary / may / could / a small case series reported`；必须带具体 caveat。
- **insufficient**：不进正文；在 `claims.json` 记 `status=unsupported`、`evidence_gap`、`in_draft=false`，
  并在 draft 的 Limitations/Discussion 里说明“证据不足/未研究”而不下结论。

## CLI

```bash
python3 scripts/grade_evidence.py --work "$W"    # 打印每条论断的 given vs suggested 与分项
```
`check_claims.py` 会自动调用同一函数；单独运行用于调试/给用户展示分级依据。
