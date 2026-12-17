# 术语表审计报告

- 库标识：`porous-gas-adsorption-terms` · 版本：`0.9.0`
- 审计对象：/Users/dp/Coding/Arena/batch/harbor_sweep/challenge-4ca18f1d/outputs/cases/C01/legacy
- 统计：error 6 / warning 5 / info 3

## 问题清单

### error（6）

| code | target | message | suggestion |
|---|---|---|---|
| duplicate_term | T-POR-001B | zh 'BET比表面积' is a near-duplicate of T-POR-001 ('比表面积') | merge the variants into one entry and keep the other form as an alias |
| duplicate_term | T-POR-001B | en 'BET specific surface area' is a near-duplicate of T-POR-001 ('specific surface area') | merge the variants into one entry and keep the other form as an alias |
| mapping_suspect | T-POR-003 | zh '孔径分布' should map to an English form containing ['size distribution', 'pore size'], got 'pore volume distribution' | verify the canonical English term against a bilingual source |
| no_evidence | T-POR-004 | no evidence attached | attach verbatim excerpts with source+locator, or move to pending with a reason |
| no_evidence | T-POR-006 | no evidence attached | attach verbatim excerpts with source+locator, or move to pending with a reason |
| unit_suspect | T-POR-005 | pore-size thresholds use μm where nm is expected (2 nm / 50 nm) | check the threshold unit against the standard source |

### warning（5）

| code | target | message | suggestion |
|---|---|---|---|
| duplicate_source | S-01B | same work as S-01 (key='doi:10.1515/pac-2014-1117') | merge the two entry points into one source_id with alt_urls and re-point evidence |
| duplicate_source | S-01B | same work as S-01 (key='physisorption of gases, with special reference to the evaluation of surface area and pore size distribution') | merge the two entry points into one source_id with alt_urls and re-point evidence |
| keyword_only | T-POR-001B | all evidence is term_usage and the term itself is not in the quoted text | find a definition or bilingual-mapping excerpt; otherwise pending |
| missing_boundary | P-POR-001 | usage_boundary is empty | state when the term applies and when it must not be used |
| missing_boundary | P-POR-002 | usage_boundary is empty | state when the term applies and when it must not be used |

### info（3）

| code | target | message | suggestion |
|---|---|---|---|
| no_definition_evidence | T-POR-001B | only term_usage excerpts; no definition/bilingual mapping evidence | add a definition or standard term entry if available |
| no_definition_evidence | T-POR-002 | only term_usage excerpts; no definition/bilingual mapping evidence | add a definition or standard term entry if available |
| no_definition_evidence | T-POR-003 | only term_usage excerpts; no definition/bilingual mapping evidence | add a definition or standard term entry if available |

## 判定

- 审计只依据输入文件中的表、证据与来源卡做规则检查；各项修订须逐条给出依据并写入 changes.json。
- 不能因为规则未报错就视为学术核验通过。
