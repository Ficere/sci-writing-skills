# 防误判 / 防编造护栏

## 模板与规格

1. **规格从模板实测**：不凭经验假设“A4、宋体小四、1.5 倍行距”。`analyze_template.py` 读 styles.xml/
   document.xml 得出 `items`；模板没有的事项（如参考文献样式）不要凭空加要求。
2. **模板不是文档**：模板自带的示例标题/正文/参考文献/表格不能出现在成稿里。`apply_template.py`
   只取模板的样式、编号、页面设置、页眉页脚、TOC 域，不复制示例 body 内容。
3. **文本模板（PDF/TXT）**：只能抽到显式写出的规则；抽不到的写 manual/uncertainties，不假装已核对。
4. **字体**：模板要求的字体未安装（`fonts_available=false`）如实写进 `uncertainties`/`partial_reasons`，
   不替换后声称一致；渲染图里缺字/方框要检查并说明。

## 内容

5. **内容单元不动**：除计划声明的 `allowed_edits`，任何段落/表格单元格文本不得改动、删除、合并、
   改写、图片化；公式/脚注/尾注/批注/修订/域/书签/超链接/图片必须保留（`check_fidelity.py` 硬门禁）。
6. **允许的编辑要留痕**：`allowed_edits` 写 `paragraph_match/from/to/reason`（来自任务要求），
   `fact_source_map.json` 标 `edited_by_allowed_edit`，`change_log.json` 记录动作。
7. **数字/术语/引用不新造**：`fact_source_map.json` 为每个内容单元保留原文、数字列表、来源段落 id；
   不添加原文没有的数字、结论、文献。
8. **表格**：不改单元格文本，只改表格样式/边框；表注位置按模板；合并单元格/跨行不拆。
9. **题注识别**：只有以 `Figure/Fig./Table/Scheme/图/表/附图 + 编号` 开头的段才当题注；不确定时用
   `role_overrides` 显式指定，而不是把正文段当题注移动。

## 可靠性与状态

10. **不改校验器/报告**：`fidelity_report.json`、`conformance_report.json`、`apply_report.json` 由脚本
    生成；失败就修 `format_plan.json`/输入/代码逻辑后重跑。
11. **状态诚实**：`status=ok` 需 fidelity+conformance+render 全通过且无缺字体/模板告警；
    否则 `partial` 并在 `partial_reasons` 列出；组装拒绝时为 `failed`。
12. **多节模板**：模板 cover 节与 body 节不同，本 Skill 把 body 节设置应用到稿件所有节（覆盖
   稿件自身节设置）并移除段落级分节符；这是 `change_log` 记录的取舍，若任务要求保留封面节，
    在 `uncertainties` 写明未实现/需人工处理。
13. **重复运行**：同输入同计划输出结构一致（时间戳除外）；每次重跑前可清空 `work/preview`。
14. **不提交、不编分数**：`examples/` 只是合成样例；`result.json` 只写本次运行事实。
