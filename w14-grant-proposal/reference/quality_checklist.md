# 质量自检清单（对照评分维度）

> 平台按「实际效果 40 / 使用增益 25 / 创新增益 15 / 可靠体验 10 / 生态贡献 10」+ GitHub 5 分评分；
> 下面把每个维度翻译成可执行检查。`validate.py` 已强制其中带 ★ 的项。

## 实际效果 40

- [ ] ★ 交付**可编辑七要素正文**（`grant_draft.md`），不是建议/提纲/模板
- [ ] ★ 七节齐全，标题正确，各节有实质论证；总汉字在工单区间
- [ ] ★ 每段有锚点；论断→段落→来源三级可复核（`evidence_map.json`）
- [ ] ★ 数字有来源；未报告内容不补写（`E_UNSOURCED_NUMBER`、`E_QUOTE_NOT_IN_SOURCE`）
- [ ] ★ 论文作者 ≠ 申请人（`E_APPLICANT_OWNERSHIP`）；「已完成」与「拟开展」分清
- [ ] ★ 3 个目标 ↔ WP ↔ M ↔ I 一一对应；units ≤ 上限、月份在规划期内
- [ ] ★ 风险 ≥3（含 trigger + alternative）；确认项 ≥2（含申请人与资助指南）；缺口 ≥1
- [ ] 无绝对化修饰（`E_OVERCLAIM`）；创新点写清与具体已有工作的差别
- [ ] 厚度与工单匹配：目标/内容/路线三者能逐条对上附录矩阵

## 使用增益 25

- [ ] 相同输入下，基础 Agent 容易漏的项（缺口诚实标注、计划一致性、数字溯源、风险备选）由
      `validate.py` 硬门禁兜底
- [ ] `audit_report.md` 给出覆盖度/检查项，可直接用于 A/B 对照记录
- [ ] 组装后的 `result.json` 合同字段齐全，评审/平台无需再猜文件位置
- [ ] `change_log.json` 记录生成动作、人工确认项与未解决问题

## 创新增益 15

- [ ] 证据卡（逐字引文 + 定位符）与三级映射是普通写作模板没有的
- [ ] 目标—工作包—里程碑—指标矩阵 + 规划单位合计 + 数字溯源的门禁
- [ ] 申请人证据/指南缺口的一等公民处理（confirmations + gaps + 文首边界声明）
- [ ] 禁用绝对化修饰的词表与「拟开展措辞」检查

## 可靠体验 10

- [ ] `SKILL.md` 触发词中英文清楚；Step 0–7 命令可复制
- [ ] 全部检查为确定性（同输入同输出），无网络依赖
- [ ] 异常处理表覆盖：无 case.json、抽取失败、字段缺失、材料缺内容、工单冲突、预算紧
- [ ] 失败信息带码 + where + 修复建议；可循环到 PASS
- [ ] 只依赖 Python 标准库；PDF 多后端 + 内置回退

## 生态贡献 10

- [ ] `SKILL.md` + `reference/`（写法、矩阵、证据、清单）+ `templates/` + `examples/`
- [ ] `examples/synthetic_case/` 是可跑的合成样例（自造论文），`examples/example_output/` 标明为示例
- [ ] `scripts/selfcheck.py` 48 项断言含 13 个负例，可复跑
- [ ] 公开 GitHub 目录链接（`GITHUB_URL.txt`）；维护信息与版本
- [ ] 不依赖作者个人文件或手工步骤

## 交付前 30 秒

- [ ] `python3 scripts/validate.py --work /app/work` → `VALIDATION PASS`
- [ ] `python3 scripts/assemble.py --work /app/work --output /app/output` → `ASSEMBLE PASS`
- [ ] `result.json` 有 `case_id` 与 `output_contract` 每个键
- [ ] `/app/output` 12 个文件非空；`grant_draft.md` 文首有边界说明
