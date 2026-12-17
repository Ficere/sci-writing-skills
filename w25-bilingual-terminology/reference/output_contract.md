# 输出契约（writing25）

所有文件 UTF-8；JSON 用 2 空格缩进。不接收 xlsx/docx/pptx/png/pdf 等二进制。字段名固定，不增删关联关系；可增加额外诊断字段（如 `merged_from`、`first_seen_version`），但不得省略下列字段。

## 目录约定

```
<case-output>/
  terms.json  pending.json  sources.json  evidence.json  changes.json  run-log.json  summary.md
  raw/            # 自动生成后未经人工修订的原始输出（可含候选、旧版本快照）
  run-result.json # maintain_library.py 的逐 op 执行结果（诊断用，可保留）
```

## terms.json / pending.json

`pending.json` 的数组也放在键 `terms` 下（每条 `status="pending"`）。

```json
{
  "schema_version": "writing25-terms@1.0",
  "library_id": "porous-gas-adsorption-terms",
  "library_version": "1.1.0",
  "domain": "材料科学",
  "subfield": "多孔材料的气体吸附与孔结构表征",
  "scope": ["孔尺度与孔径分布", "孔容与表面积", "吸附表征曲线"],
  "updated_at": "2026-12-17T11:40:00Z",
  "terms": [
    {
      "term_id": "T-POR-001",
      "zh": "比表面积",
      "en": "specific surface area",
      "subfield": "孔容与表面积",
      "definition": "单位质量（或单位体积）固态物质所具有的表面积总和；BET 法由其单层吸附量换算。",
      "usage_boundary": "需注明测定方法、吸附质、温度与脱气条件；BET 法不适用于对测定气体有吸收性的固体。",
      "aliases": ["BET比表面积", "BET specific surface area", "BET surface area", "SSA"],
      "evidence_ids": ["EV-001", "EV-002"],
      "status": "collected",
      "status_reason": "",
      "first_seen_version": "1.0.0",
      "last_updated_version": "1.1.0",
      "merged_from": ["T-POR-001B"]
    }
  ]
}
```

- `status`：`collected`（整理者收录）或 `pending`（需补证）。`pending` 必填 `status_reason`，建议用前缀：`missing_source:` / `keyword_only:` / `concept_mismatch:` / `access_failed:` / `unread_fulltext:` / `conflict:` / `ambiguous_boundary:`。
- `term_id`：稳定；`T-<领域码>-<三位序号>`。合并后旧 ID 写入目标条 `merged_from`，不重新编号。
- `aliases`：规范表达之外的同义词形（旧译、异译、缩写、单复数）。不同概念不得进同一别名表。
- `definition`：编者归纳，不是引文；不得复制粘贴原文长句冒充定义。

## sources.json

```json
{
  "schema_version": "writing25-sources@1.0",
  "library_id": "porous-gas-adsorption-terms",
  "library_version": "1.1.0",
  "domain": "材料科学",
  "subfield": "多孔材料的气体吸附与孔结构表征",
  "frozen_at": "2026-12-17",
  "network_policy": "offline_materials_only",
  "sources": [
    {
      "source_id": "S-04",
      "work_id": "gb:gbt19587-2017",
      "title": "GB/T 19587-2017 气体吸附BET法测定固态物质比表面积（等同采用 ISO 9277:2010）",
      "authors": ["全国有色金属标准化技术委员会（SAC/TC 243）"],
      "year": 2017,
      "venue": "中华人民共和国国家标准；2018-04-01 实施",
      "language": "zh",
      "url": "https://www.ncrm.org.cn/Repository/ea44703e-1067-4b23-8a78-c4380f13048b.pdf",
      "alt_urls": [],
      "source_type": "standard",
      "access": "partial_text",
      "reading_scope": "公开预览：第1章 范围、第3章 术语和定义；未逐页核对其余章节",
      "access_note": "预览 PDF 为扫描件；摘录来自公开预览文本，条款号可回查。",
      "excerpts": [
        {"excerpt_id": "EX-08", "quote": "比表面积 specific surface area 单位质量固态物质的表面积。", "locator": "第3章 术语和定义"}
      ]
    }
  ]
}
```

