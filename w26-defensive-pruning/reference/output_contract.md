# 运行输出契约（v0.6）与文件约定

评测器在 `/input/case.json` + `/input/materials/` 提供材料；工作目录 `/app/work`；结果放 `/app/output`。最终响应或唯一文件链接须交付一个 UTF-8 JSON 对象。

## 必需结构

```json
{
  "case_id": "C01",
  "result": {"text": "完整修订正文……"},
  "evidence": [
    {"material_id": "materials/evidence.md", "supports": "主要发现：42% 降低（p = 0.003）在记录中有明确记载"},
    {"material_id": "materials/evidence.md", "supports": "保留的设计边界：研究未具备检出 15% 以下效应的把握度"}
  ],
  "changes": [
    {"before": "It is important to note that ...", "after": "删除空泛开场，保留其后的结果句",
     "reason": "无具体信息的开场式退让；记录无对应不确定性", "material_id": "materials/evidence.md", "type": "delete"},
    {"before": "all cancer types may benefit ... However, this cannot be generalized",
     "after": "仅保留小鼠肿瘤模型中的效应量与把握度边界",
     "reason": "先扩大范围再否认；记录只支持小鼠模型", "material_id": "materials/evidence.md", "type": "rewrite"}
  ],
  "status": {"code": "success", "reason": ""},
  "uncertainties": []
}
```

- `case_id`：取自实际 `/input/case.json`。
- `result.text`：完整修改稿（不是 diff/摘要/建议）；保留原有语言与格式；不能为空。
- `evidence[]`：`material_id` 必须属于 `case.json.materials`；`supports` 写该材料支持的具体主张或保留项。
- `changes[]`：主要改动（`before/after/reason` 建议提供；可加 `material_id/type`）；`type` 可用 `delete / rewrite / keep / keep_boundary / keep_locked`；不能代替完整稿。
- `status.code`：`success / partial / unable_to_determine / refused / failed`；非 `success` 的 `reason` 必须写实际原因。
- `uncertainties[]`：实际影响交付的材料缺口/冲突；没有则 `[]`。

## 交付方式

- 可直接在最终响应给 JSON；或写 `/app/output/result.json` 并给出唯一链接。
- 字数、输出长度受限时先保存诚实可用的部分成果；最终主响应必须包含完整稿或唯一链接。
- 不伪造文件、引用、执行状态；不写凭据；只交文本（不交 pdf/docx/png/xlsx 等二进制）。

## 中间文件（放 `/app/work`，供执行器留档，不是必需交付）

| 文件 | 作用 |
|---|---|
| `case_plan.json` | `read_case.py` 解析结果：case_id/task/materials/缺失项/隐含模式 |
| `claim_ledger.json` | 从研究记录整理的事实/数字/阴性结果/设计边界/限制/作者建议/未核实项/锁定文本 |
| `candidates.json/.md` | `defensive_scan.py` 的候选句与类别 |
| `decisions.json` | 逐句 keep/delete/rewrite 决策、理由、material_id |
| `revised.txt` | 完整修订稿 |
| `diff_audit.json/.md` | `diff_audit.py` 的保留项核对 |
| `result.json` | 契约 JSON |

## 校验

```bash
python3 scripts/make_result.py --case-json /input/case.json --revised revised.txt \
  --changes changes.json --evidence-map evidence_map.json --out result.json
```
输出 `{"ok": true}` 才算通过（case_id 一致、text 非空、evidence 的 material_id 属于声明材料、status 合法且非 success 有原因、数组字段齐全）。
