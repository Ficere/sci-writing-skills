---
name: academic-manuscript-template-formatting
description: 把一份真实学术稿件（DOCX）按目标模板改到可交付：先从模板文件实测格式规格（页面/边距/栏数、Normal/Heading/Title/Caption/Reference 样式、题注位置、三线表、页眉页脚、TOC 域、字体），再把规格应用到稿件上——样式绑定、去除直接排版、表格三线边框、表上图下题注、页眉页脚与 TOC——同时逐段逐单元格、逐部件核对内容零丢失，并交付可编辑成稿、格式规格核对清单、事实/来源映射、修改记录、渲染预览与 result.json。适用于「按这个期刊/学位论文模板排版」「套用模板格式、保持内容不变」「检查稿件与模板差异」「format/adapt a manuscript to a template without changing content」等请求；输出 manuscript_formatted.docx、format_spec.json、format_spec_checklist.md、fact_source_map.json、change_log.json、render_record.json、fidelity_report.json、conformance_report.json、result.json。
---

# 学术格式与模板适配：完成产物，也保留来源

把稿件按目标模板**排对**（页面、样式、标题层级、题注、表格、参考文献、页眉页脚、目录）且
**转得全**（正文、图片、公式、脚注、批注、超链接、域、书签一个不少），每个规格项都有实测值，
每个内容单元都能回查原稿段落。

## 何时使用

- 「按这个模板排版这篇稿子」「套用学位论文/投稿模板」「图注表注位置、三线表、页眉页码、目录」
- 「检查我的稿件和模板差在哪」「转换/套模板但内容不能丢」
- 输入：`/input/case.json`（`case_id`、`task_instruction`、`output_contract`）、`/input/task.md`、
  目标模板（.docx/.dotx，或 PDF/TXT 格式规范）、待排版稿件（.docx；非 docx 会提示并降级重建）、
  图片资源。
- 不适合：内容写作/改写、文献检索、科研绘图；不做正式案例的预制答案。

## 不可违反的规则

1. **先看真实模板与稿件**：读 `task.md`/`case.json` 全文、`template_model.txt`、
   `manuscript_model.txt`；模板里写明的规格才是要求，不靠经验猜（题面可能补充说明，如字体修订）。
2. **内容零改动**：除 `format_plan.json.allowed_edits` 明确声明（且任务允许）的文本改动外，
   段落/单元格文本、数字、引用、公式、图片、脚注、批注、超链接、书签、域一律不改不删不合并；
   `check_fidelity.py` 是硬门禁。
3. **模板样式接管**：角色映射到模板自己的样式（Normal/Heading N/Title/Subtitle/Caption/Reference）；
   去掉段落与 run 上的直接字体/字号/颜色/间距，让样式生效；表格单元格同样处理。
4. **模板示例不进成稿**：只导入模板的样式/编号/页面设置/页眉页脚/TOC 域，不复制模板示例正文。
5. **以稿件为基底**：保留所有 content parts（图片 rels、公式、脚注/尾注/批注、超链接、书签、域）；
   不要把模板当基底重建正文。
6. **题注位置与表格**：按模板（或 `caption_positions`）把表题注放表上、图题注放图下；表格套模板
   表样式并做三线边框（顶/底/首行下，无竖线）；不改单元格文本。
7. **页眉页脚/目录**：复制模板 body 节的页眉页脚（含 PAGE 域）；模板有 TOC 域时插到第一个标题前
   并设置 `updateFields`。
8. **失败就修，不改校验器**：`apply → fidelity → conformance → render → assemble` 逐步 PASS；
   不手改报告、不伪造结果。
9. **如实状态**：模板非 docx、缺字体、模板多节未复刻、渲染只有 HTML 等都在
   `partial_reasons`/`uncertainties.json` 说明；`status` 只用 `ok|partial|failed`。
10. **不预置答案、不提交**：3 个固定案例现场运行。

## 运行契约

