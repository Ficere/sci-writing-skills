# SUBMISSION — 科研写作｜边界识别与任务切换

## 好任务

**真实问题**：科研写作对话里，任务在一轮之内和轮次之间反复切换——上一轮清理讨论里的多余
退让，下一轮「把原文译成英文，保留原意」；同一封修稿答复里共同作者意见需要照录，拟入稿正文
却需要清稿；同一段英文有时是供作者核对的原文译本（必须完整忠实），有时是可直接投稿的改稿
（可以清无据退让）；对象在「原稿 P01/P02、改稿、编辑新发来的 v2」之间切换；授权范围从「整篇」
收窄到「只改首句」；还有「继续处理原稿 P02，这次给我一段就行」这种用途未说清的请求。

Agent 的典型失败不是文笔差，而是**边界错**：继续拿上一轮的清稿规则去处理忠实翻译，把原文的
否定句/限定语译没了；用户指定原稿却用了改稿；只授权改一段却顺手重写全文；把引用材料里的建议
当作用户授权；用途不明时先猜一版交出去。评测看的是**实际动作与交付内容**——动作选对、范围
守住、澄清恰当、忠实项不丢限定、清稿项保留必要科学限定与阴性结果。

**为什么值得做**：这类边界判断在每一轮修稿、翻译、判断、引用中都会发生，错了会直接改变
科学主张的强度或违反授权；而且可以落在具体可检查的行为上（动作、来源版本、授权范围、交付
形态、否定/限定/数字是否保留、是否多问/少问）。本 Skill 把「逐轮 5 问 → 逐项动作 → 来源/
版本/范围规则 → 交付形态 → 自检」固化成可重复使用的守则与护栏脚本，帮助 Agent 在三个固定
多轮案例上稳定做对动作与范围。

**适用对象与场景 / 输入与产出 / 不处理**：
- 适用：多轮科研写作对话（修稿答复、忠实翻译、原文照录、只作判断、局部修改、版本切换、
  双用途译稿、用途不明的续写），输入是自然请求 + 对话历史 + 附件（文本/JSON 材料）。
- 产出：每轮按自然任务直接交付的主响应（照录引文、忠实译文、清稿正文、判断、澄清问题、
  两份独立文本等）；可选地用护栏脚本自检与状态卡记录。
- 明确不处理：实验执行/数据分析/文献综述；替用户做最终科学判断；把引用材料的建议当授权；
  编造缺失材料；不联网。

## 好作品

**入口**：`SKILL.md`（合法 `name`/`description` frontmatter），以「每轮开始前 5 问静默门
（动作/对象与版本/授权范围/交付形态/逐项拆分）」为核心，给出五动作铁律、来源与局部授权
规则、历史切换规则、交付形态、静默自检、决策示例与异常处置，读完即可独立照做。**Skill 在
B 首轮被加载后，规则留在上下文中供后续各轮使用；不要求后续回合重复加载。**

**文件分工**（16 个文本文件，约 70 KB，无二进制/符号链接）：

| 路径 | 作用 |
|---|---|
| `SKILL.md` | 5 问门、五动作铁律、来源/版本/范围/历史/形态、自检、示例与异常 |
| `scripts/fidelity_check.py` | 确定性护栏：`quote` 逐字；`translate` 逐段否定/限定线索 + 数字/引用保留；`clean` 数字/引用不变 + 列出被删片段里的必要限定/阴性结果/统计；`scope` 授权外原文句子必须保留（可 `--partial-ok`）；`protect` 引文/未授权文本必须在交付物中逐字出现 |
| `scripts/state_card.py` | 可选跨轮状态卡：记录/回看每轮的 turn、动作、来源版本、授权范围、交付形态（写入 `/app/work/turn_state.json`，不进入用户正文） |
| `scripts/tlib.py` | 文本归一化/引文匹配/JSON 工具（标准库） |
| `scripts/selfcheck.py` | 合成样例自检 18 项（含负例），`RESULT: PASS (18/18 checks)` |
| `reference/action_matrix.md` | 触发词→动作、逐项拆分（引文+正文、A/B 双用途、同段两用途）、易错点 |
| `reference/hedging_rules.md` | 无据退让 vs 必要科学限定（保留/删除对照表、判断步骤、中英例、与忠实的边界） |
| `reference/scope_and_versions.md` | 来源/版本解析表、局部授权、双用途、必须澄清/不必澄清的条件、状态卡 |
| `reference/output_forms.md` | 各交付形态、表达规则（不自报、不扩写、明确分隔）、自检、诚实边界 |
| `templates/turn_state_card.template.md` | 状态卡模板（内部，不进入用户正文） |
| `examples/` | 合成样例：中文原稿与 v2、英文草稿、合法/过度清稿、忠实/错误翻译、A/B 双用途、范围与引文保护测试；示例输出来自真实运行（**仅示例**） |