- `access` 枚举：`full_text` / `partial_text` / `abstract_only` / `metadata_only` / `unread`；访问失败另用 `access_failed` 记在 `access_note` 或 pending 原因中。
- `excerpt_id` 全局唯一；`quote` 是原文短摘录（逐字），`locator` 精确到章节/条号/摘要句序/页。
- 同一 `work_id` 只能有一个 `source_id`；其他入口放 `alt_urls`。

## evidence.json

```json
{
  "schema_version": "writing25-evidence@1.0",
  "library_id": "porous-gas-adsorption-terms",
  "library_version": "1.1.0",
  "evidence": [
    {
      "evidence_id": "EV-009",
      "term_id": "T-POR-003",
      "source_id": "S-06",
      "excerpt_id": "EX-18",
      "quote": "孔径 pore size 孔宽（比如圆柱形孔的直径或狭缝孔两对壁间的距离），是表征多孔材料空间的各种尺寸的一个代表性值。",
      "locator": "第3章 术语和定义，孔径条",
      "support_type": "bilingual_mapping",
      "concept_note": "国标术语条给出“孔径 pore size”的中英对应与孔宽定义。",
      "reading_scope": "partial_text"
    }
  ]
}
```

- `support_type`：`definition`（直接定义）/ `bilingual_mapping`（中英规范对应）/ `term_usage`（使用语境，不作定义）。
- `quote` 必须与 `sources[source_id].excerpts[excerpt_id].quote` 完全一致（校验器逐字比较）。
- 每条证据关联一个 `term_id`（collected 或 pending 均可；pending 可没有证据）。

## changes.json

```json
{
  "schema_version": "writing25-changes@1.0",
  "library_id": "porous-gas-adsorption-terms",
  "library_version": "1.1.0",
  "changes": [
    {
      "change_id": "CH-001",
      "date": "2026-12-17",
      "type": "merge",
      "term_id": "T-POR-001",
      "related_term_ids": ["T-POR-001B"],
      "before": {"term_id": "T-POR-001B", "zh": "BET比表面积", "en": "BET specific surface area", "aliases": []},
      "after": {"into": "T-POR-001", "aliases_added": ["BET比表面积", "BET specific surface area"]},
      "reason": "[C01-1] 同一概念的不同称法（BET 只是测定模型）；保留 T-POR-001。",
      "evidence_ids": ["EV-001", "EV-003"],
      "actor": "agent"
    }
  ]
}
```

- `type`：`add` / `modify` / `merge` / `alias_add` / `pending` / `drop` / `evidence_add` / `source_merge` / `source_modify`。
- 建新表可为空数组；合并必须写 `related_term_ids` 与旧 ID 去向；修改必须写 `before`/`after`；人工修订 `actor="human"`。
- 每次改动都要有 `reason`；写 `evidence_ids` 时必须是已存在的证据 ID。

## run-log.json

```json
{
  "schema_version": "writing25-runlog@1.0",
  "library_id": "porous-gas-adsorption-terms",
  "library_version": "1.1.0",
  "runs": [
    {
      "run_id": "RUN-C02",
      "case_id": "C02",
      "mode": "build",
      "started_at": "2026-12-17T11:30:00Z",
      "ended_at": "2026-12-17T11:37:00Z",
      "model": "deepseek-v4.1-flash (DeepSeek Harness desktop agent)",
      "tools": ["bash", "read", "write", "python3 (stdlib only)"],
      "network": "offline_materials_only",
      "inputs": ["cases/C02/input.json", "cases/C02/materials/sources.json"],
      "outputs": ["terms.json", "pending.json", "sources.json", "evidence.json", "changes.json"],
      "commands": ["python3 scripts/finalize.py --library <out> --target 6 --version 1.0.0"],
      "human_revisions": [],
      "limitations": ["离线来源包只有摘要/部分条款；未联网检索。"]
    }
  ]
}
```

- `network` 如实填 `offline_materials_only` 或实际使用情况；不得写未发生的联网检索。
- `human_revisions`：有则写 `{"actor":"human","file":"terms.json","change":"...","reason":"..."}`；自动修订不写在这里。

## summary.md

必备小节：完成情况（模式/领域/目标/实际数量）、收录与待补证统计、关键修订（按 `change_id` 列 `type + reason`）、未完成/限制。示例见 `library/summary.md`。
