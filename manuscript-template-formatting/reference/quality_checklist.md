# 交付质量清单（对照 rubric）

| 评分点 | 落点 | 判定 |
|---|---|---|
| 实际效果·完成度：真正按模板改到可交付 | `manuscript_formatted.docx` + `conformance_report.json`（pass/fail/n-a 逐项）+ `format_spec_checklist.md` | conformance ok；无 fail；manual 项写明 |
| 正确性：格式规格与内容同时正确 | `style.*`/`page.*`/`caption.*`/`table.*` 实测值；`fidelity_report.json` 全过 | 两者均 PASS |
| 完整性：模板检查项与原稿内容单元都覆盖 | `items` 全量检查 + fidelity 段落/表格/对象计数 | n/a 有说明，无遗漏 |
| 可核验性：他人可复现输入→成品并核对每一项 | `fact_source_map.json`（每单元来源段落 id/数字/状态）、`change_log.json`、`render_record.json`（sha256/版本）、`apply_report.json` 计数 | 四件齐备且互相印证 |
| 使用增益：同输入下比裸 Agent 少返工、可验证 | 抽取→计划→应用→保真→合规→渲染→组装一条链；`allowed_edits` 与 `role_overrides` 留痕；`selfcheck.py` 正负例 | 可复跑、错误可定位 |
| 创新增益：模板反推检查项、保真比对、样式绑定 | `analyze_template.py` 规格抽取（含题注位置/三线表/TOC/字体）；`check_fidelity.py` 多部件比对；样式/编号导入而不破坏 content parts；直接排版剥离 | 代码与报告可见 |
| 体验：可触发、易用、稳定、异常 | `SKILL.md` 触发词/Step 0–6；错误信息给修法；PDF/TXT 模板降级；无模板时诚实失败；文件名发现 | 异常表覆盖 |
| 生态：文档/复用/分享 | `templates/format_plan.template.json`、`reference/` 4 篇、`examples/`（合成输入/输出）、`selfcheck.py`、公开 GitHub 目录 | 文本资源 <50 文件/2MB |
| GitHub 链接 5 分 | `GITHUB_URL.txt` 指向公开仓库目录 + `SKILL.md` | 未登录 curl 200 |

**最终验收**：`selfcheck.py` → `RESULT: PASS`；真实案例上 `result.json.status ∈ {ok, partial}` 且
`conformance_counts.fail == 0`、`fidelity_ok == true`。