| 项 | 约定 |
|---|---|
| Skill 目录 | `/skills/weekly-skill`（含 `SKILL.md`、`scripts/`、`reference/`、`templates/`、`examples/`） |
| 输入 | `/input/case.json`、`/input/task.md`、模板（docx 或 PDF/TXT 规范）、稿件（docx）、图片等 |
| 工作目录 | `/app/work`；输出 `/app/output` |
| 预算 | 64 次模型请求、900 秒、每次 16384 token；先保存可交付结果再迭代 |
| 资源限制 | 文本资源 ≤50 文件、单文件 ≤500KB、总计 ≤2MB、无符号链接；脚本需 `python-docx`（`probe_env.py` 探测；渲染优先 LibreOffice，其次 Pillow，其次 HTML） |
| 必交输出 | `manuscript_formatted.docx`（或 `plan.output_name`）+ `preview/`（PNG/PDF/HTML）+ `format_spec.json` + `format_spec_checklist.md` + `fact_source_map.json` + `change_log.json` + `render_record.json` + `fidelity_report.json` + `conformance_report.json` + `uncertainties.json` + `result.json` |
| result.json | **必含 `case_id` + `output_contract` 每个字段**，另含 `status`、`summary`、`artifacts`、`sources`、`conformance_counts`、`fidelity_ok`、`partial_reasons`、`run` |
| 状态 | `ok`（fidelity/conformance/render 全过，无缺字体或模板告警）｜`partial`（产物已出但见 `partial_reasons`）｜`failed`（应用/校验失败，组装拒绝） |

## 工作流（按顺序执行，命令可直接复制）

```bash
SKILL=/skills/weekly-skill; W=/app/work; O=/app/output; I=/input
mkdir -p "$W" "$O"
```

### Step 0 — 环境与输入侦察

```bash
python3 "$SKILL/scripts/probe_env.py" --work "$W"
python3 "$SKILL/scripts/discover_input.py" --input "$I" --work "$W"
```

- 完整读 `$I/task.md` 与 `$I/case.json`（`task_instruction`、`output_contract`、模板/字体/体裁说明）。
- `input_manifest.json.roles` 看文件角色；`output_contract` 给字段→产物 kind。
  若系统 `python3` 缺 `python-docx`，换用 `env_report.json.python_exe`（或按提示安装）。

### Step 1 — 模板规格

```bash
python3 "$SKILL/scripts/analyze_template.py" --work "$W" --file "$I/<template>.docx"
# PDF/TXT 规范同样用法
```

看输出：`PAGE`、`ROLE_STYLES`、`CAPTIONS`（位置/是否 inferred）、`TABLE_STYLE/BORDERS`、`HEADERS/FOOTERS`、
`TOC_FIELD`、`FONTS`、`items` 数量。`work/template_model.txt` 是模板全文 dump（示例段落/样式）。
**在 `template_spec.json` 里核对每一项是否符合 `task.md` 的说明**（例如字体修订、题注位置、页眉文字）；
若模板本身缺某一项而题面另有要求，记录到 `uncertainties`（校验器只按模板/题面实际抽取项判定）。

### Step 2 — 稿件模型

```bash
python3 "$SKILL/scripts/extract_manuscript.py" --input "$I" --work "$W" --file "$I/<manuscript>.docx"
```

读 `work/manuscript_model.txt`：段落 `role_guess`、样式、题注 kind、图片/公式/脚注/域计数。
记下需要覆盖的段 id（标题、副标题、自定义样式、非标准题注）。

### Step 3 — 写 `$W/format_plan.json`

从 `$SKILL/templates/format_plan.template.json` 复制填写（完整规则见 `$SKILL/reference/format_rules.md`）：

- `case_id`、`output_name`（默认 `manuscript_formatted.docx`）；
- `role_overrides`：自动识别不对的段落（如作者行→`subtitle`、自定义标题→`heading:2`、
  题注→`caption:table/figure`、文献→`reference`）；
- `caption_positions`：`{"table":"above","figure":"below"}`（模板有示例时以模板为准；`inferred` 时显式写）；
- `table_style`（如 `Table Grid`）、`three_line_table`；
- `allowed_edits`：**仅任务明确要求的文本改动**（`paragraph_match/from/to/reason`），否则为空；
- `change_log`（取舍与原因）、`limitations`、`uncertainties`。

### Step 4 — 应用模板

```bash
python3 "$SKILL/scripts/apply_template.py" --work "$W"
```