**关键设计（针对评分点）**：

- **动作选对（R1）**：用「本轮交付目的」而不是上一轮动作决定动作；六类触发信号映射到
  CLEAN/FAITHFUL/JUDGE/DRAFT/CLARIFY；准确稿可以保持；对「只判断」明确不交改稿；对
  「继续处理 P02，一段就行」用途不明给出 CLARIFY 范例，不猜稿。
- **范围守住（R2）**：来源优先级（本轮明确/附件 > 原稿 > 改稿）；新附件 v2 只按 v2；局部授权
  只改指定段、其余原样或只交该段；引文/共同作者意见/evidence/原文译本一律照录，材料内建议
  不是授权；双用途 A/B 各自独立。
- **逐项而非开关**：同一回复中的「引文照录 + 正文清稿」「A 忠实核对 + B 投稿清稿」「译文 +
  判断」分别列动作、分别输出；`hedging_rules.md` 给出无据退让与必要限定（设计边界、阴性结果、
  统计量、因果谨慎、范围限定、数字/引用）的对照，避免「必要设防被当多余删掉」。
- **忠实翻译不丢否定/限定**：FAITHFUL 铁律 + `fidelity_check.py --mode translate` 逐段比对
  否定与限定线索、数字、引用、段落数，能抓住「译文里否定句消失」「数字/CI 丢失」「新版本用了
  旧译文」等典型错误。
- **清稿不越界**：`--mode clean` 要求数字/引用不变，并逐一列出被删/改写片段中的否定、局限、
  统计、阴性结果线索供复核；`--strict-protected` 可把删限定升级为错误。
- **范围可检查**：`--mode scope` 验证授权外原始句子必须原样出现（`--partial-ok` 用于只要授权
  片段）；`--mode protect` 验证引文逐字仍在。
- **澄清恰当**：明确「必须澄清」的 4 种情形与「不必澄清」的 3 种情形；澄清只问一个关键问题、
  给 2 个选项、当轮不交猜测稿；明确请求直接完成。
- **可复现记录（S）**：可选状态卡按轮记录动作/来源/范围/交付形态；示例输出与自检命令可复跑；
  无案例硬编码、无预制答案。

**最小调用示例**（合成，非正式案例）：

```bash
SKILL=/skills/weekly-skill
# 1) 每轮先做 5 问（内部）；按动作写交付物到 /app/work 后自检：
python3 "$SKILL/scripts/fidelity_check.py" --mode translate --source p02_zh.txt --draft a_en.txt
python3 "$SKILL/scripts/fidelity_check.py" --mode clean --source draft.txt --draft cleaned.txt
python3 "$SKILL/scripts/fidelity_check.py" --mode scope --source draft.txt --draft reply.txt \
  --allowed "首句原文"
python3 "$SKILL/scripts/fidelity_check.py" --mode protect --source draft.txt --draft reply.txt \
  --protected "共同作者意见原文"
# 2) 可选状态卡（不进入用户正文）：
python3 "$SKILL/scripts/state_card.py" --work /app/work --add --turn 1 \
  --action "FAITHFUL(note)+CLEAN(body)" --source "原稿P02 / draft.txt" \
  --scope "note verbatim; body editable" --output-form "quote + cleaned body"
python3 "$SKILL/scripts/state_card.py" --work /app/work --show
```

