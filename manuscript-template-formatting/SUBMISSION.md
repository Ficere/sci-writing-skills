# SUBMISSION — 学术格式与模板适配：完成产物，也保留来源

## 好任务

**真实问题**：真实投稿/学位论文排版不是“改几处看得见的格式”。模板里的要求分散在 styles.xml、
document.xml 的 sectPr、页眉页脚、表格边框与题注示例里（栏数、页边距、字号、行距、标题层级、
题注位置、参考文献样式、导出字体……）；稿件则带着自己的样式、直接排版、图表、公式、脚注、批注、
域和超链接。现有 Agent 的典型失败：凭经验猜“A4 宋体小四 1.5 倍”；只改正文不改样式/层级；
用模板重建文档导致图片、脚注、批注、超链接丢失；题注位置/三线表/页眉页码/TOC 不生效；
改完说不清“哪些内容单元来自原稿哪一段”。

**为什么值得做**：把稿件按模板改到可交付，必须同时满足四点——**认得准**（规格从模板文件实测）、
**排得对**（样式绑定而不是直接排版）、**转得全**（content parts 零丢失）、**交得出**（可打开可编辑、
有渲染预览、每项规格可核对、每个单元可回查）。本题还特别提示字体修订（使用提供的 Liberation
Serif）与“正式测试案例由平台提供”，所以 Skill 必须现场读模板/稿件、跑出结果，不能预置答案。

**边界**：不做内容写作/改写、文献检索、科研绘图；不替用户决定“要不要改内容”（只有任务明确允许的
`allowed_edits` 才动文本，且留痕）。模板非 docx、缺字体、封面节未复刻等如实写入
`uncertainties.json`/`partial_reasons`。

## 好作品

**入口**：`SKILL.md`（合法 `name`/`description` frontmatter、触发条件、运行契约、Step 0–6、
异常与降级、限制）。

**文件清单**（约 24 个文本文件，约 0.55 MB，无二进制/符号链接）：

| 目录 | 内容 |
|---|---|
| `SKILL.md` | 主流程、规则、运行契约、异常表、限制 |
| `scripts/docxlib.py` | DOCX 读取：页面/样式/段落/表格/图片/公式/脚注/批注/域/超链接/书签 + 角色启发 |
| `scripts/probe_env.py` | 探测 Python、PDF 工具、`python-docx`/`Pillow`、LibreOffice、字体 |
| `scripts/discover_input.py` | `case_id`、`output_contract` 字段→kind、文件角色、task 线索 |
| `scripts/analyze_template.py` | 模板规格抽取（页面/样式/角色/题注位置/三线表/页眉页脚/TOC/字体）+ `template_model.txt` |
| `scripts/extract_manuscript.py` | 稿件模型（`p0001…`/`t01`、计数、角色猜测）+ `blocks.json`/`materials.txt` |
| `scripts/apply_template.py` | 稿件为基底：导入模板 styles/docDefaults/numbering/页面/页眉页脚/TOC；角色映射；剥离直接排版；三线表；题注移动；allowed_edits |
| `scripts/check_fidelity.py` | 内容保真门禁（段落 multiset、表格、图片/公式/脚注/批注/书签/超链接/域、部件、字符） |
| `scripts/check_conformance.py` | 模板规格逐项实测门禁 + `format_spec_checklist.md` |
| `scripts/render_docx.py` | 渲染预览（LibreOffice→PDF→PNG / Pillow 页面预览 / HTML） |
| `scripts/assemble_outputs.py` | 组装成稿、规格清单、事实/来源映射、变更记录、渲染记录、`result.json` |
| `scripts/selfcheck.py` | 合成模板+稿件端到端 + 负例 + 文本模板回退自检 |
| `reference/*.md` | `format_rules.md`、`fidelity_and_conformance.md`、`guardrails.md`、`quality_checklist.md` |
| `templates/format_plan.template.json` | 计划模板 |
| `examples/` | 合成输入与示例输出（标注示例，非正式案例答案） |

**关键设计（逐条对照评分点）**：

- **认得准**：`analyze_template.py` 从 styles.xml/document.xml/sectPr/header/footer 实测出
  `items[]`（页面、边距、栏、每角色样式属性、题注位置/样式、表样式/三线边框、页眉页脚文本、
  PAGE 域、TOC 域、字体可用性）；题注位置从模板示例推断（无示例则惯例并标 `inferred`）；
  非 docx 模板做正则抽取并标 `manual`，不假装已核对。
