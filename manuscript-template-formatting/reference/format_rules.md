# 模板规格与 `format_plan.json`

## 1. 规格从哪里来（`analyze_template.py`）

docx 模板（主路线）逐项抽取 `template_spec.json.items[]`：

| 类别 | 例 |
|---|---|
| 页面 | `page.size`（宽/高 cm、横纵）、`page.margins`（上下左右 cm）、`page.columns`（栏数/栏距）、`titlePg` |
| 样式 | `style.<styleId>.<attr>`：`font_ascii/font_eastasia/size_pt/bold/italic/color/align/line_spacing_multiple/space_before_pt/space_after_pt/first_line_indent_cm/hanging_indent_cm/keep_with_next/outline_level` |
| 角色 | `heading.level1..4.style`、`role.title/subtitle/reference/caption.style`（`role_styles` 给出 role→styleId） |
| 题注 | `caption.table.position`（above/below）、`caption.figure.position`、`caption.table/figure.style` |
| 表格 | `table.style`、`table.borders`（三线表判定：顶/底 single + 无竖线） |
| 页眉页脚 | `header.text`、`footer.text`、`footer.page_field`（PAGE 域） |
| 目录 | `toc.field`（模板有 TOC 域才要求输出有） |
| 字体 | `fonts_required` + `fonts_available`（环境检查，不判失败；缺字体如实报告） |

题注位置从模板自带的示例段落/表格/图片推断（`captions.*.samples`）；模板没有示例时用学术惯例
（表上、图下）并标 `inferred: true`，写入 `warnings`。

非 docx 模板（PDF/TXT/MD 规范）：正则抽取 `normalized`（字体/字号/行距/边距/栏数/纸张），
`items[].check="manual"`；`apply_template.py` 走 route B：在稿件自身基础上设置页面与 Normal
样式（只能应用抽到的规则），`uncertainties` 会标明 manual 项。

`work/template_model.txt` 是模板全文 dump（样式、示例段落、页眉页脚），建 `format_plan.json` 前先看它。

## 2. `format_plan.json`（`apply_template.py` 的唯一决策输入）

| 字段 | 说明 |
|---|---|
| `case_id` | 必须等于 `/input/case.json` 的 `case_id` |
| `output_name` | 输出文件名（默认 `manuscript_formatted.docx`） |
| `role_overrides` | `{"p0007": "heading:2", "p0012": "caption:table", "p0002": "subtitle"}`。覆盖自动角色识别；可选角色：`title`、`subtitle`、`heading:1..4`、`caption:table`、`caption:figure`、`caption:other`、`reference`、`toc`、`body`。先读 `work/manuscript_model.txt` 里每个段的 `role_guess` |
| `caption_positions` | `{"table":"above","figure":"below"}`；不写则用模板推断值（`inferred` 时尤其建议显式写） |
| `table_style` | 目标表格样式名或 styleId（如 `Table Grid`）；按名称/ID 解析；找不到则保留原表样式 |
| `three_line_table` | true=表顶/底 1.5pt、首行下 0.75pt、无竖线（模板表有边框时默认 true） |
| `allowed_edits` | **仅当题目明确允许的文本改动**：`[{paragraph_match, from, to, reason}]`；`check_fidelity.py` 会按同一语义计算期望文本，未在计划声明的改动会被判为内容缺失/多余。默认空 |
| `change_log` | 你的取舍说明（也会出现在 `change_log.json`） |
| `limitations` / `uncertainties` | 真实局限/待确认事项（进 `uncertainties.json`） |

## 3. 角色识别规则（自动，可覆盖）

- 段落样式名：`Heading N`/`标题 N` → `heading:N`；`Caption`/`题注` → `caption`（再按文本前缀判
  table/figure）；`Title`/`标题` → `title`；`Subtitle` → `subtitle`；`Reference/Bibliography/参考文献`
  → `reference`；`TOC` → `toc`；`Normal/Body Text` → `body`。
- 文本：`References/参考文献` 段落 → 一级标题并开启引用段（其后段为 `reference`）；
  `Figure/Fig./Table/图/表 + 编号` 开头 → `caption:figure|table`；短的 `1.2 Title` 编号段 →
  `heading:N`；`Abstract/Introduction/Methods/Results/Discussion/Conclusion/...` → `heading:1`；
  文档首段（非空、<300 字、无样式）→ `title`。
- 样式没配对或稿件用自定义样式名时，用 `role_overrides` 点名，别指望猜。

## 4. 应用规则（`apply_template.py`）

- **稿件文档为基底**：图片/公式/脚注/尾注/批注/超链接/书签/域/分节符等 content parts 原样保留。
- **导入模板格式**：styles（含 docDefaults，同名 styleId 用模板定义替换；稿件独有样式保留）、
  numbering（template abstractNum/num 以新 ID 追加并重映射样式中的 numId）、模板 body section
  的 `pgSz/pgMar/cols/titlePg/docGrid` 等、页眉页脚内容、TOC 域（插到第一个标题前），并设
  `settings.updateFields=true`。
- **角色→样式**：正文→`Normal`，标题→`Heading N`，题注→`Caption`（或模板专用表/图题注样式），
  标题页→`Title`/`Subtitle`，参考文献→`Reference`；目标样式不在模板里会告警（会退回 Normal）。
- **去掉直接排版**：段落级 spacing/ind/jc/outlineLvl/keepNext/tabs 等移除；run 级 rFonts/sz/szCs/
  color/highlight 等移除（保留 bold/italic/underline/上下标等语义强调）；标题/题注/参考文献段
  的 bold/italic 也由样式接管。表格单元格段落→Normal 且只移除字体/字号/颜色。
- **表格**：设模板表样式；三线表边框（见上）；首行单元格加下边框。
- **题注移动**：按 `caption_positions` 把紧邻表/图的题注移到正确一侧（表上/图下），
  在 `apply_report.json.captions_moved` 记录。
- **不改变内容**：文本不改（除 `allowed_edits`）；`check_fidelity.py` 会逐段/逐单元格核对。
