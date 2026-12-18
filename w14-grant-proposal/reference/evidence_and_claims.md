# 证据卡与三级对应（论断 → 段落 → 来源）

## 1. 证据卡是什么

`evidence.py` 把每份材料按段落切成卡：

```json
{
  "id": "EV-012",
  "source_file": "paper.pdf",
  "locator": "paper.pdf#p7",
  "quote": "Cells using the pectin-coated separator retained 87.3% ...",
  "kind": "result",
  "numbers": ["87.3%"],
  "numbers_all": ["87.3", "120", "61.2", "5", "0.01"],
  "manual": false,
  "manual_source": false
}
```

- `quote` 是材料文本的**逐字片段**（空白归一化后仍逐字子串）；`validate.py` 会重新核对，
  任何改写/拼接都会被 `E_QUOTE_NOT_IN_SOURCE` 拦下。
- `locator` 指向源文件里的段号（`#p7`，长段切分时 `#p7.1`）；PDF 的段号来自抽取文本，
  第三方可据 `source_file` + `locator` + 逐字引文复核。
- `numbers_all` 是该卡里出现的全部数字，供数字比对（`E_UNSOURCED_NUMBER` 的反面）。
- 手工补卡：在 `evidence_cards.json` 追加对象，保留 `id`、`source_file`、`locator`、`quote`、
  `manual: true`；从 harness PDF/OCR 工具得到的新文本放 `work/materials_extra/<名>.txt` 后
  重跑 `evidence.py`（自动标 `manual_source: true`）。

## 2. 三级对应

1. **论断（claim）**：正文里带锚点的句子，例如
   `论文作者已报道，…保持率由 61.2% 提高到 87.3%（n = 5，p < 0.01）。[@EV-012]`
2. **段落（paragraph）**：每个正文段落至少一个锚点；`evidence_map.json` 的 `paragraphs` 与
   `claims` 记录段落/句级锚点。
3. **来源（card / entity）**：锚点解析到 `EV` 卡（含 `source_file`、`locator`、`quote`、`used_by`）
   或计划实体（`G/WP/M/I/R/C/GAP`，见 `plan.json` 与 `consistency_matrix.json`）。

`evidence_map.json` 结构：

```json
{
  "case_id": "...",
  "draft_sha256": "...",
  "cards": [{"id": "EV-012", "source_file": "...", "locator": "...", "quote": "...",
             "used_by": [{"section": "background", "paragraph": "P1"}]}],
  "paragraphs": [{"section": "background", "paragraph": "P1",
                  "anchors": ["EV-012", "GAP1"], "chars": 300, "text": "..."}],
  "claims": [{"claim_id": "CL-001", "section": "background", "paragraph": "P1",
              "claim": "...", "anchors": ["EV-012"], "certainty": "source_reported"}],
  "number_checks": {"unsourced": [], "not_in_cited_card": []},
  "coverage": {"sections_found": ["background", "..."], "anchored_paragraphs": 7, "paragraphs": 7}
}
```

`certainty` 的三种取值：`source_reported`（锚了 EV 卡，材料事实）、`proposed`（锚计划实体，
拟开展）、`boundary_or_gap`（锚 C/GAP，边界与待确认）。

## 3. 数字的三层检查

| 层 | 规则 | 违例处理 |
|---|---|---|
| 硬错误 | 数字不在材料全文、case/工单、task.md 或 plan.json 中 | `E_UNSOURCED_NUMBER`，必须改 |
| 警告 | 数字在材料中出现但不在该段所引 EV 卡里 | `W_NUMBER_NOT_IN_CITED`，建议把锚点指向含该数字的卡 |
| 人工 | 数字是否被正确解读（口径、条件、显著性） | 作者/评审确认；`preserved_facts.json` 保留原句与定位 |

## 4. 归属与状态

- 源论文结果：`论文作者已报道… [@EV-xxx]`；保留原作者与论文标题（`preserved_facts.json`）。
- 申请人自有成果：只有材料确实提供时才可写「申请人已完成…」并给出定位；本 family 工单通常
  声明未提供（`applicant_owned_preliminary_results_supplied: false`），此时写成
  「未提供，列为待确认 C1 / 缺口 GAP1」，不得以「申请人/本团队/我们已完成…」出现
  （`E_APPLICANT_OWNERSHIP`）。
- 拟开展工作：`拟/计划/将/预计/目标` 措辞；指标 `status: planned`。