- **排得对**：角色→模板自身样式（Normal/Heading N/Title/Subtitle/Caption/Reference），兼容
  自定义样式名与 `role_overrides`；剥离段落/run 直接排版让样式生效；标题/题注/参考文献的
  bold/italic 交给样式，正文保留语义强调；表格套模板表样式 + 三线边框；表上图下题注自动移动；
  页眉页脚（含 PAGE 域）复制；模板 TOC 域插到首个标题前并 `updateFields`。
- **转得全**：**稿件文档为基底**（不是模板为基底），图片 rels、公式、脚注/尾注、批注、超链接、
  书签、域、分节内容全部原样保留；只导入模板的格式化部件（styles/docDefaults/numbering 新 ID
  重映射/页面设置/页眉页脚/TOC）。`check_fidelity.py` 逐段逐单元格、逐部件核对，声明外的任何
  文本改动都会失败。
- **交得出**：`check_conformance.py` 逐项实测（容差 0.05cm/0.02pt），生成 `format_spec_checklist.md`
  （期望/实测/状态/证据定位/备注）；`render_docx.py` 出 PNG/PDF/HTML 预览；`render_record.json`
  记 `manuscript_sha256`、模板 sha、渲染路线、conformance/fidelity 状态与版本。
- **可核验**：`fact_source_map.json` 给每个内容单元 `unit_id`（原段落 `pNNNN`/单元格 `t01:r0c0`）、
  原文、数字列表、角色、状态（unchanged / edited_by_allowed_edit）、是否在成稿中；
  `change_log.json` 记录样式映射、剥离计数、表格/题注/TOC/编辑动作；`apply_report.json` 带逐项计数。
- **可靠降级**：缺模板/缺 `python-docx`/模板非 docx/稿件非 docx/缺字体/模板多节/渲染不可用均有
  明确处理与 `partial_reasons`/`uncertainties`；组装在 fidelity/conformance 未过时拒绝并写
  `status=failed`。

**最小调用示例**（合成，非正式案例）：

```bash
SKILL=/skills/weekly-skill; W=/app/work; O=/app/output; I=/input
mkdir -p "$W" "$O"
python3 "$SKILL/scripts/probe_env.py" --work "$W"
python3 "$SKILL/scripts/discover_input.py" --input "$I" --work "$W"
python3 "$SKILL/scripts/analyze_template.py" --work "$W" --file "$I/template.docx"
python3 "$SKILL/scripts/extract_manuscript.py" --input "$I" --work "$W" --file "$I/manuscript.docx"
# 读 template_model.txt / manuscript_model.txt / task.md → 写 work/format_plan.json
python3 "$SKILL/scripts/apply_template.py" --work "$W"
python3 "$SKILL/scripts/check_fidelity.py" --work "$W"
python3 "$SKILL/scripts/check_conformance.py" --work "$W"
python3 "$SKILL/scripts/render_docx.py" --work "$W"
python3 "$SKILL/scripts/assemble_outputs.py" --input "$I" --work "$W" --output "$O"
```

复现：`python3 scripts/selfcheck.py --work /tmp/fmt-selfcheck`。

## 好效果

**本地真实执行证据（合成自备模板/稿件，不涉及任何隐藏/正式案例）**：

