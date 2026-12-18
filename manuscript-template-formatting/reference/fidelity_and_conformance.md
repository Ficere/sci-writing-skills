# 保真与合规：两个硬门禁

## 1. `check_fidelity.py` — 内容单元不能丢（40 分“内容正确/完整”）

比较 `manuscript_model.json`（原稿）与 `formatted.docx`（成稿）：

| 检查 | 说明 |
|---|---|
| 段落文本 multiset | 原稿每个非空段落必须在成稿出现同样次数；模板示例文本不得混入；TOC 域段落不计；`allowed_edits` 按声明变换后再比 |
| 表格 | 表数量、每表行×列、所有单元格文本 multiset 一致 |
| 结构计数 | 正文内图片数、公式数（OMML）、脚注/尾注/批注引用数、书签数、超链接数、域段数、节数 |
| 部件 | footnotes/endnotes/comments 文本计数、media 文件数（成稿可多出模板页眉图片，不可少） |
| 总量 | 文本总字符数（允许 edits 引起的 ±1%） |

失败输出 `fidelity_report.json.failures` 含样例（missing/extra 前两条）。常见原因：
- 把模板当基底重建导致图片/脚注/批注丢失（本 Skill 用稿为基底避免）；
- 模板示例段落残留（extra）；
- 应用了计划外的文本修改/替换（missing）；
- 表格题注重排后文本被截断（cells 不变，但段落需检查）。

修复：改 `apply_template.py` 逻辑或 `format_plan.json`（`allowed_edits` 必须有 `reason`），重跑
`apply → fidelity → conformance → render → assemble`。**不要改 `fidelity_report.json` 让它通过**。

## 2. `check_conformance.py` — 逐项对照模板规格

对 `template_spec.json.items[]` 逐项测量：

- `page.size / page.margins / page.columns`：输出 sectPr 实测 vs 模板（容差 0.05cm）。
- `style.<sid>.<attr>`：输出 styles 中该 style 的定义值 vs 模板；属性缺失判 fail。
- `heading.levelN.style` / `role.*.style`：样式存在且被使用；稿件没有该角色时判 `not_applicable`
  并说明（不是 pass）。
- `caption.*.position`：按成稿 body 顺序找表/图相邻题注（表：题注紧邻；图：含 drawing 的段落相邻）；
  全部相符才 pass；没有题注对象则 n/a。`caption.*.style`：该类题注段使用的 styleId 全部等于期望。
- `table.style / table.borders`：全部表格的 tblStyle 与三线边框（top/bottom single、insideV nil）。
- `header.text / footer.text / footer.page_field`：页眉页脚实测文本包含期望文本；footer XML 有 PAGE 域。
- `toc.field` + `update_fields`：成稿有 TOC 域且 settings 有 updateFields。
- `direct_typography`（隐含）：除 TOC 域段外，任何 run 带直接字体/字号/颜色 → fail（模板样式应接管）。
- `manual`（文本模板抽取项）/`not_verifiable`：如实列出，需人工核对，不计 fail 但写入 checklist。

`ok = fail==0 且 (pass>0 或 manual>0)`。输出 `conformance_report.json` + `format_spec_checklist.md`
（每项：期望/实测/状态/证据定位/备注）。

常见 fail 与修法：
- `style.Heading1.size` 不一致 → 模板 style 未导入/被同名稿件样式覆盖（检查 `styles_imported`）。
- `role.reference.style` n/a → 稿件没有参考文献段（正常）；如果稿件有但没映射，加 `role_overrides`。
- `caption.table.position` 期望 above 实际 below → `caption_positions` 或检查题注文本是否以
  `Table N`/`图 N` 开头（否则识别不到 caption）。
- `table.borders` fail → `three_line_table` 为 false 或模板无表格边框样本且未显式开启。
- `header.text` fail → 模板页眉为空或复制失败；看 `apply_report.warnings`。
- `toc.field` fail → 模板无 TOC；或稿件有 TOC 但模板没有（本 Skill 只在模板有 TOC 时加入）。
- `direct_typography` fail → 残留直接格式（如模板 TOC 段有直接格式会被排除；检查是否在复制段落
  后被其他步骤加回）。

## 3. 顺序

```bash
python3 scripts/apply_template.py --work "$W"
python3 scripts/check_fidelity.py --work "$W"
python3 scripts/check_conformance.py --work "$W"
python3 scripts/render_docx.py --work "$W"
python3 scripts/assemble_outputs.py --input "$I" --work "$W" --output "$O"
```

任何一步 `FAIL` 都不进下一步；`assemble_outputs.py` 也会在 fidelity/conformance 未过时拒绝组装并写
`result.json.status=failed`。`partial` 仅用于：渲染只有 HTML/无图、模板非 docx、缺字体、模板多节
告警等——都写进 `partial_reasons` 与 `uncertainties.json`。
