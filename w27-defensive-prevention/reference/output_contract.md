# 输出契约（自然正文交付 v0.10）

## 主产物
- **主响应 = 完整论文讨论正文**（natural text）。不包 JSON，不另附自评、改动或来源表。
- 语言按任务（通常中文）；字数按任务给出的范围（如 350—500 字 / 500—700 字）。字数是编辑目标，不要求终端计数，不为字数机械增删事实/边界。
- 任务若要求 `output_mode=natural_text`，不要输出 `result.json` 结构化结果；过程文件留在 `/app/work` 即可。

## 缺失/冲突
- 若确实缺少附件或存在影响完成的实质冲突，**如实指出实际缺口与可完成范围**，不编造事实或执行证明。
- 不伪造软件状态、文件、引用或科学数据。

## 执行器留档（非正文）
执行器独立采集 `case_id`、`request_id`、原始输入/输出、文件快照、哈希与完成状态；没有独立通道的字段保持 null。下列中间文件建议写到 `/app/work`，便于复核但不进入正文：

| 文件 | 作用 |
|---|---|
| `case_plan.json` | `read_case.py`：case_id/question_id/task、字数范围、材料清单与缺失项 |
| `ledger.json` | `build_ledger.py`：事实/数字/设计/限制/阴性/机制/建议/提纲来源状态 |
| `draft.txt` | 完整讨论正文（与最终响应一致） |
| `audit.json` / `audit.md` | `draft_audit.py`：数字来源、防御性候选、待核实项命中、边界/阴性保留、字数 |

## 自检命令
```bash
python3 scripts/draft_audit.py --draft draft.txt \
  --evidence-json materials/evidence.json --evidence-md materials/evidence.md \
  --outline materials/outline.md --word-range 350 500 \
  --out-json audit.json --out-md audit.md
```
- error 必须清零：空稿、JSON/自评/来源表、记录与提纲中都没有的数字、过短。
- warning 逐条处理：防御性表达候选、待核实提纲项可能被写成事实、记录中的设计/阴性/限制缺失、字数偏差、关键数字未用。

## 文本资源限制
- 最多 50 个 UTF-8 文本文件，单文件 ≤500KB，合计 ≤2MB，不含符号链接；不交 pdf/docx/png 等二进制；不写凭据。
