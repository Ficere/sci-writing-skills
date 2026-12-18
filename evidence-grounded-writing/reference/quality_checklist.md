# 交付质量清单（对照 rubric）

| 评分点 | 落点 | 判定 |
|---|---|---|
| 实际效果·完成度：论断清单—证据表—成稿三段交付 | `claims.json` + `evidence_table.*` + `draft.md` + `evidence_map.json` | `check_claims` + `validate_draft` PASS |
| 正确性：引用真实存在、真的支持该论断、著录准确 | `evidence[].quote` 逐字校验 + `block` 存在 + `references.json` 元数据核对 | 无 `evidence_quote_not_found`；引用编号一致；metadata 完整或标注 incomplete |
| 完整性：论断、来源、强度标注、不确定性四要素齐备 | 每条 claim 的 `strength` + `strength_rationale` + `caveat` + `status`；`uncertainties.json` | 强度与 grade 一致；weak/insufficient 有 caveat；unsupported 不进 draft |
| 可核验性：论断编号、原文摘录、定位、强度理由可独立复核 | `evidence_map.json`（claim→sentence→locator→quote）、`preserved_facts.json`（数字→claim→quote）、`change_log.json` | `run_report.md` 汇总；他人可按 block id 回原文 |
| 使用增益：同条件下减少回原文核对/补引用/改写过度推断 | `check_claims`/`validate_draft`/`language_audit` 自动抓住引文不符、漏引、过度断言、数字无源；`grade_evidence` 统一强度口径 | 正负例自检（55 项） |
| 创新增益：论断切分、来源匹配、强度判定、不确定性控制 | 逐字引文 + block 锚定；确定性分级；措辞-强度-设计耦合检查；数字溯源；冲突登记 | 代码与报告可见 |
| 体验：触发、易用、稳定、异常 | `SKILL.md` 触发词与 Step 0–6；错误信息带修法（相近 block、建议强度）；PDF/DOCX 多路线；材料不足/仅有摘要/冲突/无源均有说明 | 异常表覆盖 |
| 生态：文档/复用/分享 | `templates/claims.template.json`、`templates/draft.template.md`、`reference/` 4 篇、`examples/`（合成输入/输出）、`selfcheck.py`、公开 GitHub 目录 | 文本资源 <50 文件/2MB |
| GitHub 链接 5 分 | `GITHUB_URL.txt` 指向公开仓库目录 + `SKILL.md` | 未登录 curl 200 |
