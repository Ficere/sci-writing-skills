# 模板规格核对清单（format spec checklist）

- 模板：`template.docx`（route=docx）；输出：`formatted.docx`
- 结果：**PASS** — 计数 {"pass": 80, "not_applicable": 2}
- 环境：必需字体可用性 {"Courier": true, "Times New Roman": true}

| 规格项 | 期望 | 实测 | 状态 | 证据定位 | 备注 |
|---|---|---|---|---|---|
| `page.size` | {"width_cm": 21.001, "height_cm": 29.7, "orientation": "portrait"} | {"width_cm": 21.001, "height_cm": 29.7, "orientation": "portrait"} | ✅ pass | sectPr/pgSz |  |
| `page.margins` | {"top_cm": 2.499, "bottom_cm": 2.499, "left_cm": 3.0, "right_cm": 2.499} | {"top_cm": 2.499, "bottom_cm": 2.499, "left_cm": 3.0, "right_cm": 2.499} | ✅ pass | sectPr/pgMar |  |
| `page.columns` | {"columns": 1, "space_cm": 1.27} | {"columns": 1, "space_cm": 1.27} | ✅ pass | sectPr/cols |  |
| `style.Normal.font` | Times New Roman | Times New Roman | ✅ pass | styles.xml:Normal/font_ascii |  |
| `style.Normal.font_eastasia` | Times New Roman | Times New Roman | ✅ pass | styles.xml:Normal/font_eastasia |  |
| `style.Normal.size` | 11.0 | 11.0 | ✅ pass | styles.xml:Normal/size_pt |  |
| `style.Normal.line_spacing` | 1.5 | 1.5 | ✅ pass | styles.xml:Normal/line_spacing_multiple |  |
| `style.Normal.space_after` | 6.0 | 6.0 | ✅ pass | styles.xml:Normal/space_after_pt |  |
| `style.Normal.first_line_indent` | 0.741 | 0.741 | ✅ pass | styles.xml:Normal/first_line_indent_cm |  |
| `style.Heading1.font` | Times New Roman | Times New Roman | ✅ pass | styles.xml:Heading1/font_ascii |  |
| `style.Heading1.size` | 16.0 | 16.0 | ✅ pass | styles.xml:Heading1/size_pt |  |
| `style.Heading1.bold` | true | true | ✅ pass | styles.xml:Heading1/bold |  |
| `style.Heading1.italic` | false | false | ✅ pass | styles.xml:Heading1/italic |  |
| `style.Heading1.color` | 000000 | 000000 | ✅ pass | styles.xml:Heading1/color |  |
| `style.Heading1.space_before` | 12.0 | 12.0 | ✅ pass | styles.xml:Heading1/space_before_pt |  |
| `style.Heading1.space_after` | 6.0 | 6.0 | ✅ pass | styles.xml:Heading1/space_after_pt |  |
| `style.Heading1.keep_with_next` | true | true | ✅ pass | styles.xml:Heading1/keep_with_next |  |
| `style.Heading1.outline_level` | 1 | 1 | ✅ pass | styles.xml:Heading1/outline_level |  |
| `heading.level1.style` | Heading1 | {"style": "Heading1", "exists": true, "used": 5} | ✅ pass | styles.xml:Heading1 |  |
| `style.Heading2.font` | Times New Roman | Times New Roman | ✅ pass | styles.xml:Heading2/font_ascii |  |
| `style.Heading2.size` | 14.0 | 14.0 | ✅ pass | styles.xml:Heading2/size_pt |  |
| `style.Heading2.bold` | true | true | ✅ pass | styles.xml:Heading2/bold |  |
| `style.Heading2.italic` | false | false | ✅ pass | styles.xml:Heading2/italic |  |
| `style.Heading2.color` | 000000 | 000000 | ✅ pass | styles.xml:Heading2/color |  |
| `style.Heading2.space_before` | 10.0 | 10.0 | ✅ pass | styles.xml:Heading2/space_before_pt |  |
| `style.Heading2.space_after` | 0.0 | 0.0 | ✅ pass | styles.xml:Heading2/space_after_pt |  |
| `style.Heading2.keep_with_next` | true | true | ✅ pass | styles.xml:Heading2/keep_with_next |  |
| `style.Heading2.outline_level` | 2 | 2 | ✅ pass | styles.xml:Heading2/outline_level |  |
| `heading.level2.style` | Heading2 | {"style": "Heading2", "exists": true, "used": 1} | ✅ pass | styles.xml:Heading2 |  |
| `style.Heading3.font` | Times New Roman | Times New Roman | ✅ pass | styles.xml:Heading3/font_ascii |  |
| `style.Heading3.size` | 12.0 | 12.0 | ✅ pass | styles.xml:Heading3/size_pt |  |
| `style.Heading3.bold` | true | true | ✅ pass | styles.xml:Heading3/bold |  |
| `style.Heading3.color` | 000000 | 000000 | ✅ pass | styles.xml:Heading3/color |  |
| `style.Heading3.space_before` | 10.0 | 10.0 | ✅ pass | styles.xml:Heading3/space_before_pt |  |
| `style.Heading3.space_after` | 0.0 | 0.0 | ✅ pass | styles.xml:Heading3/space_after_pt |  |
| `style.Heading3.keep_with_next` | true | true | ✅ pass | styles.xml:Heading3/keep_with_next |  |
| `style.Heading3.outline_level` | 3 | 3 | ✅ pass | styles.xml:Heading3/outline_level |  |
| `heading.level3.style` | Heading3 | {"style": "Heading3", "exists": true, "used": 0} | — n/a | styles.xml:Heading3 | style exists but the manuscript has no paragraph of this role |
| `style.Heading4.bold` | true | true | ✅ pass | styles.xml:Heading4/bold |  |
| `style.Heading4.italic` | true | true | ✅ pass | styles.xml:Heading4/italic |  |
| `style.Heading4.color` | 4F81BD | 4F81BD | ✅ pass | styles.xml:Heading4/color |  |
| `style.Heading4.space_before` | 10.0 | 10.0 | ✅ pass | styles.xml:Heading4/space_before_pt |  |
| `style.Heading4.space_after` | 0.0 | 0.0 | ✅ pass | styles.xml:Heading4/space_after_pt |  |
| `style.Heading4.keep_with_next` | true | true | ✅ pass | styles.xml:Heading4/keep_with_next |  |
| `style.Heading4.outline_level` | 4 | 4 | ✅ pass | styles.xml:Heading4/outline_level |  |
| `heading.level4.style` | Heading4 | {"style": "Heading4", "exists": true, "used": 0} | — n/a | styles.xml:Heading4 | style exists but the manuscript has no paragraph of this role |
| `style.Title.font` | Times New Roman | Times New Roman | ✅ pass | styles.xml:Title/font_ascii |  |
| `style.Title.size` | 20.0 | 20.0 | ✅ pass | styles.xml:Title/size_pt |  |
| `style.Title.bold` | true | true | ✅ pass | styles.xml:Title/bold |  |
| `style.Title.alignment` | center | center | ✅ pass | styles.xml:Title/align |  |
| `style.Title.line_spacing` | 1.0 | 1.0 | ✅ pass | styles.xml:Title/line_spacing_multiple |  |
| `role.title.style` | Title | {"style": "Title", "exists": true, "used": 1} | ✅ pass | styles.xml:Title |  |
| `style.Subtitle.font` | Times New Roman | Times New Roman | ✅ pass | styles.xml:Subtitle/font_ascii |  |
| `style.Subtitle.size` | 12.0 | 12.0 | ✅ pass | styles.xml:Subtitle/size_pt |  |
| `style.Subtitle.italic` | true | true | ✅ pass | styles.xml:Subtitle/italic |  |
| `style.Subtitle.alignment` | center | center | ✅ pass | styles.xml:Subtitle/align |  |
| `role.subtitle.style` | Subtitle | {"style": "Subtitle", "exists": true, "used": 1} | ✅ pass | styles.xml:Subtitle |  |
| `style.Reference.font` | Times New Roman | Times New Roman | ✅ pass | styles.xml:Reference/font_ascii |  |
| `style.Reference.size` | 10.0 | 10.0 | ✅ pass | styles.xml:Reference/size_pt |  |
| `style.Reference.line_spacing` | 1.15 | 1.15 | ✅ pass | styles.xml:Reference/line_spacing_multiple |  |
| `style.Reference.hanging_indent` | 0.75 | 0.75 | ✅ pass | styles.xml:Reference/hanging_indent_cm |  |
| `style.Reference.left_indent` | 0.75 | 0.75 | ✅ pass | styles.xml:Reference/left_indent_cm |  |
| `role.reference.style` | Reference | {"style": "Reference", "exists": true, "used": 2} | ✅ pass | styles.xml:Reference |  |
| `style.Caption.font` | Times New Roman | Times New Roman | ✅ pass | styles.xml:Caption/font_ascii |  |
| `style.Caption.size` | 9.0 | 9.0 | ✅ pass | styles.xml:Caption/size_pt |  |
| `style.Caption.bold` | true | true | ✅ pass | styles.xml:Caption/bold |  |
| `style.Caption.italic` | true | true | ✅ pass | styles.xml:Caption/italic |  |
| `style.Caption.alignment` | center | center | ✅ pass | styles.xml:Caption/align |  |
| `style.Caption.line_spacing` | 1.0 | 1.0 | ✅ pass | styles.xml:Caption/line_spacing_multiple |  |
| `role.caption.style` | Caption | {"style": "Caption", "exists": true, "used": 2} | ✅ pass | styles.xml:Caption |  |
| `caption.table.position` | above | {"expected": "above", "targets": 1, "with_caption": 1, "positions": ["above"]} | ✅ pass | template sample paragraphs |  |
| `caption.table.style` | Caption | {"style": "Caption", "captions": 1, "matched": 1} | ✅ pass | styles.xml:Caption |  |
| `caption.figure.position` | below | {"expected": "below", "targets": 1, "with_caption": 1, "positions": ["below"]} | ✅ pass | template sample paragraphs |  |
| `caption.figure.style` | Caption | {"style": "Caption", "captions": 1, "matched": 1} | ✅ pass | styles.xml:Caption |  |
| `table.style` | TableGrid | {"style": "TableGrid", "tables": 1, "matched": 1} | ✅ pass | tables in template |  |
| `table.borders` | {"top": ["single", "12"], "left": ["nil", null], "bottom": ["single", "12"], "right": ["nil", null], "insideH": ["nil",  | {"tables": 1, "three_line_ok": 1, "details": [{"id": "t01", "top": "single", "bottom": "single", "insideV": "nil"}]} | ✅ pass | tblPr/tblBorders |  |
| `header.text` | Journal of Synthetic Studies | Journal of Synthetic Studies | ✅ pass | header*.xml |  |
| `footer.text` | 1 | 1 | ✅ pass | footer*.xml |  |
| `footer.page_field` | true | true | ✅ pass | footer*.xml |  |
| `toc.field` | true | {"toc_field": true, "update_fields": true} | ✅ pass | template TOC field |  |
| `direct_typography` | {"paragraphs_with_direct_typography": 0} | {"paragraphs_with_direct_typography": 0, "examples": []} | ✅ pass | run rPr in document.xml | fonts/sizes/colors must come from template styles, not direct run formatting |
| `update_fields` | {"update_fields": true} | true | ✅ pass | settings.xml/updateFields | Word must refresh the TOC on open |

> 状态说明：pass=实测与模板一致；fail=不一致；n/a=稿件无该角色/对象；manual=模板非 docx，规则由文本抽取需人工核对；unverified=检查器不支持。