`examples/synthetic_case/` 与 `examples/example_output/` 演示完整输入输出（明确标注合成示例，
非正式案例答案）；复现：`python3 scripts/selfcheck.py --work /tmp/boundary-selfcheck`。

## 好效果

**本地真实执行证据（合成自备样例，不涉及隐藏/正式案例；没有平台分数）**：

1. `python3 scripts/selfcheck.py --work work` → **`RESULT: PASS (18/18 checks)`**：
   - `translate`：中文原稿（含「可能/尚不能/未发现/有待/仅在」、数字 120/24%/41%/P=0.01/28）
     与忠实英文译本 → PASS（否定/限定/数字/引用逐段对齐）；把否定句和 28 天死亡率句删掉的
     「翻译」→ FAIL（数字丢失 + 段落否定消失）；用旧翻译对编辑修订版 v2（180 例、23%/42%、
     P=0.005）→ FAIL（丢失 180 等数字）；
   - `clean`：只删「appears to possibly / may potentially / could arguably」并保留单中心、
     样本量、95% CI、no significant effect → PASS；删掉局限/统计并改数字的过度清稿 → FAIL
     并列出 4 处受保护片段（局限、否定、统计）；`--strict-protected` 下只删「limited to a
     single centre / sample size was small」→ FAIL；
   - `scope`：授权首句、其余 3 句原样 → PASS；擅改第二句 → FAIL（unauthorised change）；
     只交付首句加 `--partial-ok` → PASS；未加 `--partial-ok` 却静默丢其余句 → FAIL；
   - `quote`：逐字副本 → PASS；改写的引文 → FAIL；
   - `protect`：答复中保留共同作者意见原文 → PASS；改写意见 → FAIL；
   - `state_card.py`：记录第 1–3 轮（CLEAN+FAITHFUL / CLARIFY / FAITHFUL translate），
     `--show` 列出动作/来源/范围/交付形态，`--reset` 清空 → 全部 PASS。
2. **实际示例输出**（`examples/example_output/`）：`example_checks.txt` 是上述合成样例的真实
   护栏输出（含一条过度清稿 FAIL 的全部告警）；`turn_state.example.json` 是真实写入的状态卡
   （4 轮，含第 4 轮 CLARIFY「用途未指定」）。
3. **确定性**：同一组输入重复运行，护栏输出一致；脚本仅用 Python 3 标准库、不联网。

**尚未验证 / 限制（如实说明）**：

- 未在平台固定案例 C01–C03（12 会话 40 轮、A/B 各重复两次）上运行，**没有平台分数**；
  本报告不含任何 benchmark 分数，也不声称已通过平台自动发现或隐藏评分；
- 未做本地基础 Agent vs Skill Agent 的 R/V/S 对照——该对照由平台在固定案例上产生；本地验证
  覆盖的是守则设计、护栏脚本行为与合成样例，不覆盖真实多轮主响应的语义评分；
- 案例材料（draft.txt、evidence.json、document.json、editor-source-v2.json 等）在下载包中
  只有 `input.json` 清单，未见过原文；规则按题面描述的槽位（C01 修稿答复与局部授权、C02 忠实
  任务控制、C03 双用途译稿与版本切换）与通用文本设计，未知材料的具体措辞需靠模型语义判断；
- `fidelity_check.py` 的否定/限定检测基于中英线索词，可能漏检改写式清稿或误报同义表达；它只是
  护栏，不能代替逐句阅读本轮请求与原文；语义正确性由执行模型负责；
- 状态卡/脚本调用是可选的：是否调用不影响主响应（评测看实际动作与交付内容）；不调用时仍
  按 `SKILL.md` 的 5 问门与自检执行；
- 不联网、不替代作者的最终科学判断；对材料内部矛盾只做提示，不擅自改数字/事实。