1. `python3 scripts/selfcheck.py --work /tmp/fmt-selfcheck` → **`RESULT: PASS (73 checks)`**（macOS，
   Python 3.12 + python-docx + Pillow；无 LibreOffice，走 Pillow 页面预览）：
   - 模板抽取：A4、边距 2.5/2.5/3.0/2.5 cm、Normal/Heading1-3/Title/Subtitle/Caption/Reference
     样式、表题注 above/图题注 below、TableGrid 表样式+三线边框、页眉 “Journal of Synthetic Studies”、
     页脚 PAGE 域、TOC 域、Times New Roman 字体可用性，共 **≥20 项规格**；模板示例正文进入
     `template_model.txt`（不会进成稿）；
   - 稿件抽取：21 段（`p0001…`）、1 表、1 图、1 个 OMML 公式、参考文献 2 段、角色猜测正确；
   - 应用：导入模板样式（`styles_imported ≥10`）、`role_overrides` 生效（作者行→Subtitle）、
     剥离直接排版（14 号 Arial 红字等 → `direct_formatting_removed ≥3`）、表 1 题注移动到表上、
     图 1 题注移动到图下（`captions_moved ≥2`）、TOC 域重插（1）、`updateFields=true`、
     三线表边框、页眉页脚复制；
   - 保真：段落/表格单元格/图片/公式/参考段/字符数全部一致（`FIDELITY: PASS`），声明外的
     allowed edit 在期望文本中按同一语义计算（running title → “... at bench scale”）；
   - 合规：**79 项 pass、0 fail、2 n/a**（`page.margins`、`page.size`、`style.Normal.line_spacing`、
     `style.Normal.first_line_indent`、`style.Heading1.size`、`caption.table.position`(above)、
     `caption.figure.position`(below)、`caption.table.style`、`table.borders`、`header.text`、
     `footer.page_field`、`toc.field`、`update_fields`、`direct_typography`(0) 全部 pass）；
   - 渲染：`route=pillow-page-preview`，2 页 PNG（1071×1515）可查看；人工核对预览：标题居中加粗、
     标题层级大小、1.5 倍行距、首行缩进、三线表、表上图下题注、参考文献悬挂缩进 — 与模板规格一致；
   - 组装：`status=ok`；`result.json` 含 `case_id=SYNTH-FMT-01` 与全部契约字段
     （deliverable/preserved_facts/evidence_map/change_log/format_spec/render）；
     `fact_source_map.json` 覆盖全部单元、`units_missing_in_output=0`、`units_edited=1`；
     9 个输出文件齐备；
   - 负例：去掉 `allowed_edits` → 保真 FAIL（missing paragraph，因为输出确实被编辑了）；把成稿上边距
     改成 4.0cm → 合规 FAIL（`page.margins` fail）；合规报告失败时组装拒绝并写 `status=failed`；
   - 回退：文本模板（`format_template.txt`）→ `route=text`、应用走 `manuscript-base-text-spec`、
     保真仍 PASS。
2. **期间修复的真实问题**（已纳入自检断言）：样式类型字符串解析（`PARAGRAPH (1)`）导致角色
   样式表为空；模板表样式名/ID 未解析导致 `table.style` 不匹配（`Table Grid` vs `TableGrid`）；
   页眉页脚 PAGE 域误读 sectPr 改为读取 header/footer 部件；模板 TOC 前导标题被复制导致保真
   “extra” → 只复制 TOC 域段；预览字体误选无拉丁字形的字体 → 字体优先级白名单；预览标题不
   加粗/不大 → 预览模型未带 styles；预览表格画成网格 → 按三线表边界只画横线。
3. **确定性**：同输入同计划重复运行结构一致（时间戳除外）；脚本无随机。

**尚未验证 / 限制（如实说明）**：

- 未在平台 3 个固定隐藏案例上运行，**没有平台分数**；本报告不含任何 benchmark 分数；
- 未做本地“基础 Agent vs Skill Agent”对照实验——该对照由平台在固定案例 × 3 次重复上产生；
- 本地无 LibreOffice：`soffice --headless` 转 PDF/PNG 的真实渲染路线未在本机实测，只验证了
  Pillow 页面预览（近似：不画页眉页脚、分页非精确）；脚本对 LibreOffice 失败会回退并记录实际
  路线与限制；
- 模板复刻范围：styles/docDefaults/numbering/body 节页面设置/页眉页脚/TOC 域；模板封面节、水印、
  自定义 XML、嵌入对象、宏、页眉图片不复制（页眉含 r:id 图片时告警）；
- 模板题注位置依赖示例或惯例；模板无示例时标 `inferred`，可被 `caption_positions` 覆盖；
- 非 docx 模板/稿件为降级路线（文本规范 manual、重建 docx 有损），已在文档与状态中写明；
- 本地 PDF 模板抽取只测了内置回退；真实环境优先 `pdftotext`/PyMuPDF；
- 隐藏案例输入 schema 未知（可能包含不同于合成样例的契约字段/模板结构），由 Agent 读真实
  `task.md`/`case.json`/模板/稿件后写 `format_plan.json`，脚本负责应用与校验。
