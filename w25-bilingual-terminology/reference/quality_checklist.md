# 质量检查清单（按公开评分维度）

> 评分为平台评审（任务与结果 40 / 质量与效率增益 25 / 能力与方法 15 / 使用与运行 10 / 交付与复用 10）。下列为自检项；未做的验证不要写成做过。

## A. 任务与结果（R01–R04）
- [ ] 申报领域/子方向/范围已写明并冻结；未混入未申报领域。
- [ ] 每个案例输出独立目录；`terms/pending/sources/evidence/changes/run-log/summary` 齐全且通过 `finalize.py`。
- [ ] 收录数达到目标；未达目标有原因；无凑数。
- [ ] 每条 `collected` 至少有 1 条证据；`pending` 有 `status_reason`。
- [ ] 每条证据 `quote` 与来源摘录逐字一致，`locator` 可回查；阅读范围（摘要/条款/全文）如实标注。
- [ ] 中英对应准确（用国标/IUPAC 规范表达）；无错配、无单位错误。
- [ ] 结构检查通过 ≠ 学术核验通过：summary 写明未完成/限制。

## B. 质量与效率增益（R05–R07）
- [ ] 说明哪些步骤以前是手工逐条查找/整理，现在由 Skill 固化（候选挖掘 → 证据校验 → 合并/审计 → 版本留痕）。
- [ ] 质量增益的证据：重复合并、错配/单位错误检出、待补证而非编造、逐字证据校验。
- [ ] 效率增益：脚本化校验与审计可重复运行；命令/耗时在 `run-log` 中。
- [ ] 增益可验证：`scripts/selfcheck.py` 合成样例 PASS；本包内真实案例的审计前后对比（`cases/C01/audit-report.md` → `changes.json`）。
- [ ] **没有**基础 Agent 同输入对照时，不声称“提升 X 分/节省 Y%”；只写实际做过的检查。

## C. 能力与方法（R08–R10）
- [ ] 新增能力：原文证据链（quote+locator+support_type）、待补证机制、旧 ID 去向与版本化。
- [ ] 方法改进：单一结构化来源（sources.json）+ 确定性校验；审计规则可枚举；变更以 ops 留痕。
- [ ] 创新证据：近似重复/限定词前缀合并、同论文多入口合并、孔宽阈值单位检查、`keyword_only` 与 `term_usage` 分级。
- [ ] 方法边界写清：规则审计只覆盖机械可查项，不替代领域专家核验。

## D. 使用与运行（R11–R13）
- [ ] `SKILL.md` 入口可照做：Commands 可直接复制；脚本只依赖 Python 3 标准库。
- [ ] 运行稳定：`selfcheck.py` 通过；`finalize.py` 在真实案例输出上 PASS。
- [ ] 异常处理：材料缺失、PDF 不可解析、未读全文、重复来源、低于目标、op 失败非 0 退出且不静默跳过。
- [ ] 运行预算与降级写在 SKILL：离线、无网络、≤40 步/20 分钟。

## E. 交付与复用（R14–R16）
- [ ] 文档完整：`SKILL.md`、`reference/output_contract.md`、`reference/quality_checklist.md`、`SUBMISSION.md`、`GITHUB_URL.txt`。
- [ ] 资源可复用：脚本与领域内容分离；换领域只需换 `input.json`/`sources.json`；
      `templates` 以 schema 示例形式写在 `output_contract.md`；冻结公开任务在 `cases/C02/`。
- [ ] 分享推广：GitHub 公开链接可未登录访问；仓库 README 说明目录与本作品。
- [ ] 提交包：只含文本文件；≤50 个文件、≤500KB、≤2MB；无凭据/token。

## 每次提交前必跑

```bash
python3 scripts/selfcheck.py --work /tmp/termlib-selfcheck
python3 scripts/finalize.py --library library --target 7 --version 1.1.0
python3 scripts/audit_library.py --library library --out-json /tmp/audit.json --out-md /tmp/audit.md || true
find . -type f ! -name '*.pyc' | wc -l; du -sh .
```