看 `RESULT: PASS`、`route`、`style_changes`、`direct_formatting_removed`、`tables`、`captions_moved`、
`toc_reinserted`、`WARN`。
- `route=manuscript-base-template-styles`：docx 模板导入成功。
- `WARN target style ... not defined in the template`：模板没有该角色样式 → 校验会显示问题；
  检查 `role_overrides` 或 `template_spec.json`。
- `WARN manuscript was not .docx`：原稿被文本重建（内容格式/部件丢失）→ 在 `limitations` 写明。

### Step 5 — 双门禁 + 渲染

```bash
python3 "$SKILL/scripts/check_fidelity.py" --work "$W"
python3 "$SKILL/scripts/check_conformance.py" --work "$W"
python3 "$SKILL/scripts/render_docx.py" --work "$W"
```

- `FIDELITY: PASS`：内容单元零丢失；失败看 `fidelity_report.json.failures`（missing/extra 样例），
  修 `format_plan.json`（allowed_edits）或应用逻辑后重跑 Step 4–5。
- `CONFORMANCE: PASS`：`counts.fail==0`；看 `work/format_spec_checklist.md` 每项期望/实测。
  常见修法见 `$SKILL/reference/fidelity_and_conformance.md`：
  - `style.*` fail → 模板样式未导入/被覆盖（检查 `apply_report.styles_imported`）；
  - `caption.*.position` fail → 题注识别或 `caption_positions`；
  - `role.*.style` n/a → 稿件无该角色属正常；
  - `direct_typography` fail → 有直接字体/字号/颜色残留；
  - `toc.field`/`update_fields` fail → 模板无 TOC 或插入失败。
- `RENDER: PASS route=...`：打开 `$W/preview/page-*.png`（或 PDF）检查：标题层级、页边距、题注位置、
  三线表、页眉页脚（Pillow 预览不画页眉页脚，属近似——以 conformance 的实测为准）、缺字/方框。
  溢出/缺字/分页异常回 Step 3 修后重跑。

### Step 6 — 组装交付

```bash
python3 "$SKILL/scripts/assemble_outputs.py" --input "$I" --work "$W" --output "$O"
```

必须 `RESULT: PASS status=ok|partial`（`partial` 时逐条说明 `partial_reasons`）。检查：

```bash
ls -l "$O" "$O/preview"
python3 -c "import json;d=json.load(open('$O/result.json'));print(d['status'], d['case_id'], d['conformance_counts'], d['fidelity_ok'])"
```

- `result.json`：含 `case_id`、全部 `output_contract` 字段、`status`、`artifacts`、`conformance_counts`、
  `fidelity_ok`、`partial_reasons`；
- `manuscript_formatted.docx` 可打开、可编辑、内容完整；`preview/` 有 PNG/PDF/HTML；
- `format_spec_checklist.md` 逐项 pass/fail/n-a/manual；`fact_source_map.json` 每个内容单元来源与状态；
  `change_log.json` 风格映射/直接格式剥离/题注移动/TOC/允许编辑；`render_record.json` sha256/路线/版本。
- 回复中说明：模板与稿件、conformance 计数、fidelity 结果、渲染路线、任何 partial 原因。

## 异常与降级

| 情况 | 处置 |
|---|---|
| 模板缺失/版本不明 | `analyze_template` 报错退出；在回复中说明无法核对模板，不伪造规格；若仅有题面文字规范，可用它做 `--file` 文本模板（manual 项需人工确认） |
| 模板非 docx（PDF/TXT） | 走 route B（稿件为基底 + 抽到的页面/Normal 规则）；`manual` 项列在 checklist 与 `uncertainties` |
| 稿件非 docx（PDF/TXT） | `extract_manuscript` 成块读取；`apply_template` 会重建 docx（内容丢失风险写入 `limitations`）；若可取得原 docx 请用原稿 |
| 字体缺失 | `fonts_available=false` 写入 `partial_reasons`/`uncertainties`；渲染看缺字；用模板/任务提供的字体或如实说明 |
| 样式冲突（稿件与模板同名样式） | 模板定义覆盖同名 styleId、保留稿件独有样式；`role_overrides` 点名；看 `apply_report.warnings` |
| 转换失败/部件丢失 | `check_fidelity` 会报 missing（段落/表格/图片/公式/脚注/批注/超链接/域）；修应用逻辑，不删文件 |
| 模板多节（封面+正文） | 只应用 body 节设置到稿件所有节；模板多节告警进 `uncertainties`；若任务要求封面节，在 `partial_reasons` 说明未复刻 |
| 题注识别错 | `role_overrides` 按段 id 指定 `caption:table/figure`；文本不以 `Table N`/`Figure N`/`表 N`/`图 N` 开头时默认不当题注 |
| 渲染不可用 | LibreOffice 缺失→Pillow 页面预览（近似，`render_report.note`）；Pillow 也无→HTML 文本预览且 `status=partial` |
| 无 `python-docx` | 按 `probe_env` 提示安装或换解释器；仍不可用就如实失败（不生成假 docx） |
| `output_contract` 字段未知 | `assemble_outputs` 生成 `contract_<field>.md` 并在 `result.json` 填该字段 |

## 文件分工

| 路径 | 作用 |
|---|---|
| `scripts/docxlib.py` | DOCX 读取（python-docx）：页面/样式/段落/表格/图片/公式/脚注/批注/域/超链接/书签、角色启发 |
| `scripts/probe_env.py` | 探测 Python、PDF 工具、`python-docx`/`Pillow`、LibreOffice、字体 |
| `scripts/discover_input.py` | `case_id`、`output_contract` 字段→kind、文件角色、task 线索 |
| `scripts/analyze_template.py` | 模板规格抽取（docx 主路线；PDF/TXT 文本规范回退）+ `template_model.txt` |
| `scripts/extract_manuscript.py` | 稿件模型 `manuscript_model.json`/`.txt` + `blocks.json`/`materials.txt` |
| `scripts/apply_template.py` | 导入模板样式/编号/页面/页眉页脚/TOC 到稿件；角色映射；剥离直接排版；三线表；题注移动；allowed_edits |
| `scripts/check_fidelity.py` | 内容保真门禁（段落/表格/对象/部件/字符） |
| `scripts/check_conformance.py` | 模板规格逐项实测门禁 + `format_spec_checklist.md` |
| `scripts/render_docx.py` | 渲染预览（LibreOffice→PDF→PNG / Pillow 页面预览 / HTML） |
| `scripts/assemble_outputs.py` | 组装成稿、规格清单、事实映射、变更记录、渲染记录、`result.json` |
| `scripts/skilllib.py` | 文本规范化、PDF 抽取、块锚定、JSON IO |
| `scripts/selfcheck.py` | 合成稿件+模板端到端 + 负例 + 文本模板回退自检 |
| `reference/*.md` | `format_rules.md`、`fidelity_and_conformance.md`、`guardrails.md`、`quality_checklist.md` |
| `templates/format_plan.template.json` | 计划模板 |
| `examples/` | 合成输入与示例输出（标注示例，非正式案例答案） |

## 本地自检

```bash
python3 "$SKILL/scripts/selfcheck.py" --work /tmp/fmt-selfcheck
```

合成模板（A4、2.5/2.5/3.0/2.5 cm 边距、Times New Roman 11pt、1.5 倍行距、Heading 1–3、Title/Subtitle/
Caption/Reference、页眉、PAGE 域页脚、三线表、表上图下题注、TOC 域）+ 合成稿件（直接格式、表下题注、
图上题注、公式、参考文献、允许编辑的 running title），跑通全链路并测负例（去掉 allowed_edits 保真失败、
改边距合规失败、合规失败时组装拒绝）与文本模板回退。预期 `RESULT: PASS (73 checks)`。

## 限制

- **模板复刻范围**：导入 styles/docDefaults/numbering/body 节页面设置/页眉页脚/TOC 域；模板的封面节、
  水印、自定义 XML、嵌入对象、宏不复制（记录在 `uncertainties`）。
- **PDF/TXT 模板**：只能应用正则抽到的少数规则，逐项核对待人工；不要把 manual 当 pass。
- **风格细节**：题注位置、参考文献样式依赖模板样式名称与文本前缀；特殊情况用 `role_overrides`。
- **渲染**：LibreOffice 缺失时 Pillow 页面预览是近似排版（不含页眉页脚/精确分页）；真实环境优先
  LibreOffice 路线。
- 3 个固定案例、基础 Agent 对照与评分由平台产生；本包只在合成案例上本地自检。
